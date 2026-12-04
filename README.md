# Make Code Readable

**把代码仓库变成一本可以双击打开的源码读本。** 从目录树看全局，点一个文件看它的类和函数，再到源码旁读逐段讲解。生成的 HTML 自带字体、脚本和源码，可以离线阅读。

[下载 ChatTS 真实读本](https://github.com/gry1024/Make-Code-Readable/raw/refs/heads/main/examples/chatts-reader.html)　·　[用自己的仓库](#用自己的仓库)　·　[参与开发](#欢迎协作者)　·　[English](README.en.md)

![ChatTS 的仓库白板。chatts 下展开训练、数据生成和推理目录，折叠分支标出文件数。](docs/overview.png)

## 在 ChatTS 里追一次流式输出

**为什么模型返回整句，终端却只打印新出现的字？** 打开上面的 HTML，在左栏按 `/`，输入 `vllm_stream`，选择 `chatts/utils/vllm_stream_qa.py`。第 55–58 行把本次回答和上次的长度放在一起看。先收到 “time”，再收到 “time series”，终端第二次只追加 “ series”。

![ChatTS 第 55–58 行的真实源码与讲解。左边切出新增文本，右边用两次模型返回值解释切片。](docs/screenshot.png)

这个版本收入了 ChatTS 的 **63 个文件路径**，其中 **58 个可以打开源码，6 个带中英逐段注解**。下载后可切换 EN 阅读。想先看函数之间的层次，在白板上展开 `chatts → utils`，点击同一个文件。选“返回仓库图”会回到刚才的分支、缩放和位置。[固定版本源码](https://github.com/NetManAIOps/ChatTS/tree/a16ca1a7bd2d0cbe1dd40af37cb5658e7008357e) · [复现这份读本](examples/chatts-notes/README.md)

<details>
<summary>看实际录屏：从目录树到 generate_streaming 的源码</summary>

![在真实 ChatTS 读本中展开 utils，查看文件结构，搜索并阅读流式输出的实现](docs/demo.gif)

</details>

## 用自己的仓库

需要 Python 3.10+。克隆工具后，下面三行会直接生成并打开它自己的源码地图。

```sh
git clone https://github.com/gry1024/Make-Code-Readable.git
cd Make-Code-Readable
python -m mcr . --open
```

把 `.` 换成目标仓库目录即可。默认输出在目标仓库的 `reader.html`。也可以用 `-o` 指定输出位置，省略 `--open` 只生成文件。若想在任意目录使用命令，在工具目录运行 `python -m pip install .`，之后执行 `mcr <仓库目录> --open`。

| 想看什么 | 怎么打开 |
| --- | --- |
| 整个仓库 | 左栏“仓库架构图”。悬停读文件职责，点击目录展开，滚轮缩放，拖动白板平移。 |
| 一个文件定义了什么 | 点击白板上的文件。Python 可展示类、方法、字段和执行入口，其他文件按可识别的声明、标题或配置项展示。 |
| 实现为什么这样写 | 在左栏点文件。已经写作的文件会把讲解对齐到对应源码行；其余文本文件直接读源码。 |

### 给自己的代码加双语讲解

把本仓库放进 Agent 的 skills 目录并命名为 `make-code-readable`，然后告诉它：

> 用 make-code-readable 为这个仓库做双语读本。重点讲入口、数据怎样流动，以及关键函数为什么这样写。

Agent 会按源码行号写作并校验注解；下次构建会自动读取 `.mcr/annotations/`。离线构建和阅读使用 Python 标准库。选区追问可另行配置模型，专题文章可按需生成。[写作流程与命令](SKILL.md) · [双语注解实例](examples/chatts-notes) · [专题教程示例](examples/demo-project/.mcr/tutorial/zh/index.md)

## 欢迎协作者

欢迎贡献真实仓库读本、补充语言的符号识别、改进键盘导航，或指出某一段讲解哪里没讲清楚。报告问题时附上可公开的文件、行号和期望展示效果；提交修改前运行 `python -m unittest discover -s tests`。浏览器回归可设置 `MCR_BROWSER_CHANNEL=chrome` 并安装 Python Playwright 后运行。[提交 Issue](https://github.com/gry1024/Make-Code-Readable/issues) · [提交 Pull Request](https://github.com/gry1024/Make-Code-Readable/pulls)

## 致谢与许可

项目采用 [MIT](LICENSE)。ChatTS 源码版权属于清华大学与字节跳动，读本包含上游 LICENSE。专题教程流程改编自 Zachary Huang 与 PocketFlow 社区的工作，保留章节编排、关系图和逐章写作流程。[PocketFlow 上游与移植基线](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge/tree/05b24cbbb0fe409c5e23c9791f0342f07524ffdc) · [上游许可](licenses/PocketFlow-Tutorial-Codebase-Knowledge.txt) · [阅读器内嵌资源](mcr/viewer/vendor)
