#!/usr/bin/env python3
"""将一个或多个带 YAML 头部的 Markdown 文件转换为 PhanthyMotus 技能 JSON。



用法
    python3 skill_converter.py navigate_guide.md
    python3 skill_converter.py navigate_guide.md navigate_guide.md
    python3 skill_converter.py --check *.md
    python3 skill_converter.py --force navigate_guide.md

每个 Markdown 文件从第一行开始按下列格式编写（无需代码围栏）。

---
slug: navigate_guide
name: 机器人导航讲解
oneLiner: 导航至指定地点并在确认到达后进行讲解
description: 接收目标地点和讲解内容，查询导航点，完成有限重试的导航并在到达后播报
requiredTools: []
---

# 任务目标
在这里填写完整的执行指令。

输出与输入同目录、同名，扩展名为 .json。脚本不会连接或操作机器人。
"""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

try:
    import yaml
except ModuleNotFoundError:
    sys.exit("缺少 PyYAML。Ubuntu 可运行 sudo apt install python3-yaml，"
             "虚拟环境中可运行 python3 -m pip install PyYAML。")


# 公开版 agent-core/src/api/skills.py 中的常用文本字段及长度限制。
LIMITS = {
    "slug": 100, "name": 100, "oneLiner": 300, "description": 4000,
    "instruction": 20000, "category": 80, "version": 40,
}


class HeaderLoader(yaml.SafeLoader):
    """拒绝重复字段，防止后面的值悄悄覆盖前面的值。"""

    def construct_mapping(self, node, deep=False):
        fields = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValueError("YAML 头部字段名必须是字符串。")
            if key in fields:
                raise ValueError(f"YAML 头部字段重复：{key}")
            fields[key] = self.construct_object(value_node, deep=deep)
        return fields


def parse_markdown(text):
    """只提取开头的 YAML，保留正文中的分隔线、引号和缩进。"""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip() != "---":
        raise ValueError("第一行应为 ---，请按脚本顶部示例添加 YAML 头部。")

    for end in range(1, len(lines)):
        if lines[end].rstrip() == "---":
            break
    else:
        raise ValueError("YAML 头部缺少结尾的 ---。")

    header = yaml.load("".join(lines[1:end]), Loader=HeaderLoader)
    if not isinstance(header, dict):
        raise ValueError("请在两行 --- 之间填写 slug、name 和 oneLiner。")
    if "instruction" in header:
        raise ValueError("请把 instruction 写在第二行分隔线之后的 Markdown 正文中。")

    header["instruction"] = "".join(lines[end + 1:]).lstrip("\n")
    header.setdefault("description", "")
    header.setdefault("requiredTools", [])
    return header


def validate(skill):
    """检查常用字段及大小，工具是否可用还需在仿真平台验证。"""
    unknown = set(skill) - set(LIMITS) - {"requiredTools"}
    if unknown:
        raise ValueError("脚本不支持这些字段，请核对大小写：" + ", ".join(sorted(unknown)))
    for key in ("slug", "name", "oneLiner", "instruction"):
        if not isinstance(skill.get(key), str) or not skill[key].strip():
            label = "Markdown 正文" if key == "instruction" else key
            raise ValueError(f"{label} 必须是非空字符串。")
    for key, limit in LIMITS.items():
        value = skill.get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError(f"{key} 必须是字符串，最多 {limit} 个字符。")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}", skill["slug"]):
        raise ValueError("slug 只允许小写英文字母、数字、下划线和短横线，须以字母或数字开头。")

    tools = skill["requiredTools"]
    if not isinstance(tools, list) or len(tools) > 32:
        raise ValueError("requiredTools 必须是列表，最多 32 项。尚未确认工具时请写 []。")
    for tool in tools:
        if not isinstance(tool, str) or not re.fullmatch(r"[\w:.-]{1,200}", tool):
            raise ValueError(f"工具名称无效：{tool!r}")
    if len(json.dumps(skill, ensure_ascii=False).encode("utf-8")) > 32768:
        raise ValueError("技能定义超过 32 KiB，请精简内容。")


def write_json(target, skill, force):
    """先写好临时文件，确认写入成功后再替换旧文件。"""
    content = json.dumps(skill, ensure_ascii=False, indent=2) + "\n"
    if not force:
        with target.open("x", encoding="utf-8") as output:
            output.write(content)
        return

    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        temp_path.write_text(content, encoding="utf-8")
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="将带 YAML 头部的 Markdown 转为 Skill JSON。")
    parser.add_argument("files", type=Path, nargs="+", metavar="FILE.md", help="一个或多个 Markdown 文件")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="仅检查格式，不写文件")
    mode.add_argument("--force", action="store_true", help="允许覆盖同名 JSON")
    args = parser.parse_args()

    failed = False
    for source in args.files:
        target = source.with_suffix(".json") if source.name else None
        try:
            if source.suffix.lower() not in {".md", ".markdown"}:
                raise ValueError("请输入 .md 或 .markdown 文件。")
            text = source.read_text(encoding="utf-8-sig")
            skill = parse_markdown(text)
            validate(skill)
            if args.check:
                print(f"格式检查通过：{source}（{skill['slug']}）")
            else:
                write_json(target, skill, args.force)
                print(f"已生成：{target}（{skill['slug']}）")
        except FileExistsError:
            print(f"{target} 已存在。请先备份，确认覆盖时加 --force。", file=sys.stderr)
            failed = True
        except (OSError, ValueError, yaml.YAMLError) as error:
            print(f"{source} 转换失败：{error}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
