# PhanthyMotus Skill 编写、转换与部署复用手册

适用于已运行 Agent Core 与 Generic Simulator 的 Ubuntu/Linux 环境。以已验证的迎宾技能 `welcome_guest` 为例，后续导航讲解、巡逻等题目可以沿用相同流程。

本手册中的平台接口已经在迎宾练习中验证过。其他版本、其他平台的接口和任务编排格式可能不同，应先核对当地服务的文档。

## 0. 以后做题时，先看这张速查表

| 要做什么 | 在哪里操作 | 操作 |
| --- | --- | --- |
| 编写或者修改 Skill | VS Code | 修改对应的 `.md` 文件 |
| 检查源文件格式 | Ubuntu 终端 | `python3 skill_converter.py --check welcome.md` |
| 第一次生成 JSON | Ubuntu 终端 | `python3 skill_converter.py welcome.md` |
| 更新已有 JSON 草稿 | Ubuntu 终端 | `python3 skill_converter.py --force welcome.md` |
| 第一次部署 Skill | Ubuntu 终端 | POST 到 `/api/skills/import` |
| 更新已安装的 Skill | Ubuntu 终端 | POST 到 `/api/skills/update` |
| 核对技能是否已经安装 | Ubuntu 浏览器 | 打开 `http://127.0.0.1:15678/api/skills` |
| 核对技能的完整指令 | Ubuntu 浏览器 | 打开 `http://127.0.0.1:15678/api/skills/welcome_guest` |
| 测试 Skill | Ubuntu 浏览器 | 连接所需工具，开启智能控制，通过 remote_message 请求执行 |
| 分析执行结果 | Ubuntu 浏览器 | 查看 ACTIVITY 日志及会话详情，核对动作编号、完成回执和动作顺序 |

**每次修改业务逻辑后都要经过三步：保存 Markdown → 重新生成 JSON → 更新平台技能。**

## 1. 先理解四个文件与平台的关系

| 文件或组件 | 职责 |
| --- | --- |
| `welcome.md` | 人工维护的 Skill 源文件，描述技能信息与业务逻辑 |
| `skill_converter.py` | 通用转换程序，读取 YAML 头部和 Markdown 正文，生成 JSON |
| `welcome.json` | Agent Core 导入接口接收的结构化技能定义 |
| `arm.py` | 独立的机械臂接口调试脚本，用于测试关节控制和回读 |
| Agent Core | 保存、启用和加载技能，调度 LLM 与工具 |
| Generic Simulator | 模拟执行 TTS、Arm、导航等动作并返回状态 |

实际执行流程分为两个阶段：

1. **开发与部署**：Markdown → Python 转换 → JSON → Agent Core 技能库。
2. **运行与验证**：用户发送任务 → decision_core 激活 Skill → LLM 根据 instruction 调用 MCP 工具 → 仿真器执行动作 → 回传状态 → 判断后续流程。

转换程序只处理文件，不连接仿真器。导入或更新接口只保存定义。实际执行机器人动作还需要平台运行、工具绑定以及任务触发。

当前公开版导入接口接收 JSON 对象，其中 `instruction` 必须是字符串。我们以 Markdown 管理较长的指令正文；直接导入 Markdown 的其他入口尚未验证。把 Python 文件提交给该接口也不会自动执行其中的函数。

## 2. 建议的项目目录

下面是一种可选的组织方式。已有迎宾项目可以保持原样，按需要逐步添加其他题目的文件。

- `robot_skills/`
  - `skill_converter.py` — 所有题目共同使用的转换工具
  - `welcome.md` — 迎宾技能源文件
  - `welcome.json` — 生成的迎宾技能定义
  - `navigate_guide.md` — 导航讲解技能源文件
  - `navigate_guide.json` — 生成的导航技能定义
  - `patrol.md` — 巡逻技能源文件
  - `patrol.json` — 生成的巡逻技能定义
  - `arm.py` — 可选的独立机械臂调试工具

**源文件和生成物的区别**：以后重点修改 `.md`。同名 JSON 由转换工具生成，手工改过的 JSON 会在确认使用 `--force` 重新生成时被替换。

转换工具不要求这些文件都在同一个目录，只要给它传入正确的路径即可。

## 3. 换一道题时，怎样编写新的 Markdown？

操作位置：VS Code。

例如新建 `navigate_guide.md`。采用下面的结构（这是导航题的编写骨架，具体动作名称、参数、完成回执、异常分支需要在测试前补充验证）：

