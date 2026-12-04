# Make Code Readable

把一个仓库编成可离线打开的中英双语读本。首页是一张文件目录树白板。根在左侧，每条线从真实父目录连到子目录或文件。将鼠标放到任意节点上，小窗会显示它的完整路径和职责，并列出源码中的类、函数、方法或声明及各自的作用和行号。

![Terraform 与 Python 示例的目录树，悬停 failure_streak.py 查看它怎样统计连续错误](docs/overview.png)

左侧导航默认展开，顶部的“仓库架构图”打开目录树白板，下方的文件列表打开双栏源码。点击白板上的文件可查看专属的结构图。Python 文件会展开类、方法、类变量、实例属性和脚本入口。点“返回仓库图”可接着浏览原来的分支。用左栏上的箭头可以收起导航，左上角的菜单按钮可再次展开。两张白板都支持平移和缩放。

[下载离线示例](examples/reader.html) · [阅读中文 Markdown 教程](examples/demo-project/.mcr/tutorial/zh/index.md) · [Read the English tutorial](examples/demo-project/.mcr/tutorial/en/index.md)

离线示例包含两个顶层源码文件。从左侧文件列表打开 `task_queue.py`，右栏解释工作线程怎样安排失败重试，以及旧条目和新条目怎样影响 `join()`。专题文章可从白板右上角进入。

![源码和默认展开的逐段双语讲解](docs/screenshot.png)


## 使用 Skill

将此仓库克隆到 Agent 的 skills 目录，告诉 Agent「用 make-code-readable 给这个仓库制作一部代码教程」。Agent 按 [SKILL.md](SKILL.md) 完成每阶段写作。生成教程和离线阅读均无需 API key。

从工具根目录手动运行时，可以使用以下命令。

```sh
python -m mcr.scan <repo>
python -m mcr.architecture <repo>
# Agent 核对源码，按提示填写 .answer.md，再运行同一命令
python -m mcr.annotate <repo>
# Agent 对照带行号的源码补写双语详解，重复运行直到所有文件完成
python -m mcr.schema <repo>/.mcr/annotations <repo>
python -m mcr.review_notes <repo>
python -m mcr.build <repo> --annotations <repo>/.mcr/annotations --out <repo>/reader.html
```

根节点简介和逐路径的双语职责存放于 [architecture.json 示例](examples/demo-project/.mcr/architecture.json)。缺少该文件的仓库也可直接运行 `python -m mcr.build <repo> --out reader.html`，从实际目录和文件开始浏览。生成专题文章时，安装 `requirements-tutorial.txt` 并运行 `python -m mcr.pocketflow <repo>`。既有书稿可放在 `.mcr/tutorial/zh/` 或 `en/`。构建和离线阅读使用内嵌资源及 Python 标准库。

## 致谢与许可

多章节教程生成流程移植自 **Zachary Huang 和 PocketFlow 社区的 PocketFlow-Tutorial-Codebase-Knowledge**。保留了其核心抽象、带标签的关系图、面向初学者的章节排序、使用前章上下文的逐章写作，以及首页和独立 Markdown 章节的合并逻辑。本项目将源码收集接到本地清单，将模型调用接到 Agent 的可恢复写作步骤，并增加双语对齐、离线浏览与精确行号链接。[上游项目](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge) · [移植基线](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge/tree/05b24cbbb0fe409c5e23c9791f0342f07524ffdc) · [上游 MIT 许可](licenses/PocketFlow-Tutorial-Codebase-Knowledge.txt)

阅读页内嵌 markdown-it 14.1.0、Mermaid 11.12.2、highlight.js 和 Seti 文件图标。仓库附有 [markdown-it 许可](mcr/viewer/vendor/markdown-it-LICENSE.txt) 和 [Mermaid 许可](mcr/viewer/vendor/mermaid-LICENSE.txt)。

## 选区追问

设置 `MCR_API_KEY`，按需配置 `MCR_BASE_URL` 和 `MCR_MODEL`，运行 `python -m mcr.serve <repo> --annotations <dir> --port 8765`。在本地服务页面框选源码即可提问。
