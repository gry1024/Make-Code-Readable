# Make Code Readable

Explore a repository as a file tree, open a file's symbol map, then read the source beside line-linked explanations in English or Chinese. Share the result as one offline HTML file.

[Download the fully annotated reader](https://github.com/gry1024/Make-Code-Readable/raw/refs/heads/main/examples/reader.html) · [Download the ChatTS map preview](https://github.com/gry1024/Make-Code-Readable/raw/refs/heads/main/examples/chatts-reader.html) · [中文](README.md)

![The ChatTS source tree in the actual reader](docs/overview.png)

**Try a real question.** How does ChatTS print just the newly generated tokens when its model returns the entire answer so far? Open the ChatTS preview, click **EN**, press `/`, search for `vllm_stream` and open the result. Lines 55–58 explain why the second update from “time” to “time series” prints only “ series”. The snapshot contains 63 paths, 59 browsable source files and six annotated files. [Source and reproduction instructions](examples/chatts-notes/README.md)

## Read your own repository

With Python 3.10+:

```sh
git clone https://github.com/gry1024/Make-Code-Readable.git
cd Make-Code-Readable
python -m mcr examples/demo-project -o reader.html --open
```

This builds the included fully annotated example. Open its README, follow its CSV link, then select a table row number to inspect the original text. Markdown, CSV and TSV previews work offline.

For your own repository, ask your agent to run `python -m mcr <repo> --open`. It writes bilingual explanations for every readable file and resumes long sources in 100-line windows. Exit code 3 means the agent has another authoring prompt to answer. A full build checks every nonblank source line, allowing up to two lines per code explanation. Use `--map-only` for a map preview with partial or no notes. To use the CLI from anywhere, run `python -m pip install .` from the tool checkout. [Authoring workflow](SKILL.md)

## Contributors welcome

Real reading cases, language support, accessibility improvements and corrections to individual explanations are welcome. Include a small public example and the expected result. Run `python -m unittest discover -s tests` before submitting. [Issues](https://github.com/gry1024/Make-Code-Readable/issues) · [Pull requests](https://github.com/gry1024/Make-Code-Readable/pulls) · [MIT](LICENSE) · [Third-party credits](README.md#致谢与许可)
