"""仅用于 Ubuntu 虚拟机里的 PhanthyMotus Generic Simulator，无需第三方库。

终端用法
    python3 arm.py read       查看当前关节
    python3 arm.py 30 0       两个关节的绝对目标角度（度），不是增量
    python3 arm.py home       回零

在其他 Python 文件中也可以导入
    from arm import read_arm, move_arm, home_arm
    print(read_arm())
    print(move_arm(30, 0))

移动和回零各提交一次，再通过 read 对比关节角。回读一致只证明仿真
关节值符合预期，无法证明实际姿态为举手，也不等于收到了动作完成事件。
"""

import argparse
import json
import math
import sys
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

API = "http://127.0.0.1:15678/api/mcp"
SIMULATOR = "simulator-generic-device-bundle"
TOLERANCE = 0.001  # 允许的关节角误差，单位为弧度
WAIT_SECONDS = 10  # 本练习的回读等待时间，不是驱动声明的超时


def request_json(url, body=None, timeout=5):
    """没有 body 时查询设备列表，有 body 时发送 JSON 请求。"""
    data = None if body is None else json.dumps(body, allow_nan=False).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        result = json.load(response)
    if not isinstance(result, dict) or result.get("code") != 200:
        message = result.get("message") if isinstance(result, dict) else None
        raise RuntimeError(message or "Agent Core 返回异常，请核对接口版本。")
    return result.get("data")


def simulator_url():
    """根据已注册的名称查找模拟器，不写死截图中的 MCP 编号。"""
    devices = request_json(API)
    if not isinstance(devices, list):
        raise RuntimeError("无法读取 MCP 设备列表。")
    ids = []
    for device in devices:
        names = (device.get("name"), device.get("server_name"))
        if SIMULATOR in names and device.get("id") and device.get("transport") != "peer":
            ids.append(device["id"])
    if len(ids) != 1:
        raise RuntimeError(f"找到 {len(ids)} 个匹配的 Generic Simulator。请确认只注册了一个。")
    return f"{API}/{quote(ids[0], safe='')}/call"


def call_arm(url, action, timeout=5, **params):
    """把参数发给 arm。positions 保持为数字列表，不要转成字符串。"""
    body = {"tool": "arm", "arguments": {"action": action, **params}}
    result = request_json(url, body, timeout)
    # MCP 常将 JSON 装在一个 text 内容块里，也兼容直接返回的对象。
    if isinstance(result, list):
        result = next((item.get("text") for item in result
                       if isinstance(item, dict) and "text" in item), None)
    if isinstance(result, str):
        result = json.loads(result)
    if not isinstance(result, dict) or not result:
        raise RuntimeError("没有收到有效的机械臂返回值。")
    if result.get("error") or result.get("state") in ("failed", "error", "cancelled"):
        raise RuntimeError(str(result.get("error") or result))
    return result


def read_at(url, timeout=5):
    state = call_arm(url, "read", timeout=timeout)
    joints = state.get("positions")
    if (not isinstance(joints, list) or not joints or state.get("dof") != len(joints)
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in joints)):
        raise RuntimeError("read 返回的 dof 或 positions 无效。")
    return state


def read_arm():
    """只查询，返回包含 state、dof 和 positions 的字典。"""
    return read_at(simulator_url())


def run_motion(action, target=None):
    url = simulator_url()
    before = read_at(url)
    dof = before["dof"]
    if before.get("state") != "running":
        raise RuntimeError("Arm 卡片没有运行，请在仿真页面开启智能控制。")
    if action == "home":
        target = [0.0] * dof
        params = {}
    elif action == "move_joints" and target is not None and len(target) == dof:
        params = {"positions": target}
    else:
        raise ValueError(f"请提供 {dof} 个目标角度，例如双关节用 30 0。")

    # 只提交一次。即使请求超时，也不自动重发动作。
    reply = call_arm(url, action, **params)
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("等待关节角回读超时，动作结果尚未确认。")
        after = read_at(url, timeout=min(5, remaining))
        if after["dof"] != dof:
            raise RuntimeError("回读时自由度发生变化，无法核对。")
        if all(abs(a - b) <= TOLERANCE for a, b in zip(after["positions"], target)):
            return {"target_rad": target, "reply": reply, "readback": after,
                    "positions_match": True}
        time.sleep(0.2)


def move_arm(*degrees):
    """传入各关节绝对目标角度，例如 move_arm(30, 0)。"""
    if not degrees or not all(math.isfinite(d) for d in degrees):
        raise ValueError("请输入有限的数字角度。")
    target = [math.radians(d) for d in degrees]
    return run_motion("move_joints", target)


def home_arm():
    """发送 home，再回读各关节是否接近零位。"""
    return run_motion("home")


def main():
    parser = argparse.ArgumentParser(description="读取或测试虚拟机械臂的关节角")
    parser.add_argument("args", nargs="+", metavar="参数", help="read、home 或各关节角度，如 30 0")
    args = parser.parse_args().args
    try:
        if args == ["read"]:
            result = read_arm()
        elif args == ["home"]:
            result = home_arm()
        else:
            result = move_arm(*map(float, args))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"未能验证：{error}", file=sys.stderr)
        if args != ["read"]:
            print("请先用 read 核对当前位置，避免重复发送动作。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
