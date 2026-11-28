---
name: make-code-readable
description: 把本地或 GitHub 仓库做成可离线阅读的双语代码教程。适用于想读懂项目架构、跟踪调用和数据流、从图解跳到源码、逐段对照代码学习的请求。
---

# Make Code Readable

为读者设计一条从“这个系统解决什么问题”走到“我能追踪一次真实执行”的学习路径。交付一个自包含的 `reader.html`。你负责阅读源码和撰写中英两套解释，构建工具负责验证、连线和渲染。

## 仓库总览是一部独立的教程

用 PocketFlow-Tutorial-Codebase-Knowledge 移植的六步流程制作教程首页和各章。首页包含项目问题、带关系标签的 Mermaid 架构图和完整的编号目录。读者点开一章后进入独立正文，可从章内实例跳到双栏源码，再回到刚才读到的那一段。章节数取决于项目的核心抽象，上游默认提取约 5–10 个；复杂项目用 `--max-concepts` 调整，用足篇幅讲清各章。

从 skill 根目录运行以下命令，或将该目录加入 `PYTHONPATH`。

```sh
python -m pip install -r requirements-tutorial.txt
python -m mcr.scan <repo>
python -m mcr.pocketflow <repo>
```

你就是流程的作者。命令退出码 3 表示一个节点正在等你撰写回复。读取输出中提示的完整 `.prompt.md`，按该提示的格式把答案写入对应 `.answer.md`，再运行同一命令。一直运行到退出码 0，随后做逐文件讲解和构建。待答步骤由 Agent 自己处理。提示内容有变时会产生新的文件名。已知仓库 URL 时可传 `--source-url`。

1. **FetchRepo** 从扫描清单取得实际源码。核对入口、文档、调用方和关键实现。对大仓库先检查清单中的跳过项，保留用户要求的范围。
2. **IdentifyAbstractions** 提取值得读者单独学习的概念。每个概念解释它解决的问题、直观理解和有关的文件索引。同一文件可以支撑几章。
3. **AnalyzeRelationships** 写项目概览，用有方向、有标签的边说明概念间的数据传递或控制关系。独立组件可以分开。读取调用方验证每条边。
4. **OrderChapters** 按知识依赖排出完整目录。先讲能用它做什么，再拆开内部机制。所有概念恰好出现一次。
5. **WriteChapters** 每章使用自己的源码上下文、整部目录、前章正文、前后章链接。用一个具体用例贯穿开篇动机、子概念、输入输出、内部执行和结尾过渡。给出可手算的值、维度、执行时序或反例。把示例控制在几个关键步骤，每个代码块之后就解释结果。上游使用 Mermaid 序列图展示调用过程，也可按问题使用流程图或表格。用 `[src/module.py · Queue.submit](source:src/module.py#L40-L48)` 紧挨论点引用实际文件、类和方法，模块级代码则注明配置项或入口。核对真实行号。用 Markdown 相对链接指向其他章节。
6. **CombineTutorial** 输出 `.mcr/tutorial/zh/index.md` 和每章独立的 `NN_概念.md`。翻译节点沿同一份目录生成 `en/` 完整版本，保留目标文件、代码、图节点和章节链接。编译器内嵌这两部书。原生 Markdown 可以单独阅读。

如果已经有上游生成的成书目录，将其 index.md 和同级章节文件复制到 `.mcr/tutorial/zh/` 或 `en/` 就能构建，编写另一语言时保持同样的章节顺序。`.mcr/structure.json` 的 dirs/files 仍可补充文件索引。已有的旧格式短导读在缺少新版书稿时仍可读取。

## 点进文件后，先回答它在系统里负责什么

每个源文件对应 `.mcr/annotations/<path>.json`，路径中的斜线换成 `__`。用 `note_zh` 和 `note_en` 交代谁调用它、处理的对象及主要输出。用 `symbols` 列出类、函数和关键方法，写明分工，必要时点出一个容易混淆的边界。Python 文件构建时也会提取定义位置；新写教程时，为读者撰写职责说明。其他语言按实际声明填写。配置文件用文件导读讲清主要配置组及读取方。

文件实例见 [Python 任务队列](examples/demo-project/.mcr/annotations/task_queue.py.json) 和 [JavaScript 客户端](examples/demo-project/.mcr/annotations/frontend.js.json)。符号条目形如：

```json
{"name":"TaskQueue.submit","start":38,"end":44,"zh":"把函数和参数包装成带到期时间的队列条目。","en":"Wraps the invocation in a queue entry with a due time."}
```

