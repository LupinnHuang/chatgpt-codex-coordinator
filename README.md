# 像管理公司一样管理你的对话

你在 ChatGPT 里把方案聊明白了，切到 Codex，又得把前因后果讲一遍。等 Codex 跑完，还得把结果贴回 ChatGPT，问一句「这跟刚才说的对得上吗？」

`$project-coordinator` 就是个帮你省掉这趟来回的 Codex Skill。

**你只管跟一个聊天说事。** 这个聊天叫 A1，相当于项目负责人。谁去查资料，谁来动手，做完怎么检查，都交给它。中途想改主意，也回到 A1 说一声就行。

[下载 ZIP](https://github.com/LupinnHuang/chatgpt-codex-coordinator/archive/refs/heads/main.zip) · [怎么安装](#怎么安装) · [English quick start](#english-quick-start)

## 先试个小任务

假设你在整理一张报名表。有人在备注里写了英文逗号和双引号，结果导出 CSV 再打开，一条备注跑到了两列里。

装好 Skill 后，在 Codex 里打开你准备放文件的目录，新建一个聊天，把下面这段话发过去。

> 用 `$project-coordinator` 当我的项目负责人。需要的话，请为这个项目新建普通 ChatGPT 聊天和 Codex 工作聊天，给它们分配任务、追问细节并读取回复。最后你来检查结果，直接跟我说。
>
> 我想知道，备注里有英文逗号和双引号，存成 CSV 后怎么才能原样读回来？先让 ChatGPT 帮我查一下规则，再让 Codex 在当前目录做一份只有「姓名」和「备注」两列的样表。用虚构数据，重新打开核对一遍，把文件和规则出处给我。

想换成你自己的任务，改第二段就行。第一段说清了你允许 A1 新建哪些聊天、可以跟哪些聊天继续沟通。

过一会儿，你想起还有人会在备注里换行。直接在原来的聊天里补一句就好。

> 对了，备注里可能还有换行。你也试一下，看看读回来还是不是同一条记录。

## 这几个聊天是怎么配合的？

拿刚才的报名表来说，整个过程可以这么走。

1. **B1 去查。** 它是一个普通 ChatGPT 聊天，负责找出 CSV 的相关规则，附上原文链接，再给一条容易出错的样例。
2. **A2 动手做。** 它是另一个 Codex 聊天。A1 看过 B1 的回复，把确认过的规则和样例交给 A2。A2 在你的电脑上生成文件，再用程序把它读回来。
3. **A1 检查后交给你。** 它打开文件，逐项对照原来的内容。要是引号少了一个，或者一条记录变成了两行，A1 就让负责的聊天接着查、接着改。

这里的 **A 代表 Codex 工作聊天，B 代表普通 ChatGPT 聊天**。数字只是为了方便分清谁是谁。你平时直接说想做什么就行，连编号都可以省掉。

项目大了，也可以像公司一样分几个部门。比如你要做一份行业报告，A2 带着 B1、B2 分头找原始资料，A3 带着 A4 整理本地数据、画图。两边的数字对不上，A1 就先让它们核对年份、单位和统计范围，再决定报告里用哪个数。小事由 A1 自己处理就好。

## 怎么安装

先[下载仓库 ZIP](https://github.com/LupinnHuang/chatgpt-codex-coordinator/archive/refs/heads/main.zip) 并解压，或者用 Git 克隆仓库。

最简单的办法是把 `skills` 里的整个 `project-coordinator` 文件夹复制到 `~/.agents/skills/`。如果你的其他 Skill 都装在 `~/.codex/skills/` 或 `$CODEX_HOME/skills/`，放在一起就行。选一个位置装一次即可。[官方 Skill 指南](https://learn.chatgpt.com/docs/build-skills)

喜欢用命令行的话，在解压后能看到 `README.md` 的那一层打开终端，按你的系统运行下面的命令。遇到同名文件夹时，命令会停下来。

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

回到 Codex，新开一个聊天，输入 `$project-coordinator`。如果列表里暂时找不到，重启 Codex 再试。普通 ChatGPT 那边能收到消息就行，Skill 只需要装在负责协调的 Codex 这边。

## 用起来你可能会问

**我得先选好模型吗？**

直接说你想做什么就行。A1 会看这件事需要查资料、操作软件，还是运行代码，再决定交给谁。具体能用哪些模型取决于你的客户端。如果客户端要求你亲自指定模型，A1 就沿用默认设置，除非你另有要求。

**它能自己打开普通 ChatGPT 聊天吗？**

这取决于你能用哪些工具。我们在 Windows 桌面上试过，A1 通过已登录的 ChatGPT 网页新建普通聊天，再用桌面工具读取回复、接着追问。如果你只用命令行，或者当前环境缺少这些工具，A1 会告诉你哪一步需要帮忙。你也可以指定一个已有的普通聊天，让 A1 在那里继续。[查看聊天工具说明](skills/project-coordinator/references/chat-tools.md)

**放进同一个项目，几个聊天就都知道彼此聊过什么了吗？**

每个聊天都有自己的对话记录。比如 A2 要做表格，A1 会把 B1 查到的字段、样例和出处直接发给它。你也可以指定一个 ChatGPT 项目来收纳相关聊天，具体能否移入以客户端提供的选项为准。[项目和聊天](https://learn.chatgpt.com/docs/projects?surface=app)

**项目做了好几天，怎么接着干？**

可以让 A1 把进展记在一张 ChatGPT Page 或一份本地文件里。谁已经交了结果、谁还在等资料、上次为什么选这个方案，下次继续时都有据可查。[查看记录示例](skills/project-coordinator/references/board.md) · [了解 ChatGPT Space](https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt)

## 实际跑过吗？

我们在 Windows 上跑过一轮类似的 CSV 任务。B1 自己选了两个列名，编了一条带英文逗号和双引号的中文记录。A2 根据这条记录生成 CSV。A1 重新打开文件，核对了两个列名、两个字段值和换行格式，还把导出的那一行发回原来的 B1。B1 第二次还原出的内容，也和最初给出的一致。

如果你想看看多个部门互相等结果时，哪些任务可以先做，仓库里还附了一个可选的检查脚本。它只读取任务记录，用 Python 3.9 或更高版本就能跑。下面第一条命令会列出可以开工的任务，示例里是 `A4`。第二条会运行测试。

```sh
python skills/project-coordinator/scripts/check_board.py skills/project-coordinator/references/board-example.json
python -m unittest discover -s tests
```

## English quick start

Tired of copying research from ChatGPT into Codex and then pasting the results back for a second opinion? Let one Codex chat handle the handoffs.

Copy the `skills/project-coordinator` folder into `~/.agents/skills/`. Open a new Codex chat in your working directory and try this prompt.

> Use `$project-coordinator` to manage this project. Create dedicated ChatGPT and Codex chats as needed, give them tasks, ask follow-up questions, and read their replies. Check the results and report back to me here.
>
> Ask ChatGPT how CSV handles commas and double quotes. Have Codex write a two-column example with fictional data, read it back, and check that both values match the originals. Send me the file and the source for the rule.

Replace the second paragraph with your own task. You can add details later in the same chat. The full workflow uses desktop chat tools and a signed-in ChatGPT browser session.

## 许可

你可以使用、修改和分发这个项目，记得保留版权和许可声明。[MIT License](LICENSE)
