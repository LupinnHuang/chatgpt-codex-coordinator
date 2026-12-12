# 像管理公司一样管理你的对话

在一个 Codex 聊天里讨论目标、收进度、看结果。A1 可以新建普通 ChatGPT 聊天做调研，读回结论后，把需要本地软件或文件的工作交给另一个 Codex 聊天。项目变大时，各部门可以有自己的 Codex 主管和多名 A/B 执行者。

## 开始一个主题

在目标工作目录的 Codex 聊天里发送下面这段话，把最后一句换成你的任务。

> 请用 `$project-coordinator` 做本主题的 A1。请按需新建本主题专用的普通 ChatGPT 聊天和 Codex 工作聊天，向这些聊天派单、追问并读取结果。你决定是否需要主管、怎样分工和何时深查，最后由你向我交付。我的目标是让 B1 核对标准 CSV 的引号规则，再由 A2 在当前目录生成一个含逗号和双引号的示例，用读回结果验收。

后续直接在 A1 里补要求，例如“有个字段可能会跨行，先查清楚是否影响方案”。A1 可以定点追问 B1，也可以把兼容性验证交给 A。无需每次重建团队。

## 你的工作会怎样流转

| 角色 | 在哪里工作 | 谁拿到结果 |
| --- | --- | --- |
| A1 总协调 | 用户发起主题的 Codex 聊天 | 向用户说明采用的结论、交付位置与待确认事项 |
| A 主管或执行者 | 可见的 Codex 工作聊天，按任务选目录和工具 | 直属主管读取结果，或由 A1 代为收件 |
| B 调研或写作人员 | 真实的普通 ChatGPT 聊天 | 上级读取对应工单的最终回复和来源 |

例如，研究主管 A2 可以带 B1、B2 分别核对两份资料；执行主管 A3 可以带 A4 处理本地文件。A4 需要 B1 的结论时，A1 先把已验收的字段和出处交给 A4。只有会影响决策的缺口，才值得再开一轮深入调研。

同一 ChatGPT 项目可以组织相关聊天。原生工具允许时，A1 可按需归入指定项目。跨项目或跨主机工作也可通过明确的工单交接进行。长期主题可以把进展放在指定的 ChatGPT Page 或私有项目文件，普通 B 通过消息获得它需要的材料。[项目和聊天](https://learn.chatgpt.com/docs/projects?surface=app) · [ChatGPT Space](https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt)

## 安装

下载或克隆本仓库，把整个 `skills/project-coordinator` 目录放进当前 Codex 的**一个**用户级 Skills 目录。官方用户目录是 `~/.agents/skills`；已经统一使用 `$CODEX_HOME/skills` 或 `~/.codex/skills` 的桌面环境也可沿用现有位置。以下命令从仓库根目录运行，遇到同名安装会停止。[官方 Skill 指南](https://learn.chatgpt.com/docs/build-skills)

**Windows PowerShell**

```powershell
$skillsDir = Join-Path $env:USERPROFILE '.agents/skills'
$destination = Join-Path $skillsDir 'project-coordinator'
if (Test-Path -LiteralPath $destination) { throw "Skill already exists at $destination" }
New-Item -ItemType Directory -Path $skillsDir -Force | Out-Null
Copy-Item -LiteralPath './skills/project-coordinator' -Destination $destination -Recurse -ErrorAction Stop
```

**macOS / Linux**

```sh
(
  set -eu
  skills_dir="$HOME/.agents/skills"
  mkdir -p "$skills_dir"
  destination="$skills_dir/project-coordinator"
  if [ -e "$destination" ] || [ -L "$destination" ]; then
    echo "Skill already exists at $destination" >&2
    exit 1
  fi
  cp -R ./skills/project-coordinator "$destination"
)
```

在新的 Codex 聊天中输入 `$project-coordinator`。若当前客户端尚未刷新技能列表，重启后再打开。B 只需能在普通 ChatGPT 聊天里接收消息。已登录的 ChatGPT 网页、桌面聊天工具、可选的 Pages 连接器由使用者自己的环境提供。

## 能力与验证

- Windows 桌面上的一次端到端验收使用了普通 ChatGPT 网页 B1 和独立 Codex 聊天 A2。B1 自选两个字段和一条带逗号、双引号的中文记录。A1 读回 B1 原文后派单，A2 生成 CSV，A1 再打开文件核对两个表头、两个数据值及换行格式。A1 还把文件中的数据行发回原来的 B1，读回了它在第二轮还原的字段。测试聊天和文件留在测试者的私有环境中。
- 桌面支持创建和跟踪 Codex 工作聊天、向经用户授权的已有聊天派单及读取结果。新建普通 B 可走已登录的 ChatGPT 网页并核对“聊天”模式。只能使用 CLI 或缺少相应通道时，A1 会说明可用路线及实际执行者。[聊天工具和适配规则](skills/project-coordinator/references/chat-tools.md)
- A1 根据工作需要选择执行方式。模型覆盖使用宿主支持的选项；需要用户点名型号的工具沿用默认模型。
- 多部门项目可选用只读台账检查器核对任务依赖。下列演示使用虚构数据，需要 Python 3.9+，无需安装第三方库。在示例中，A4 已可派出。仓库测试覆盖关键的派单条件。

```sh
python skills/project-coordinator/scripts/check_board.py skills/project-coordinator/references/board-example.json
python -m unittest discover -s tests
```

## English quick start

Copy `skills/project-coordinator` to a user-level Codex skills directory. In a Codex chat, send:

> Use $project-coordinator as A1 for this topic. Please create dedicated ordinary ChatGPT and Codex chats as needed. Send assignments and follow-ups to those chats and read their replies. Choose the team structure and available capabilities, verify the deliverables, and report back to me. My goal is …

A1 is your point of contact. Each A is a Codex task that can manage staff; each B is an ordinary ChatGPT chat. The coordinator tracks who owns each job, which outputs it needs and how completion was verified. The normal desktop workflow uses existing signed-in tools. The optional board checker runs locally with the Python standard library.

## 许可

本项目采用 MIT 许可证，可按许可条款使用、修改和分发。[MIT License](LICENSE)