```markdown
---
slug: navigate_guide
name: 机器人导航讲解
oneLiner: 导航至指定地点并进行讲解
description: 接收目标地点和讲解内容，确认到达后播报
requiredTools: []
---

# 导航讲解 Skill

## 1. 输入参数
描述接收的目标地点、讲解内容与类型。

## 2. 参数校验
描述非法输入和目标点不存在时的处理。

## 3. 执行流程
根据仿真器真实接口补充查询地图、导航、等待到达和讲解的步骤。

## 4. 异常处理
明确导航失败、有限重试、用户取消和超时的处理。

## 5. 验收条件
明确每一步的成功证据以及结果返回方式。
```

### YAML 头部和正文分别负责什么？

| 字段 | 含义 | 填写要求 |
| --- | --- | --- |
| `slug` | 平台唯一技能标识 | 必填，小写字母、数字、下划线、短横线，首字符为字母或数字 |
| `name` | 技能显示名称 | 必填 |
| `oneLiner` | 一句话简介 | 必填，注意大小写 |
| `description` | 功能详细说明 | 可选 |
| `requiredTools` | 声明工具依赖 | 数组；未确认真实名称可先填 `[]` |
| Markdown 正文 | 具体执行逻辑 | 非空，会转换为 JSON 的 `instruction` |

两个 `---` 分隔头部与正文。不要把正文另写成 YAML 里的 `instruction`。如果 YAML 值包含可能被解析为语法的特殊字符，可以用双引号包裹。

**文件名与 slug 的区别**：文件名用于在操作系统中定位文件，slug 用于在平台技能库中定位定义。例如 `welcome.md` 生成 `welcome.json`，其内部标识仍然是 `welcome_guest`。修改同一个技能时保持 slug 一致；新题目要使用不同的 slug。

## 4. 一次性准备运行环境

操作位置：Ubuntu 终端。

检查当前 Python 和 curl：

```bash
python3 --version
curl --version
python3 -c "import yaml; print(yaml.__version__)"
```

最后一条命令检查转换程序使用的 PyYAML 依赖。如果提示缺少模块，Ubuntu/Debian 的系统 Python 可以安装 `python3-yaml`：

```bash
sudo apt install python3-yaml
```

如果使用 Conda 或 Python 虚拟环境，可以在对应环境中安装：

```bash
python3 -m pip install PyYAML
```

只需选择与你实际使用的 Python 匹配的安装方式。已经可以导入 yaml 时无需重复安装。转换器使用 Python 3.8 及以上版本的标准库和 PyYAML。

确认 Agent Core 正常运行。在 Ubuntu 浏览器打开：

