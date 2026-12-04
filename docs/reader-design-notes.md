# 两个 Readable 项目的改版依据

2026-12-04 查阅 GitHub Trending 的全语言周榜与 Python 榜，覆盖抓取时周榜显示的全部 16 项，另读 Python 榜上的 PySceneDetect、Paperless-ngx，共 18 个项目。逐项阅读 README 的首屏、快速开始、样例、进阶说明和参与入口。这里记录的是能移植到本地阅读器的具体做法；星数和榜单名次会变化。[全语言周榜](https://github.com/trending?since=weekly) · [Python 榜](https://github.com/trending/python)

| 项目 | 读者实际得到什么 | 这次如何采用 |
| --- | --- | --- |
| [Nod](https://github.com/n8n-io/nod#readme) | 用会前简报、草拟回复等具体工作给截图配文，首屏可直接下载。 | 两份首页都提出一个真实问题，图片旁直接给读本或笔记。 |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect#readme) | 一条命令处理输入视频；切分、导出图像、列场景分别对应不同结果。 | 代码库用一条命令生成 HTML，论文用一条命令进入或继续审阅，紧跟输出位置。 |
| [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp#readme) | 安装之后有 “Your first prompt”，执行成功能看到可辨认的结果。 | 代码读者能在第 55–58 行看到增量输出，论文读者能在 Markdown 中找到同一个段落 ID。 |
| [Plannotator](https://github.com/backnotprop/plannotator#readme) | 分别展示文档审阅、代码评审，并说明意见最后如何送回 Agent。 | 把读图笔记真正保存、刷新和导出，README 链接这份清单，让下游合作者也能看到结果。 |
| [Stitch Skills](https://github.com/google-labs-code/stitch-skills#readme) | 同时给出可粘贴的 Agent 请求、CLI 入口和按平台折叠的说明。 | 写作给一句可复制的委托，直接阅读走 CLI，较长的安装说明下沉。 |
| [Obsidian Skills](https://github.com/obsidianmd/obsidian-skills#readme) | 按宿主区分安装方式，并写明每项技能处理什么格式。 | 将 Markdown 审阅与由 Agent 准备 PDF、Word、LaTeX 审阅稿的流程分开写明。 |
| [Sure](https://github.com/we-promise/sure#readme) | 自托管、开发环境和可选样例数据各有入口。 | 用库自带的公开论文体验产品；批注保存到用户工作区，源码目录可继续更新。 |
| [Astryx](https://github.com/meta/astryx#readme) | 以共用的排版、颜色和无障碍基础支撑不同界面。 | 两个阅读器采用相同的紧凑顶栏、蓝色选中态、可收起的导航和可用键盘操作的目录。 |
| [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance-src#readme) | 读者可以跳过完整安装，直接以自然语言检索一项指南。 | 两个阅读器都提供直接检索入口，支持搜路径或中英文章节；阅读第一份成品无需配置模型。 |
| [Univer](https://github.com/dream-num/univer#readme) | 快速开始明确演示的最小能力，另列更完整应用的范围。 | 代码案例分别给出目录、可读文件、已写注解的数量；论文案例明确节选范围和原图出处。 |
| [AG-UI](https://github.com/ag-ui-protocol/ag-ui#readme) | 能力与可运行例子相连，贡献入口列出集成、SDK、文档等方向。 | 两个仓库都给可验证案例和具体贡献入口，覆盖代码、排版、语言识别、读本和译文。 |
| [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx#readme) | 首页只保留推荐起步路线，翻译、问题、功能需求有明确去处。 | README 保留一条推荐启动命令，稿件格式、主题、可选 AI 和作者流程链接到专门说明。 |
| [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill#readme) | README 单列真实素材测试、结果检查与成品审阅页。 | 从实际浏览器生成截图和录屏，以可打开的 HTML、可定位的段落和实际导出检验案例。 |
| [Open Code Review](https://github.com/alibaba/open-code-review#readme) | 示例逐一写清默认作用范围、如何恢复中断、如何保存结果文件。 | 为构建读本、重开稿件分别说明默认目录，避免读者反复初始化。 |
| [last30days-skill](https://github.com/mvanhorn/last30days-skill#readme) | 单列社区用户发布的真实研究成品，并让不同语言的读者从首屏进入。 | 首页提供真实 HTML 或 Markdown 成品，配英文入口；贡献者也可提交自己的公开读例。 |
| [Claude Trading Skills](https://github.com/tradermonty/claude-trading-skills#readme) | 在很长的能力目录之前，给首次用户少量可执行的工作流。 | 读源码和审稿各有一个可以立即尝试的任务，所有生成器与模型设置留在进阶指南里。 |
| [HermesEnabler](https://github.com/pookjw/HermesEnabler#readme) | 安装说明按系统区分，支持版本和第三方代码来源都写得明确。 | 解释 Python 版本，提供按操作系统区分的技能安装命令，并保留上游署名与素材授权。 |
| ARTEX Global Edition | 截图说明明确界面使用哪种语言、画面里的数据来自什么环境。 | 对外区分界面语言与阅读内容语言，图注给出真实文件名、章节与段落，英文论文 README 标明界面使用中文。 |

## 两个亲手跑过的参考入口

- Modern Web Guidance：执行 `npx modern-web-guidance@latest search "animate a dialog modal backdrop"`，返回结果中有 `animate-to-from-top-layer` 与 `navigation-drawer`。一次搜索即可得到可继续查阅的指南 ID。[项目入口](https://github.com/GoogleChrome/modern-web-guidance-src#readme)
- PySceneDetect 0.7.3：给它一段 100 帧、黑白各 2 秒的测试视频，运行 `scenedetect -i cut.mp4 detect-content list-scenes`。输出 CSV 明确列出两个场景，分界在 00:00:02.000。由此确定两个读本的快速开始也要给出可当场核对的结果。[项目入口](https://github.com/Breakthrough/PySceneDetect#readme)

## 用真实材料做出的两处产品决定

1. 把 ChatTS 实际放进白板，63 个路径全部展开后，很多文件名小到难以辨认。改为根据视口高度折叠部分分支，保留一级结构、分支文件数与“展开全树”。读者已知文件名时，可搜完整路径直接进入源码。[ChatTS 复现材料](../examples/chatts-notes/README.md)
2. 用 MADI 方法图对照 §4.1 时，阅读阶段需要宽幅原图，落笔时又需要批注栏。保留同一阅读位置，让两侧面板可独立收起；公开案例包含 Figure 2、锚定到 `pa-steps` 的笔记和导出文件。[论文原文](https://aclanthology.org/2026.emnlp-main.713/) · [论文读本](https://github.com/gry1024/Make-Paper-Readable#readme)
