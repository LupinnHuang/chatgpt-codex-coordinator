<p align="center"><img src="assets/coordinator.svg" width="76" height="76" alt="对话统筹插件"></p>

# 像管理公司一样管理你的对话

在 ChatGPT 里把方案聊清楚了，切到 Codex，又要把前因后果讲一遍。等文件做好，还得把结果贴回去问一句「这跟刚才说的对得上吗？」

**你只跟一个聊天说事，剩下的交接由它来做。** 这个 Codex 聊天就是项目负责人 A1。它可以安排普通 ChatGPT 查资料，让其他 Codex 聊天动手，再亲自检查结果。中途改了主意，也回到 A1 说一声就行。

**v1.0.0**　[下载本地安装包](https://raw.githubusercontent.com/LupinnHuang/chatgpt-codex-coordinator/main/downloads/v1.0.0/chat-coordinator-local-1.0.0.zip) · [下载标准插件包](https://raw.githubusercontent.com/LupinnHuang/chatgpt-codex-coordinator/main/downloads/v1.0.0/chat-coordinator-1.0.0.zip) · [安装步骤](#怎么安装) · [English](#english-quick-start)

## 怎么安装

插件和独立 Skill 用的是同一套工作流程，**选一种装就行**。只需要在担任 A1 的 Codex 这边安装。普通 ChatGPT 那边不用装。

### 直接从 GitHub 安装

如果你的终端能运行 `codex plugin`，并且可以访问 GitHub，执行下面两条命令。

```sh
codex plugin marketplace add LupinnHuang/chatgpt-codex-coordinator
codex plugin add chat-coordinator@lupinn-tools
```

新开一个 Codex 聊天，在插件里选「像管理公司一样管理你的对话」，也可以输入 `$chat-coordinator:project-coordinator`。如果列表还没刷新，重启桌面应用后再看。

### 用 ZIP 安装

| 你想做什么 | 选哪个文件 |
| --- | --- |
| 在自己电脑上的 Codex 安装 | [chat-coordinator-local-1.0.0.zip](https://raw.githubusercontent.com/LupinnHuang/chatgpt-codex-coordinator/main/downloads/v1.0.0/chat-coordinator-local-1.0.0.zip) |
| 导入支持插件 ZIP 的工具或提交插件 | [chat-coordinator-1.0.0.zip](https://raw.githubusercontent.com/LupinnHuang/chatgpt-codex-coordinator/main/downloads/v1.0.0/chat-coordinator-1.0.0.zip) |
| 核对下载文件是否完整 | [两个文件的 SHA-256](downloads/v1.0.0/SHA256SUMS.txt) |

下载**本地安装包**后，完整解压到准备长期保留的目录，别漏掉隐藏的 `.agents` 文件夹。在能看到 `INSTALL.md` 的那一层打开终端，运行下面两条命令。

```sh
codex plugin marketplace add .
codex plugin add chat-coordinator@lupinn-tools
```

两种安装方式都可以用 `codex plugin list --marketplace lupinn-tools --json` 检查。看到 `installed` 和 `enabled` 都是 `true`，说明已经安装并启用。[本地安装和卸载说明](tools/INSTALL.md)

<details>
<summary>已经装过独立 Skill，或者只想用 Skill？</summary>

原来的 `$project-coordinator` 仍然可以用。如果换成插件，先把自己改过的内容备份好，再把旧目录移到 Skill 扫描路径以外，避免出现两个入口。

只装独立版时，请[下载仓库源码](https://github.com/LupinnHuang/chatgpt-codex-coordinator/archive/refs/heads/main.zip)，将 [skills/project-coordinator](skills/project-coordinator) 整个目录复制到 `~/.agents/skills/`。如果你原本用的是 `~/.codex/skills/` 或 `$CODEX_HOME/skills/`，也可以放在那里。新开聊天，输入 `$project-coordinator` 即可。[官方 Skill 指南](https://learn.chatgpt.com/docs/build-skills)

</details>

## 先试一次，不用建新聊天

选中插件，把这段话发给它。

> 用插件自带的示例台账演练一次。告诉我谁能开工，给我看工单草稿，不新建聊天，也不发送消息。

在[这份虚构台账](skills/project-coordinator/references/board-example.json)里，**A4 可以开工**。它向 A3 汇报，用的是 B1 已经核对过的第一版材料。草稿里会写明允许它生成哪个文件、怎样读回来检查。

想试试改需求会发生什么，可以接着问。

> 如果 B1 撤回了刚才的资料，A4 已经开始做表，另外还有一项不依赖 B1 的调研，接下来怎么安排？只做演练。

A1 会标出受影响的工作，先核对 A4 有没有停下来、有没有写过文件。只要资源和并发条件允许，另一项调研可以继续。

## 让几个聊天真的配合起来

假设你在整理报名表。有人在备注里写了英文逗号和双引号，导出 CSV 后，一条备注跑到了两列里。你可以在准备放文件的目录打开 Codex，选中插件，直接说。

> 请你当项目负责人。需要的话，可以为这个项目新建普通 ChatGPT 聊天和 Codex 工作聊天，给这些新聊天派任务、追问细节并读取回复。最后由你检查结果，直接跟我说。
>
> 我想知道，备注里有英文逗号和双引号，存成 CSV 后怎么才能原样读回来？先让 ChatGPT 帮我查规则，再让 Codex 在当前目录做一份只有「姓名」和「备注」两列的样表。用虚构数据，重新打开核对一遍，把文件和规则出处给我。

整个过程可以这样分工。

| 谁来做 | 做什么 | A1 怎么检查 |
| --- | --- | --- |
| B1，普通 ChatGPT 聊天 | 找出 CSV 的相关规则，附上原文和容易出错的例子 | 打开出处，核对例子里的字段和标点 |
| A2，Codex 工作聊天 | 用确认过的样例生成文件，再用程序读回来 | 重新打开文件，把每个字段和原始内容逐一对照 |
| A1，当前聊天 | 处理差异，把文件和结论交给你 | 有问题就让负责的聊天带着具体差异返工 |

后来你想起备注里还可能有换行，回到 A1 补一句就好。

> 对了，备注里可能还有换行。也试一下，看看读回来还是不是同一条记录。

**A 代表 Codex 工作聊天，B 代表普通 ChatGPT 聊天。** 编号只为方便分工，平时不用记。项目大了，可以让 A2 带着 B1、B2 查资料，A3 带着 A4 整理数据。谁是主管、谁需要等谁的结果，分别记录。简单的事由 A1 直接做。

## 用起来可能会遇到的问题

**我得先选好模型吗？**

直接说要交付什么就行。A1 会看谁能读材料、运行代码和检查结果。碰上研究结论冲突、复杂实现或疑难排错，当前环境能用 GPT-6.3 Astra 时会优先考虑它。你点名了模型，就按你的要求安排。[模型和任务怎么搭配](skills/project-coordinator/references/routing.md)

**装了插件，就能自动打开其他聊天吗？**

还需要你的授权和客户端提供的聊天工具。新建普通 ChatGPT 聊天有时还需要可控制且已登录的浏览器。工具不齐时，A1 会说明哪一步做不了，再继续能独立完成的工作。台账脚本本身只读，不会发消息。[聊天工具说明](skills/project-coordinator/references/chat-tools.md)

**把聊天放到同一个项目就够了吗？**

每个聊天仍有各自的记录。A1 会把已经核对过的字段、样例和出处交给下一位。个人聊天 ID、本机路径和内部验收记录留在私有台账里。[项目和聊天](https://learn.chatgpt.com/docs/projects?surface=app)

**项目做到一半，明天怎么接着干？**

可以让 A1 把进度记在一份本地文件或你指定的项目页里。继续时先核对原工单有没有发出去、谁还在执行、哪些结果已经过期。重要文件还可以记录 SHA-256，防止同名文件被覆盖后继续沿用旧结论。[台账字段和恢复方法](skills/project-coordinator/references/board.md)

## 自己测试和打包

可选台账工具和打包脚本使用 Python 3.9 或更高版本，只需要标准库。在仓库根目录运行以下命令，依次查看可开工的任务、生成 A4 的工单草稿、执行测试和构建安装包。

```sh
python -X utf8 skills/project-coordinator/scripts/check_board.py skills/project-coordinator/references/board-example.json
python -X utf8 skills/project-coordinator/scripts/check_board.py skills/project-coordinator/references/board-example.json --order A4
python -B -m unittest discover -s tests
python -B -X utf8 tools/build_plugin.py
```

构建结果放在 `dist/`。标准包以 `plugin.json` 为入口，本地安装包另带来源配置和安装说明。构建脚本只收录指定的插件文件。请将真实台账放在私有目录，仓库已忽略 `.coordination/`。

## English quick start

Coordinate ChatGPT research and local Codex work from one lead conversation. The lead checks sources, hands off approved inputs, and verifies deliverables.

```sh
codex plugin marketplace add LupinnHuang/chatgpt-codex-coordinator
codex plugin add chat-coordinator@lupinn-tools
```

Alternatively, extract the [local installation kit](https://raw.githubusercontent.com/LupinnHuang/chatgpt-codex-coordinator/main/downloads/v1.0.0/chat-coordinator-local-1.0.0.zip), keep the hidden `.agents` folder, and replace the first command with `codex plugin marketplace add .` in the directory containing `INSTALL.md`.

Start a new Codex chat and select `$chat-coordinator:project-coordinator`. Try the bundled example first.

> Check the example board and show me the next work order. Do not open new chats or send any messages.

A4 should be ready to use the first revision of B1’s approved material. Real handoffs require permission and the relevant chat tools. The optional board checker requires Python 3.9 or later.

## 许可

你可以使用、修改和分发这个项目，记得保留版权和许可声明。[MIT License](LICENSE)