## 右栏默认按实现段落精读

默认交付详解版，优先保证读者能靠右栏读完整个实现。每个有实质逻辑的代码段都要有对应的中英文解释。读完一屏，读者应知道输入是什么、这一段具体做了什么、为什么需要这一步、结果交给哪里。复杂处用足篇幅，按源码位置分开写几条。文件概述、章节正文、block 标题各自负责定位，下面的实现还要就地讲透。

1. 先通读函数和调用处。标出输入准备、核心计算、状态变化、条件分支、循环、失败路径与输出。构造器、配置、数据准备、保存和评测也要这样读。跨文件导入应说明它在本文件承担的具体工作。
2. 逐段写 `n` 和可选的 `end`。范围只包住同一动作：两张图等比缩为同高可以一起讲；接着拼画布和绘制预测句是后续动作，分开解释。一个表达式如果决定标签对齐、数值稳定性、停止条件或重试语义，就单独讲它。若一段里的两个动作需要不同理由，就在源码中第二个动作开始处另起一条。
3. 给出能核对的细节。张量变形交代各轴代表什么、变形前后的尺寸及其下游用途；状态更新说明更新前后、谁依赖旧值；分支交代触发条件和两条路径的结果。抽象代码用一个实际允许的输入说明中间值。比如队列重试要算清本轮预算及何时重新入队，多候选搜索要追踪哪条旧序列得到哪个新词。中英文必须传达同样的机制、数值和边界。
4. 短小、直接的实现也值得解释它在系统中的作用。普通标准库导入、纯括号、空白、文档定界符和无额外行为的入口可以留白。已有注释或 TODO 写出了任务名时，仍要在具体实现旁讲清机制。禁止给所有行套模板，也不要用一条泛泛的概述框住整个函数。
5. 长文件用 `blocks` 按计算阶段组织，标题概括该阶段的目的。块内继续写逐段说明。跨多行的说明在桌面与整个源码范围并排，在窄屏跟在该段之后。详细解释直接可读。

例如，下面的一个块对应“任务如何完成一次失败尝试”，内部的两个决定各有落点。实际写作时按目标仓库的行号取证。

```json
{
  "start": 59, "end": 63,
  "summary_zh": "为失败的任务安排下一次尝试",
  "summary_en": "Schedule another attempt after failure",
  "lines": [
    {"n": 59, "end": 61, "zh": "仍有预算才重试。默认预算为 2，先减到 1，因此首次失败后的等待时间是 2^(3−1)=4 秒。", "en": "Retry only with budget remaining. The default budget drops from two to one before backoff is computed, so the first retry waits four seconds."},
    {"n": 62, "end": 63, "zh": "把原函数和实参重新交给 submit，使用刚算出的延迟和剩余预算。新尝试会获得独立的到期时间和队列序号。", "en": "Resubmit the original callable and arguments with the new delay and remaining budget. The new attempt receives its own deadline and queue sequence number."}
  ]
}
```

文件顶层含 `file`、`language`、`blocks`。blocks 按行号递增，无重叠或缺口，覆盖整个文件。逐函数回看其每个执行段能否找到对应说明，尤其检查长范围是否吞掉了第二个判断或状态变更。运行下方复核命令，打开列出的源码位置，为缺讲的逻辑补写中英文；纯样板按上文处理。对于 Python，工具按语句起始行检查，并提示跨越空行后仍沿用前一段说明的位置；其他语言提供基于文本行的待查清单。作者需要判断哪些属于同一个操作，再在生成页实际读一遍项目主流程、核心算法与边界路径，核对解释深度。

## 构建与验收

```sh
python -m mcr.schema <repo>/.mcr/annotations <repo>
python -m mcr.review_notes <repo>
python -m mcr.build <repo> --annotations <repo>/.mcr/annotations --out <repo>/reader.html
```

构建时验证章节、符号、目标文件和源码范围。打开离线 HTML，从首页选一章，点源码链接，确认高亮覆盖实际操作。点顶栏“返回教程”，核对引用仍在刚才的屏幕位置。再从章节目录点“教程首页”，确认一次点击即可看到全书目录。切换中英文，检查两种语言的例子和跳转目标一致。对照扫描清单检查交付范围；说明仍未讲解的部分。选区追问可另外使用 `python -m mcr.serve <repo> --annotations <dir>` 和 `MCR_API_KEY`。
