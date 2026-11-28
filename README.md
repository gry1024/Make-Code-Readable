# Make Code Readable

把一个仓库编成可以离线阅读的中英双语教程。首页有完整目录和架构图，每章有独立正文、实例、图解及通往具体实现的源码链接。

![Assignment3 阅读页演示，从架构图进入解码器一章，查看源码详解并返回原段落](docs/demo.gif)

动图录自 Assignment3 的实际阅读页。它从十章教程的架构图进入解码器一章，打开 `DecoderLayer.forward` 查看右栏详解，再返回刚才读到的段落。

[下载离线示例](examples/reader.html) · [阅读中文 Markdown 教程](examples/demo-project/.mcr/tutorial/zh/index.md) · [Read the English tutorial](examples/demo-project/.mcr/tutorial/en/index.md)

上方可下载的独立示例用六章跟踪一次延迟发送，先看任务、截止时间、工作线程和重试，再比较浏览器如何管理请求超时、防抖和轮询。点击正文中的文件与方法名可定位到对应源码。点击顶栏的“返回教程”，即可回到刚才读到的那一段。文件树位于左侧。源码右栏默认逐段详解，复杂计算会结合输入、形状或状态的具体变化讲清原因。例如读到任务重试时，可以依次看到谁扣除重试次数、谁把任务放回队列，以及旧任务为什么还要标记完成。共同完成一步的代码合并解释，普通导入和语法边界留白。

![带源码链接和时序图的独立章节](docs/chapter.png)

## 使用 Skill

将此仓库克隆到 Agent 的 skills 目录，告诉 Agent「用 make-code-readable 给这个仓库制作一部代码教程」。Agent 按 [SKILL.md](SKILL.md) 完成每阶段写作。生成教程和离线阅读均无需 API key。

从工具根目录手动运行时，可以使用以下命令。

```sh
python -m pip install -r requirements-tutorial.txt
python -m mcr.scan <repo>
python -m mcr.pocketflow <repo> --max-concepts 10
# 按提示撰写对应的 .answer.md，重运行至流程完成
# 根据 SKILL.md 生成 <repo>/.mcr/annotations 下的文件导读
python -m mcr.schema <repo>/.mcr/annotations <repo>
python -m mcr.review_notes <repo>
python -m mcr.build <repo> --annotations <repo>/.mcr/annotations --out <repo>/reader.html
```

`mcr.pocketflow` 依次运行源码收集、抽象提取、关系分析、章节排序、逐章写作和全书合并。每个写作节点将提示交给当前 Agent，回复按提示内容缓存，另一个语言版本沿用同一目录。由上游工具生成的书可以直接放到 `.mcr/tutorial/zh/` 或 `en/`，保留其中的 `index.md` 和各章 Markdown 文件。仅构建和离线阅读使用内嵌资源及 Python 标准库。

## 致谢与许可

多章节教程生成流程移植自 **Zachary Huang 和 PocketFlow 社区的 PocketFlow-Tutorial-Codebase-Knowledge**。保留了其核心抽象、带标签的关系图、面向初学者的章节排序、使用前章上下文的逐章写作，以及首页和独立 Markdown 章节的合并逻辑。本项目将源码收集接到本地清单，将模型调用接到 Agent 的可恢复写作步骤，并增加双语对齐、离线浏览与精确行号链接。[上游项目](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge) · [移植基线](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge/tree/05b24cbbb0fe409c5e23c9791f0342f07524ffdc) · [上游 MIT 许可](licenses/PocketFlow-Tutorial-Codebase-Knowledge.txt)

阅读页内嵌 markdown-it 14.1.0、Mermaid 11.12.2、highlight.js 和 Seti 文件图标。仓库附有 [markdown-it 许可](mcr/viewer/vendor/markdown-it-LICENSE.txt) 和 [Mermaid 许可](mcr/viewer/vendor/mermaid-LICENSE.txt)。

## 选区追问

设置 `MCR_API_KEY`，按需配置 `MCR_BASE_URL` 和 `MCR_MODEL`，运行 `python -m mcr.serve <repo> --annotations <dir> --port 8765`。在本地服务页面框选源码即可提问。
