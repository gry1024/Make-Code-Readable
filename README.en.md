# Make Code Readable

Explore a repository as a file tree, open a file's symbol map, then read the source beside line-linked explanations in English or Chinese. Share the result as one offline HTML file.

[Download the ChatTS reader](https://github.com/gry1024/Make-Code-Readable/raw/refs/heads/main/examples/chatts-reader.html) · [中文](README.md)

![The ChatTS source tree in the actual reader](docs/overview.png)

**Try a real question.** How does ChatTS print just the newly generated tokens when its model returns the entire answer so far? Open the downloaded file, click **EN**, press `/`, search for `vllm_stream` and open the result. Lines 55–58 explain why the second update from “time” to “time series” prints only “ series”. The snapshot contains 63 paths, 58 browsable source files and six annotated files. [Source and reproduction instructions](examples/chatts-notes/README.md)

## Read your own repository

With Python 3.10+:

```sh
git clone https://github.com/gry1024/Make-Code-Readable.git
cd Make-Code-Readable
python -m mcr . --open
```

Replace `.` with your repository. The command writes `reader.html` there. Set `-o` for a different destination. To run from anywhere, install the checkout with `python -m pip install .`, then use `mcr <repo> --open`.

Click a file on the board to inspect its structure. Click its sidebar entry to read source. The map builds from local files. For line-linked bilingual commentary, ask your coding agent to follow the bundled skill, or pass an existing annotation directory with `--annotations`. [Authoring workflow](SKILL.md)

## Contributors welcome

Real reading cases, language support, accessibility improvements and corrections to individual explanations are welcome. Include a small public example and the expected result. Run `python -m unittest discover -s tests` before submitting. [Issues](https://github.com/gry1024/Make-Code-Readable/issues) · [Pull requests](https://github.com/gry1024/Make-Code-Readable/pulls) · [MIT](LICENSE) · [Third-party credits](README.md#致谢与许可)
