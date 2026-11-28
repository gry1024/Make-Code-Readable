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

## 右栏按含义对齐

沿每个函数的执行顺序写。先找出输入从哪里来，经过哪些变换、选择或状态更新，输出交给谁，再把每一步的解释放在这一步真正发生的源码旁。读者顺着右栏，应该能自己复述一遍这个函数怎样工作。类和文件总览负责定位，下方的实现仍要展开。对配置文件也跟踪每组值由谁读取、会改变什么行为。

一个短句对应一个目的，使用 `n` 与可选的 `end` 对齐连续源码。两幅图分别 resize 可以合讲为什么要等高。若相邻几行先屏蔽候选词、再选择新词、再更新结束状态，这三个决策分别放在各自所在行。形状变化写清新轴代表什么，跨文件调用写清取回什么、下一步怎样用。简单语句也可能是算法的关键，例如在重排候选前保存父序列，此处值得单独解释。普通导入、纯分隔、收尾括号、文档引号和 main 入口可以留白。

复核时逐个打开有实现的函数，从第一步读到返回，找出会让读者追问“这里怎么就得到下一步了”的断点。在长函数中逐屏查看右栏；连续多个实质操作只有一条泛泛说明时，回到源代码，把各步的作用补到对应行。只有样板、声明或文档的范围可以用空 `lines`。用实际逻辑决定密度，条数和固定行距都不能替代检查。改写旧版时保留有用解释，补齐断点，删除语法复述；禁止用模板自动填充逐行正文。

```json
{"start":40,"end":42,"summary_zh":"同一到期时间如何排序","summary_en":"Breaking ties between deadlines","lines":[{"n":40,"end":42,"zh":"在锁内领取序号，同时提交的任务也会得到不同的排序键。","en":"Claim a sequence number under the lock so concurrent submitters receive distinct tie-breakers."}]}
```

文件顶层需含 `file`、`language`、`blocks`。blocks 按行号递增，无重叠或缺口，覆盖整个文件。每个范围只解释一次。刷新旧阅读页时，要重新阅读原注释，将机械直译改写为按意图分组的解释，优先更新教程引用的实现；交代实际改写范围。

## 构建与验收

```sh
python -m mcr.schema <repo>/.mcr/annotations <repo>
python -m mcr.build <repo> --annotations <repo>/.mcr/annotations --out <repo>/reader.html
```

构建时验证章节、符号、目标文件和源码范围。打开离线 HTML，从首页选一章，点源码链接，确认高亮覆盖实际操作。点顶栏“返回教程”，核对引用仍在刚才的屏幕位置。再从章节目录点“教程首页”，确认一次点击即可看到全书目录。切换中英文，检查两种语言的例子和跳转目标一致。对照扫描清单检查交付范围；说明仍未讲解的部分。选区追问可另外使用 `python -m mcr.serve <repo> --annotations <dir>` 和 `MCR_API_KEY`。
