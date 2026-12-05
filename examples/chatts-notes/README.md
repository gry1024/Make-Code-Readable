# 重建 ChatTS 读本

读本使用清华大学与字节跳动开源的 ChatTS。这里保存六个真实文件的双语行号注解，源码与固定提交逐文件核对。上游 LICENSE 随源码进入读本。[ChatTS 源码](https://github.com/NetManAIOps/ChatTS/tree/a16ca1a7bd2d0cbe1dd40af37cb5658e7008357e) · [上游 MIT 许可](https://github.com/NetManAIOps/ChatTS/blob/a16ca1a7bd2d0cbe1dd40af37cb5658e7008357e/LICENSE)

从 Make-Code-Readable 仓库根目录运行：

```sh
git clone https://github.com/NetManAIOps/ChatTS.git ../ChatTS
git -C ../ChatTS checkout a16ca1a7bd2d0cbe1dd40af37cb5658e7008357e
python -m mcr ../ChatTS --map-only --annotations examples/chatts-notes -o chatts-reader.html --open
```

打开左侧的 `chatts/utils/vllm_stream_qa.py`，读第 41–50 行的时间序列提取，以及第 52–59 行的增量输出。读本只读取源码，无需下载模型或运行 ChatTS 推理。
