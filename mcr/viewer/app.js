(function () {
  "use strict";

  var DATA = window.MCR_DATA;
  var state = {
    lang: localStorage.getItem("mcr.lang") || "zh",
    fontSize: parseFloat(localStorage.getItem("mcr.fontSize") || "14"),
    fileIndex: 0,
    serverAvailable: false,
    askContext: null,
    history: [],
    askSession: 0,
    busy: false,
    view: "reader",
    collapsed: Object.create(null)
  };

  var $ = function (id) { return document.getElementById(id); };

  var I18N = {
    zh: {
      askTitle: "代码解读",
      placeholder: "继续追问这段代码… (Enter 发送)",
      autoExplain: "解释这段代码",
      autoPrompt: "用 2-3 句话概括我选中代码的作用，再指出最关键的逻辑或坑。控制在 250 字以内，不要逐行罗列；我追问时再展开细节。",
      noServer: "当前为离线 HTML，未连接本地服务。\n要使用划词提问，请在项目目录运行：\n\npython -m mcr.serve <repo> --annotations <dir>\n\n并设置环境变量 MCR_API_KEY（OpenAI 兼容接口）。",
      thinking: "正在解读选中代码…", error: "请求失败：",
      sendError: "发送失败，请重试。",
      overview: "仓库架构图", overviewCrumb: "仓库架构",
      noAnnotation: "该文件尚未生成注释，仅展示源代码。"
    },
    en: {
      askTitle: "Code Explainer",
      placeholder: "Ask a follow-up about this code… (Enter to send)",
      autoExplain: "Explain this code",
      autoPrompt: "Summarize what my selected code does in 2-3 sentences, then point out the most important logic or pitfall. Keep it under 150 words; don't go line by line — I'll ask follow-ups for details.",
      noServer: "This is an offline HTML file with no local server attached.\nTo enable code questions, run:\n\npython -m mcr.serve <repo> --annotations <dir>\n\nand set MCR_API_KEY (OpenAI-compatible API).",
      thinking: "Explaining the selection…", error: "Request failed: ",
      sendError: "Failed to send. Please retry.",
      overview: "Repository map", overviewCrumb: "Repository architecture",
      noAnnotation: "No annotations for this file yet — showing source code only."
    }
  };
  function t(key) { return I18N[state.lang][key]; }

  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function renderMarkdownLite(text) {
    var esc = escapeHtml(text);
    esc = esc.replace(/```(\w*)\n?([\s\S]*?)```/g, function (_, lang, code) {
      return "<pre><code>" + code.replace(/^\n+|\n+$/g, "") + "</code></pre>";
    });
    esc = esc.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    esc = esc.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    esc = esc.replace(/^#{1,4}\s+(.+)$/gm, "<strong class=\"md-h\">$1</strong>");
    esc = esc.replace(/^[ \t]*[-*]\s+/gm, "• ");
    esc = esc.replace(/\n/g, "<br>");
    return esc;
  }

  // Highlight the whole file once, then split into per-line HTML while
  // re-balancing <span> tags that cross line boundaries (multi-line strings,
  // block comments, etc.), so each rendered line stays independently valid.
  function highlightLines(code, lang) {
    var html;
    try {
      html = hljs.highlight(code, { language: lang, ignoreIllegals: true }).value;
    } catch (e) {
      html = escapeHtml(code);
    }
    var lines = [];
    var stack = [];
    var cur = "";
    var re = /(<span[^>]*>|<\/span>|\n|[^<\n]+|<)/g;
    var m;
    while ((m = re.exec(html)) !== null) {
      var tok = m[0];
      if (tok === "\n") {
        cur += new Array(stack.length + 1).join("</span>");
        lines.push(cur);
        cur = stack.join("");
      } else if (tok === "</span>") {
        stack.pop();
        cur += tok;
      } else if (tok.slice(0, 5) === "<span") {
        stack.push(tok);
        cur += tok;
      } else {
        cur += tok;
      }
    }
    lines.push(cur);
    return lines;
  }

  function applyFontSize() {
    document.documentElement.style.setProperty("--code-font-size", state.fontSize + "px");
    document.documentElement.style.setProperty("--exp-font-size", (state.fontSize + 0.5) + "px");
    localStorage.setItem("mcr.fontSize", String(state.fontSize));
  }

  var fileIndexByPath = Object.create(null);
  DATA.files.forEach(function (f, i) { fileIndexByPath[f.path] = i; });

  /*__MCR_GUIDE__*/
  /*__MCR_DOCUMENTS__*/
  /*__MCR_ARCHITECTURE__*/

  function buildNested(paths) {
    var root = { dirs: Object.create(null), files: [] };
    paths.forEach(function (p) {
      var parts = p.split("/");
      var node = root;
      for (var i = 0; i < parts.length - 1; i++) {
        var d = parts[i];
        if (!node.dirs[d]) {
          node.dirs[d] = { dirs: Object.create(null), files: [], path: parts.slice(0, i + 1).join("/") };
        }
        node = node.dirs[d];
      }
      node.files.push(p);
    });
    return root;
  }

  const treePaths = DATA.tree?.length ? DATA.tree : DATA.files.map(file => file.path);
  const repoTree = buildNested(treePaths);
  const annotatedCount = DATA.files.filter(f => f.blocks.length || (f.note_zh && f.note_en)).length;
  // Expand directories with annotated source in the file explorer.
  const guidedDirs = new Set();
  function parents(path) {
    const parts = path.split("/");
    return parts.slice(0, -1).map((_, i) => parts.slice(0, i + 1).join("/"));
  }
  DATA.files.filter(f => f.blocks.length).forEach(f => parents(f.path).forEach(p => guidedDirs.add(p)));
  (DATA.tree || []).forEach(path => parents(path).forEach(p => {
    if (!guidedDirs.has(p)) state.collapsed[p] = true;
  }));

  function renderTree() {
    var tree = $("file-tree");
    tree.innerHTML = "";
    $("overview-btn").setAttribute("aria-current", state.view === "repository" ? "page" : "false");
    $("repo-name").textContent = DATA.repo;
    $("annotation-status").textContent = DATA.map_only !== false
      ? caption("地图预览 · 附注文件 ", "Map preview · files with notes ") + annotatedCount + "/" + DATA.files.length
      : caption("全文注释已验收 · ", "Annotation coverage · ") + DATA.files.length + "/" + DATA.files.length;

    const filter = $("file-filter");
    filter.placeholder = caption("搜索文件或路径  /", "Find a file or path  /");
    filter.setAttribute("aria-label", filter.placeholder);
    const query = filter.value.trim().toLowerCase();
    const matches = query ? treePaths.filter(path => path.toLowerCase().includes(query)) : [];
    const status = $("filter-status");
    status.hidden = !query;
    status.textContent = query ? caption("匹配 " + matches.length + " 个文件", matches.length + " matching files") : "";

    function walk(node, container, depth) {
      Object.keys(node.dirs).sort().forEach(function (name) {
        var d = node.dirs[name];
        var collapsed = !!state.collapsed[d.path];
        var row = document.createElement("button");
        row.className = "tree-dir";
        row.style.paddingLeft = (12 + depth * 14) + "px";
        var arrow = document.createElement("span");
        arrow.className = "arrow";
        arrow.textContent = collapsed ? "▸" : "▾";
        row.appendChild(arrow);
        row.appendChild(document.createTextNode(" " + name));
        row.setAttribute("aria-expanded", String(!collapsed));
        row.onclick = function () {
          if (collapsed) delete state.collapsed[d.path]; else state.collapsed[d.path] = true;
          renderTree();
        };
        container.appendChild(row);
        if (!collapsed) walk(d, container, depth + 1);
      });
      node.files.forEach(function (p) {
        var idx = fileIndexByPath[p];
        var f = idx !== undefined ? DATA.files[idx] : null;
        var btn = document.createElement("button");
        btn.className = "tree-file";
        if (state.view === "reader" && idx === state.fileIndex) btn.classList.add("active");
        if (idx === undefined) btn.classList.add("disabled");
        btn.style.paddingLeft = (26 + depth * 14) + "px";
        const base = p.split("/").pop();
        const ext = base.includes(".") ? base.split(".").pop().toLowerCase() : "";
        const icon = el("span", "file-icon");
        icon.dataset.ext = ext;
        icon.setAttribute("aria-hidden", "true");
        btn.append(icon, document.createTextNode(query ? p : base));
        btn.title = p;
        btn.dataset.path = p;
        if (state.view === "structure" && params().get("outline") === p) btn.classList.add("active");
        if (idx === undefined) btn.disabled = true;
        if (f && f.blocks.length) {
          var dot = document.createElement("span");
          dot.className = "ann-dot";
          dot.title = state.lang === "zh" ? "已生成注释" : "Annotated";
          btn.appendChild(dot);
        }
        if (idx !== undefined) btn.onclick = function () { openPath(p); };
        container.appendChild(btn);
      });
    }
    walk(query ? {dirs: {}, files: matches} : repoTree, tree, 0);
  }

  function tutorialOrigin() {
    if (history.state?.origin) return history.state.origin;
    // A source citation opened in a new tab has the chapter and reference in its URL.
    const q = params();
    if (q.has("file") && q.get("from") === "tree")
      return {hash: "#" + new URLSearchParams({node:q.get("file")})};
    if (q.has("file") && q.has("module"))
      return {hash: "#" + new URLSearchParams({module:q.get("module")})};
    if (!q.has("file") || !(q.has("chapter") || q.has("ref"))) return null;
    const target = new URLSearchParams();
    if (q.has("chapter")) target.set("chapter", q.get("chapter"));
    else target.set("book","1");
    if (q.has("ref")) target.set("at", q.get("ref"));
    return {hash: "#" + target.toString()};
  }

  function saveBoardPosition() {
    const tree = activeBoardSnapshot();
    if (tree) history.replaceState({...history.state, tree}, "", location.href);
    return tree;
  }

  function setNavigation(collapsed, focus = false) {
    $("expand-label").textContent = caption("展开导航", "Navigation");
    $("collapse-label").textContent = caption("收起", "Hide");
    $("sidebar").classList.toggle("collapsed", collapsed);
    $("sidebar-toggle").classList.toggle("hidden", !collapsed);
    for (const [id, label] of [["sidebar-toggle", caption("展开导航栏", "Expand navigation")],
                                ["sidebar-collapse", caption("收起导航栏", "Collapse navigation")]]) {
      $(id).setAttribute("aria-label", label);
      $(id).setAttribute("aria-expanded", String(!collapsed));
      $(id).title = label;
    }
    if (focus) {
      sessionStorage.setItem("mcr.sidebar:" + location.pathname, collapsed ? "collapsed" : "open");
      $(collapsed ? "sidebar-toggle" : "sidebar-collapse").focus();
    }
  }

  function navigate(hash, anchor) {
    const tree = saveBoardPosition();
    const previous = history.state || {};
    const target = new URLSearchParams(hash.slice(1));
    let next = null;
    if (target.has("file")) {
      let origin = target.has("module") ? {hash: "#" + new URLSearchParams({module:target.get("module")})} : tutorialOrigin();
      if (anchor?.classList.contains("book-source")) {
        origin = { hash:location.hash || "#overview", ref:target.get("ref"),
          offset:anchor.getBoundingClientRect().top - $("content").getBoundingClientRect().top };
        history.replaceState({resume:origin}, "", location.href);
      }
      if (origin) next = {origin};
    } else if (previous.origin?.hash === hash) {
      next = {resume:previous.origin};
    }
    if (target.has("outline") && tree && !tree.key) next = {parent:location.hash || "#overview"};
    if (hash !== location.hash) history.pushState(next, "", hash);
    followLocation();
  }

  // Resolve internal links during the click so the visible selection and URL
  // always agree. Modified clicks retain the browser's native tab behavior.
  document.addEventListener("click", function (event) {
    const a = event.target.closest("a[href^='#']");
    if (!a || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    if (a.id === "structure-back" && history.state?.parent) {
      saveBoardPosition();
      history.back();
    } else navigate(a.hash, a);
  });

  function openPath(path) {
    const hash = "#" + new URLSearchParams({file:path});
    navigate(hash);

  }

  function selectFile(i) {
    leaveBoard();
    $("app").classList.remove("board-open");
    parents(DATA.files[i].path).forEach(p => delete state.collapsed[p]);
    state.fileIndex = i;
    state.view = "reader";
    $("overview").classList.add("hidden");
    $("reading").classList.remove("hidden");
    renderTree();
    renderFile();
    $("content").scrollTop = 0;
  }

  function showOverview() {
    state.view = "overview";
    $("tutorial-return").classList.add("hidden");
    $("reading").classList.add("hidden");
    $("file-note").classList.remove("visible");
    $("overview").classList.remove("hidden");
    $("crumb").textContent = t("overviewCrumb");
    renderOverview();
    $("content").scrollTop = history.state?.readingScroll || 0;
  }

  function renderOverview() {
    var ov = $("overview");
    leaveBoard();
    ov.replaceChildren();
    ov.classList.remove("whiteboard", "file-board");
    $("app").classList.remove("board-open");
    if (params().has("book") || params().has("chapter") || params().has("at") || params().has("section")) {
      if (firstEdition) renderBook(ov);
      else if (chapters.length) renderTutorial(ov);
      if (ov.childElementCount) { renderTree(); return; }
    }
    const requested = params().get("outline");
    const filePath = requested && treePaths.includes(requested) ? requested : "";
    state.view = filePath ? "structure" : "repository";
    if (filePath) parents(filePath).forEach(p => delete state.collapsed[p]);
    renderTree();
    $("app").classList.add("board-open");
    ov.classList.add("whiteboard");
    renderArchitecture(ov, filePath);
  }

  function renderFile() {
    var f = DATA.files[state.fileIndex];
    if (!f) { $("reading").innerHTML = ""; return; }
    const back = $("tutorial-return");
    const origin = tutorialOrigin();
    back.classList.toggle("hidden", !origin || !/^(?:#chapter=|#book=)/.test(origin.hash));
    if (origin) back.href = origin.hash;
    back.textContent = caption("← 返回文章", "← Back to article");
    $("crumb").replaceChildren();
    if (chapters.length && params().has("chapter")) {
      $("crumb").append(chapterLink(currentChapter(), currentChapter().title[state.lang]), "  ›  ");
    }
    $("crumb").append(f.path + "  ·  " + f.language);
    var note = $("file-note");
    var isRaw = !f.blocks.length;
    renderFileIntro(f, note);

    var reading = $("reading");
    reading.innerHTML = "";
    reading.classList.toggle("raw", isRaw);
    const format = documentFormat(f);
    if (format && showDocument(f, format, reading)) return;
    var rawLines = f.code.replace(/\t/g, "    ").split("\n");
    var codeLines = highlightLines(f.code.replace(/\t/g, "    "), f.language);
    var key = state.lang;

    var blocks = isRaw
      ? [{ start: 1, end: rawLines.length - (rawLines[rawLines.length - 1] === "" ? 1 : 0), lines: [] }]
      : f.blocks;
    blocks.forEach(function (b) {
      if (b.end < b.start) return;
      var block = document.createElement("div");
      block.className = "block";

      var header = document.createElement("div");
      header.className = "block-header";
      if (isRaw || !b["summary_" + key]) header.style.display = "none";
      var range = document.createElement("span");
      range.className = "range";
      range.textContent = "L" + b.start + "–" + b.end;
      var summary = document.createElement("span");
      summary.className = "summary";
      summary.innerHTML = b["summary_" + key] ? renderMarkdownLite(b["summary_" + key]) : "";
      header.appendChild(range);
      header.appendChild(summary);
      header.onclick = function () { block.classList.toggle("focused"); };
      block.appendChild(header);

      var expByLine = {};
      (b.lines || []).forEach(function (ln) { expByLine[ln.n] = ln; });

      let rowContainer = block;
      let passageEnd = 0;
      for (var n = b.start; n <= b.end; n++) {
        if (n > passageEnd) rowContainer = block;
        var row = document.createElement("div");
        row.className = "row";
        row.dataset.line = n;
        var codeCell = document.createElement("div");
        codeCell.className = "code-cell";
        var lineno = document.createElement("span");
        lineno.className = "lineno";
        lineno.textContent = n;
        var code = document.createElement("code");
        code.className = "code hljs";
        var idx = n - 1;
        code.innerHTML = (idx < codeLines.length && codeLines[idx]) || " ";
        codeCell.appendChild(lineno);
        codeCell.appendChild(code);

        var expCell = document.createElement("div");
        expCell.className = "exp-cell";
        const explanation = expByLine[n];
        if (explanation) {
          expCell.dataset.start = n;
          expCell.dataset.end = explanation.end || n;
          if (explanation.end > n) {
            expCell.append(evidence(f.path, n, explanation.end, "L" + n + "–" + explanation.end));
          }
          for (const paragraph of explanation[key].split(/\n\s*\n/)) {
            const words = el("p", "passage-note");
            words.innerHTML = renderMarkdownLite(paragraph);
            expCell.append(words);
          }
        }

        row.appendChild(codeCell);
        if (explanation && explanation.end > n) {
          // Give prose the height of the whole passage without stretching its first code line.
          const passage = el("div", "passage");
          rowContainer = el("div", "passage-lines");
          passageEnd = explanation.end;
          passage.append(rowContainer, expCell);
          block.appendChild(passage);
        } else {
          row.appendChild(expCell);
        }
        row.onclick = function () {
          var wasPinned = document.querySelector(".row.pinned");
          if (wasPinned) wasPinned.classList.remove("pinned");
          if (wasPinned !== this) this.classList.add("pinned");
        };
        rowContainer.appendChild(row);
      }
      reading.appendChild(block);
    });
  }

  function applyLang() {
    localStorage.setItem("mcr.lang", state.lang);
    document.documentElement.lang = state.lang === "zh" ? "zh" : "en";
    $("lang-toggle").textContent = state.lang === "zh" ? "EN" : "中";
    document.querySelector("#ask-panel .ask-title").textContent = t("askTitle");
    $("ask-input").placeholder = t("placeholder");
    $("overview-label").textContent = t("overview");
    setNavigation($("sidebar").classList.contains("collapsed"));
    followLocation();
  }

  // ---------- selection → instant AI explanation ----------

  document.addEventListener("mouseup", function (e) {
    if ($("ask-panel").contains(e.target)) return;
    setTimeout(function () {
      var sel = window.getSelection();
      if (!sel || sel.isCollapsed || !sel.toString().trim()) return;
      var anchor = sel.anchorNode;
      if (!anchor) return;
      var el = anchor.nodeType === 3 ? anchor.parentElement : anchor;
      var codeCell = el.closest ? el.closest(".code-cell") : null;
      if (!codeCell) return;

      var f = DATA.files[state.fileIndex];
      var startRow = codeCell.closest(".row");
      var focusEl = sel.focusNode && sel.focusNode.nodeType === 3
        ? sel.focusNode.parentElement : sel.focusNode;
      var endCell = focusEl && focusEl.closest ? focusEl.closest(".code-cell") : null;
      var endRow = endCell ? endCell.closest(".row") : startRow;
      var l1 = startRow ? parseInt(startRow.dataset.line, 10) : null;
      var l2 = endRow ? parseInt(endRow.dataset.line, 10) : l1;
      var text = sel.toString();
      if (l1 && l2 && l1 !== l2) {
        // A cross-row DOM selection also captures the right-pane explanation
        // cells. Rebuild the snippet from the actual source lines instead.
        var lo = Math.min(l1, l2), hi = Math.max(l1, l2);
        text = f.code.split("\n").slice(lo - 1, hi).join("\n");
      }
      if (text.length > 8000) text = text.slice(0, 8000);
      state.askContext = {
        file: f.path,
        language: f.language,
        selection: text,
        line: l1 && l2 ? Math.min(l1, l2) : l1,
        lineEnd: l1 && l2 ? Math.max(l1, l2) : l2
      };
      openAsk();
      if (state.serverAvailable) {
        askModel(t("autoExplain"), t("autoPrompt"));
      }
    }, 10);
  });

  function openAsk() {
    state.askSession++;
    state.busy = false;
    $("ask-send").disabled = false;
    $("ask-panel").classList.remove("hidden");
    var ctx = state.askContext;
    var ctxEl = $("ask-context");
    if (ctx) {
      var range = ctx.line ? (ctx.lineEnd && ctx.lineEnd !== ctx.line
        ? " · L" + ctx.line + "–" + ctx.lineEnd : " · L" + ctx.line) : "";
      ctxEl.textContent = ctx.file + range + "\n" +
        (ctx.selection.length > 600 ? ctx.selection.slice(0, 600) + " …" : ctx.selection);
      ctxEl.classList.remove("hidden");
    } else {
      ctxEl.classList.add("hidden");
    }
    $("ask-messages").innerHTML = "";
    state.history = [];
    if (!state.serverAvailable) {
      addMessage("ai", t("noServer"), true);
    }
  }

  function addMessage(role, text, raw) {
    var wrap = $("ask-messages");
    var div = document.createElement("div");
    div.className = "msg " + role;
    var label = document.createElement("div");
    label.className = "role";
    label.textContent = role === "user" ? (state.lang === "zh" ? "你" : "You") : "AI";
    var body = document.createElement("div");
    body.className = "body";
    if (raw) body.textContent = text; else body.innerHTML = renderMarkdownLite(text);
    div.appendChild(label);
    div.appendChild(body);
    wrap.appendChild(div);
    wrap.scrollTop = wrap.scrollHeight;
    return body;
  }

  function askModel(displayQuestion, prompt) {
    if (state.busy) return;
    state.busy = true;
    var session = state.askSession;
    addMessage("user", displayQuestion, true);
    var aiBody = addMessage("ai", t("thinking"), true);
    aiBody.classList.add("thinking");
    $("ask-send").disabled = true;
    var ctx = state.askContext || {};

    function scrollBottom() { $("ask-messages").scrollTop = $("ask-messages").scrollHeight; }

    fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        file: ctx.file || "",
        language: ctx.language || "",
        selection: ctx.selection || "",
        line: ctx.line || null,
        line_end: ctx.lineEnd || null,
        question: prompt,
        lang: state.lang,
        history: state.history
      })
    }).then(function (r) {
      var ctype = r.headers.get("Content-Type") || "";
      if (!r.ok || ctype.indexOf("text/plain") === -1 || !r.body) {
        return r.json().then(function (data) {
          throw new Error(data.error || ("HTTP " + r.status));
        });
      }
      // Streamed plain-text answer: render tokens as they arrive.
      var reader = r.body.getReader();
      var decoder = new TextDecoder();
      var acc = "";
      var started = false;
      function pump() {
        return reader.read().then(function (res) {
          if (session !== state.askSession) { reader.cancel(); return null; }
          if (res.done) {
            state.history.push({ role: "user", content: prompt });
            state.history.push({ role: "assistant", content: acc });
            return null;
          }
          acc += decoder.decode(res.value, { stream: true });
          if (!started && acc.trim()) {
            started = true;
            aiBody.classList.remove("thinking");
          }
          if (started) {
            aiBody.innerHTML = renderMarkdownLite(acc);
            scrollBottom();
          }
          return pump();
        });
      }
      return pump();
    }).catch(function (err) {
      if (session !== state.askSession) return;
      aiBody.classList.remove("thinking");
      aiBody.textContent = t("error") + err.message;
    }).finally(function () {
      if (session !== state.askSession) return;
      state.busy = false;
      $("ask-send").disabled = false;
      $("ask-input").focus();
      scrollBottom();
    });
  }

  function sendQuestion() {
    var input = $("ask-input");
    var q = input.value.trim();
    if (!q || !state.serverAvailable || state.busy) return;
    input.value = "";
    askModel(q, q);
  }

  function checkServer() {
    if (location.protocol === "file:") return;
    fetch("/api/health").then(function (r) { return r.json(); }).then(function (d) {
      state.serverAvailable = !!(d && d.ok && d.llm);
    }).catch(function () { state.serverAvailable = false; });
  }

  // ---------- wire up ----------

  $("sidebar-toggle").onclick = () => setNavigation(false, true);
  $("sidebar-collapse").onclick = () => setNavigation(true, true);
  $("file-filter").addEventListener("input", renderTree);
  $("file-filter").addEventListener("keydown", event => {
    if (event.key === "Escape") {
      event.preventDefault();
      $("file-filter").value = "";
      renderTree();
    }
  });
  document.addEventListener("keydown", event => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey ||
        event.target.closest("input, textarea, select, [contenteditable=true]")) return;
    event.preventDefault();
    setNavigation(false);
    $("file-filter").focus();
  });
  window.addEventListener("pagehide", saveBoardPosition);
  $("overview-btn").onclick = function () {
    navigate("#overview");
  };
  window.addEventListener("hashchange", followLocation);
  $("lang-toggle").onclick = function () {
    saveBoardPosition();
    state.lang = state.lang === "zh" ? "en" : "zh";
    applyLang();
  };
  $("font-dec").onclick = function () { state.fontSize = Math.max(10, state.fontSize - 1); applyFontSize(); };
  $("font-inc").onclick = function () { state.fontSize = Math.min(22, state.fontSize + 1); applyFontSize(); };
  $("ask-close").onclick = function () {
    state.askSession++;
    state.busy = false;
    $("ask-panel").classList.add("hidden");
  };
  $("ask-send").onclick = sendQuestion;
  $("ask-input").addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      sendQuestion();
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      state.askSession++;
      state.busy = false;
      $("ask-panel").classList.add("hidden");
    }
  });

  applyFontSize();
  setNavigation(sessionStorage.getItem("mcr.sidebar:" + location.pathname) === "collapsed");
  state.view = "overview";
  applyLang();
  checkServer();
})();