- [仿真配置页面](http://127.0.0.1:15678)
- [技能列表接口](http://127.0.0.1:15678/api/skills)
- [接口原始文档](http://127.0.0.1:15678/api/openapi.json)

若更换安装版本，在接口原始文档搜索 `/skills/import` 和 `/skills/update`，确认当前服务支持对应路径。

## 5. 首次部署新 Skill（以原有迎宾项目为例）

### 步骤 A：确认终端所在目录

操作位置：VS Code 终端或 Ubuntu 终端。

```bash
pwd
ls
```

`pwd` 显示当前工作目录，`ls` 列出当前目录的文件。如果你的项目确实放在之前截图中的位置，可执行：

```bash
cd "$HOME/桌面/welcome_guest"
```

如果使用其他目录，请换成实际路径。确保能看到 `skill_converter.py` 和 `welcome.md`。

### 步骤 B：检查并生成 JSON

```bash
python3 skill_converter.py --check welcome.md
python3 skill_converter.py welcome.md
```

第一条命令只检查 Markdown 的头部和字段格式；第二条命令在同一目录生成 `welcome.json`。如果 JSON 已存在并且你确定可以覆盖，使用 `--force`。

需要查看转换后的完整正文时，可以执行：

```bash
python3 -c "import json; print(json.load(open('welcome.json', encoding='utf-8'))['instruction'])"
```

通过条件：格式检查通过，JSON 文件存在，正文完整且中文和换行正常。

### 步骤 C：导入新技能

在终端执行：

```bash
curl --noproxy "*" -sS \
  -X POST "http://127.0.0.1:15678/api/skills/import" \
  -H "Content-Type: application/json" \
  --data-binary @welcome.json
```

预期返回（首次安装）：

```json
{
  "code": 200,
  "data": {
    "slug": "welcome_guest",
    "already": false
  }
}
```

`already: true` 表示完全相同的技能已经安装。同一 slug 已存在但内容有差异时，新版公开接口返回 HTTP 409。此时应使用更新接口，避免为了绕过冲突而随意重命名技能。

### 步骤 D：核对导入结果

操作位置：Ubuntu 浏览器。

打开 [技能列表](http://127.0.0.1:15678/api/skills) 和 [迎宾技能详情](http://127.0.0.1:15678/api/skills/welcome_guest)，核对 slug、name、instruction 等字段。

列表中的 `active: true` 表示技能在平台上启用，对 LLM 可见。模型实际加载完整指令的证据是运行日志中的 `activate_skill`，也可以在运行期间查询 `/api/skills/active`（技能结束后可能已停用运行时上下文）。

通过条件：接口返回成功，列表出现该 slug，技能详情的 instruction 与自己刚写的内容一致。

## 6. 已安装 Skill 如何修改和重新部署？

例如之前的空欢迎语测试发现模型仍然调用了 TTS，需要修改参数校验约束。

1. 在 VS Code 修改 `welcome.md` 并保存。
2. 在终端重新生成 JSON。
3. 使用更新接口提交。

```bash
python3 skill_converter.py --force welcome.md
```

```bash
curl --noproxy "*" -sS \
  -X POST "http://127.0.0.1:15678/api/skills/update" \
  -H "Content-Type: application/json" \
  --data-binary @welcome.json
```

成功时返回：

```json
{
  "code": 200,
  "data": {
    "slug": "welcome_guest"
  }
}
```

通过条件：新 JSON 生成成功，更新返回 code 200，技能详情显示新的指令。之后使用相同的测试输入进行回归测试，并再次验证正常流程。

### import 和 update 怎么选择？

| 情况 | 应使用的接口 |
| --- | --- |
| 新的 slug，平台尚未安装 | import |
| 相同 slug，修改已有 Skill | update |
| 不确定是否安装过 | 先 GET 技能列表，按 slug 查找 |

`--force` 仅允许转换程序覆盖本地 JSON 文件；`/skills/update` 才会更新平台中的技能。两者需要分别执行。

## 7. 换其他文件、文件夹或 Linux 系统如何复用？

### 方案一：保持现有用法，只换文件名

例如转换导航讲解和巡逻题：

```bash
python3 skill_converter.py navigate_guide.md
python3 skill_converter.py patrol.md
```

首次导入导航题时，使用第5节的导入命令，将最后一行的 `@welcome.json` 换成 `@navigate_guide.json`。更新巡逻题时，选择更新接口并传入 `@patrol.json`。

### 方案二：使用绝对路径，终端在哪都可以

以下路径是建议的目录示例，可替换为你的真实路径：

```bash
python3 "$HOME/桌面/robot_skills/skill_converter.py" \
  "$HOME/桌面/robot_skills/navigate_guide.md"
```

转换后的 JSON 会保存在输入 Markdown 旁边。

```bash
curl --noproxy "*" -sS \
  -X POST "http://127.0.0.1:15678/api/skills/import" \
  -H "Content-Type: application/json" \
  --data-binary "@$HOME/桌面/robot_skills/navigate_guide.json"
```

路径中有空格时也应使用引号。curl 的 `@` 表示“从文件读取内容”；绝对路径应使用真实位置。

### 方案三：用 Bash 变量保存可变参数（推荐熟练后使用）

先设置四个参数。下面指向迎宾项目，换题时修改对应内容：

```bash
BASE_URL="http://127.0.0.1:15678"
CONVERTER="$HOME/桌面/welcome_guest/skill_converter.py"
SKILL_MD="$HOME/桌面/welcome_guest/welcome.md"
OPERATION="update"
```

新的技能将 `OPERATION` 设置为 `import`，并使用自己的 Markdown 路径。

然后复用同一段命令：

```bash
SKILL_JSON="${SKILL_MD%.*}.json"

python3 "$CONVERTER" --force "$SKILL_MD" && \
curl --noproxy "*" -sS \
  -X POST "$BASE_URL/api/skills/$OPERATION" \
  -H "Content-Type: application/json" \
  --data-binary "@$SKILL_JSON"
```

解释：`$` 引用变量，`${SKILL_MD%.*}` 去掉原文件扩展名，`&&` 只在转换成功时继续部署。这里使用 `--force`，意味着允许覆盖由源文件生成的 JSON。

`OPERATION` 由你根据技能是否已安装选择。该命令不会自动识别首次导入或更新，需阅读接口返回的 code 确认最终结果。

### 换环境时哪些要调整？

| 环境变化 | 处理方式 |
| --- | --- |
| 换到另一个 Linux 发行版 | 确保 curl、Python 和 PyYAML 已可用；安装工具的命令可能不同 |
| 换文件夹 | 调整当前目录或文件绝对路径 |
| Agent Core 换端口 | 修改 BASE_URL 中的端口 |
| Agent Core 换机器 | 使用可访问的主机地址、端口和该服务要求的合法认证方式 |
| 更换软件版本或平台 | 核对 OpenAPI、导入接口路径、字段约束及真实工具名称 |

`127.0.0.1` 代表运行命令所在系统的本地回环地址。Agent Core 在 VMware 的 Ubuntu 中运行时，从同一个 Ubuntu 环境执行本手册中的本地命令即可。Windows 主机的 127.0.0.1 指向 Windows 自己。

本地服务使用 `--noproxy "*"` 可防止请求误走代理。访问其他主机时，请按实际网络与认证配置调整，勿把凭据写入公开文件、截图或日志。

## 8. 为什么这些命令可以复用？

| 命令元素 | 作用 |
| --- | --- |
| `python3` | 使用 Python 解释器执行转换程序 |
| `skill_converter.py` | 固定的通用转换程序 |
| `welcome.md` | 输入参数，可替换为任何符合模板的 Markdown |
| `--check` | 仅验证输入格式 |
| `--force` | 允许覆盖本地生成的 JSON |
| `curl` | HTTP 请求工具 |
| `--noproxy "*"` | 本次请求绕过代理 |
| `-sS` | 隐藏下载进度，保留错误信息 |
| `-X POST` | 告诉服务端执行 POST 操作 |
| `-H "Content-Type: application/json"` | 指明请求体格式为 JSON |
| `--data-binary @welcome.json` | 读取并发送 JSON 文件原始内容 |

固定的是平台的导入/更新规则，以及我们的转换工具。变化的是任务文件、slug、是否首次安装、平台地址。

后续也可以将这些操作再封装成自动部署脚本，目前已验证的是手动转换和两种 API 部署命令。对于学习阶段，先确保能解释每个步骤。

## 9. 部署后如何在仿真器执行 Skill？

操作位置：Ubuntu 浏览器。

1. 检查 Skill 列表中有本次任务的 slug。
2. 在配置画布中绑定所需工具。迎宾题使用 remote_message 连接 decision_core，再将 decision_core 绑定 tts 与 arm。
3. 点击开启智能控制。
4. 在 remote_message 中选择 send_message，输入测试请求，例如“请使用 welcome_guest 技能执行迎宾任务，欢迎语为欢迎来到第四范式”。
5. 只点击 remote_message 的执行按钮，观察 Agent 自动调用工具。
6. 打开 ACTIVITY 日志，检查 activate_skill、MCP_CALL、MCP_RESULT、动作完成事件和 TURN_END。

注意，绑定多个执行器表示控制器可以调用这些工具，具体的串行、并行、失败和超时逻辑需要在 Skill 指令中描述并实际验收。

### 验证成功的证据

- `activate_skill`：平台加载了本次技能的指令。
- `MCP_CALL`：模型发起了一次工具调用，检查工具名和参数。
- `MCP_RESULT`：检查返回状态；如 TTS 返回 running 和 action_id，说明动作开始执行。
- `action_complete`：确认本次动作编号一致，并检查是否为 completed。
- `arm.read`：检查机械臂实际关节值与目标的误差。
- `finish`、`TURN_END`：本轮 Agent 决策结束。任务是否成功还要依据执行状态和回执。

对连续任务尤其要确认动作编号，避免把上一次的完成事件当成当前任务结果。

如果画布活动日志缺少完成回执，可打开 `/api/history/sessions?limit=5`，选择相应会话的 id，再查询 `/api/history/sessions/{id}`。在原始记录里核对本次 action_id 与 action_complete 的顺序。

## 10. 常见错误与排查

| 现象 | 如何排查 |
| --- | --- |
| 找不到 Python 文件或 Markdown | 执行 pwd、ls，检查实际文件名和路径 |
| ModuleNotFoundError: yaml | 确认当前 Python 环境已安装 PyYAML |
| YAML 头部缺少分隔线 | 检查文件第一行和头部结尾是否都是 `---` |
| 必填项为空 | 检查 slug、name、oneLiner、正文 |
| requiredTools 类型错误 | 使用 YAML 数组，例如 `requiredTools: []` |
| 转换提示 JSON 已存在 | 保留已有草稿，确认覆盖后加 `--force` |
| curl 连接失败或返回空内容 | 用 `curl --noproxy "*" -sS -i http://127.0.0.1:15678/api/skills` 检查 HTTP 状态和返回正文，确认服务地址 |
| HTTP 409，slug 冲突 | 先查询该技能；同一技能内容修改时使用 update |
| update 返回 code 404 | 检查 slug 与技能列表是否一致；若确未安装，应先 import |
| 401 / 403 | 检查当前服务的认证要求，通过授权方式访问，不要关闭认证 |
| JSON 生成成功，但平台仍然使用旧指令 | 检查是否执行了 update，以及技能详情是否已变化 |
| 模型没有激活 Skill | 检查 slug、active 状态，确保输入请求使用了目标技能 |
| 模型调用了错误的工具 | 对照真实接口文档、Skill 指令和工具绑定 |
| 机器人动作失败 | 核对 MCP_RESULT、action_id、完成回执和驱动错误 |
| Skill 文档写了超时，但动作未按时结束 | 验证平台是否支持精确计时与取消机制；自然语言约束不等于硬性计时器 |

如果服务返回 JSON，注意同时看 HTTP 状态和响应内部的 code。HTTP 请求成功到达服务器，并不总能说明业务处理成功。不要因为响应不确定就反复提交动作或覆盖技能。

## 11. 本次迎宾题的经验与边界

两个已发现的问题：

- 画布的机械臂参数转换错误。驱动需要数字数组，网页错误地传递了字符串。我们通过 Python/HTTP 接口正确传递数组，完成关节回读验证，也在 Skill 中明确了真实参数类型。平台前端源码本身没有修改。
- 输入空字符串时仍触发语音提示。模型识别了非法输入，但选择 TTS 告知用户。我们强化了校验失败后的执行约束，更新 Skill 后使用相同输入再次验证，未产生 TTS 或 Arm 动作。

已经验证：正常迎宾的动作顺序、匹配的 TTS 完成回执、机械臂模拟关节运动回读、空欢迎语回归测试，以及播报中断后未执行机械臂动作。

尚未验证：严格的10秒超时、驱动故障分支、完整的结构化任务结果返回、真正的举手姿态。自然语言 Agent Skill 依赖 LLM 和平台的执行机制，单次通过不能证明所有输入都满足约束。

## 12. 面试时怎样解释这一套流程？

可以用自己的话复述：

> 我先根据任务需求和真实机器人接口编写动作流程，把 Skill 的元数据和执行指令组织在 Markdown 文件中。使用通用 Python 程序转换为 JSON，并根据技能标识通过平台的导入或更新接口部署。随后在仿真画布中绑定所需工具，通过文字指令触发技能。验证时我查看激活日志、工具参数、动作编号和完成回执，确保动作按依赖关系执行。发现 Bug 后，先复现问题并定位原因，再修改源文件、重新部署、用相同测试用例做回归测试，并检查正常流程是否受到影响。

### 自查清单

- [ ] 我能解释 Markdown、JSON、Python 转换工具和驱动各自的职责。
- [ ] 我能独立找到项目目录，并把另一份 Markdown 转换成 JSON。
- [ ] 我知道首次导入和更新分别使用什么接口。
- [ ] 我能根据 slug 查找已安装的技能和完整指令。
- [ ] 我能连接画布工具，发送任务并确认目标 Skill 确实被加载。
- [ ] 我能从日志中区分动作提交、执行完成和本轮决策结束。
- [ ] 我能记录预期与实际结果，并根据相同输入完成回归测试。

## 参考源码

- [Agent Core 技能管理 API](https://github.com/4paradigm/phanthymotus/blob/main/agent-core/src/api/skills.py)
- [Agent Core 技能运行时激活逻辑](https://github.com/4paradigm/phanthymotus/blob/main/agent-core/src/event/skills.py)
- [Generic Simulator 驱动说明](https://github.com/4paradigm/phanthymotus-driver/blob/main/simulator/generic/README.md)

面试内部平台的 Skill 实现方式仍需以现场接口文档为准。
