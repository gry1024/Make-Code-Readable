# Tutorial: demo-project

Follow a delayed send from a captured call to a scheduled entry, a worker and a potential retry. Then compare three independent timing policies in the browser: HTTP retries, debouncing and polling.

```mermaid
flowchart TD
    A0["Capturing a call as a job"]
    A1["Deadlines and stable queue ordering"]
    A2["One attempt in a worker thread"]
    A3["Why a retry is a fresh queue entry"]
    A4["A shared deadline for browser retries"]
    A5["Bursts of events and serial polling"]
    A0 -- "call and arguments" --> A1
    A1 -- "claim earliest entry" --> A2
    A2 -- "invocation raises" --> A3
    A3 -- "resubmit with delay" --> A1
```

## Chapters

1. [Capturing a call as a job](01_把一次调用装进任务.md)
2. [Deadlines and stable queue ordering](02_到期时间与稳定排序.md)
3. [One attempt in a worker thread](03_工作线程的一次尝试.md)
4. [Why a retry is a fresh queue entry](04_重试为何再次入队.md)
5. [A shared deadline for browser retries](05_浏览器请求共享的时间预算.md)
6. [Bursts of events and serial polling](06_连续事件与串行轮询.md)


---

Tutorial workflow adapted from [PocketFlow-Tutorial-Codebase-Knowledge](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge)