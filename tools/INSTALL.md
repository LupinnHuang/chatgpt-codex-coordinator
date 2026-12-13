# 像管理公司一样管理你的对话

这是 Codex 本地安装包。请完整解压到打算保留的位置，保留隐藏的 `.agents` 文件夹。命令需要支持 `codex plugin` 的 Codex CLI。

## 安装

在这个文件所在目录打开终端。若已单独安装过 `project-coordinator`，建议只保留一个启用入口。先确认旧副本没有自己的改动。可以将其备份到技能目录之外，回退时再恢复。

```sh
codex plugin marketplace add .
codex plugin add chat-coordinator@lupinn-tools
codex plugin list --marketplace lupinn-tools --json
```

确认插件列表中有 `chat-coordinator`，并且 `installed` 和 `enabled` 均为 `true`。新开 Codex 聊天，选择「像管理公司一样管理你的对话」。也可以输入 `$chat-coordinator:project-coordinator` 选择随附的 Skill。如果暂时看不到，重启桌面应用后再看。

> 用插件自带的示例台账检查谁能开工，展示工单草稿。不要创建聊天或发送消息。

示例中的 A4 可以开工，工单使用 B1 的第一版材料。台账检查器需要 Python 3.9 或更高版本，无需额外安装 Python 包。检查器只读取台账和指定的文件。真实跨聊流程需要客户端提供聊天工具及对应授权。

## 卸载

先卸载插件。如果不再使用这个本地来源，再移除来源。自己保存在其他目录的台账和交付文件不在插件包里。

```sh
codex plugin remove chat-coordinator@lupinn-tools
codex plugin marketplace remove lupinn-tools
```

若先前备份了独立 Skill，可将原目录放回先前的位置，再新开聊天。安装包内的 MIT 许可见 `plugins/chat-coordinator/LICENSE`。[项目主页](https://github.com/LupinnHuang/chatgpt-codex-coordinator)
