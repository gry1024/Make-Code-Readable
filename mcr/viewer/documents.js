// Offline document views share the same file routes and source line anchors.
function documentFormat(file) {
  if (/\.(md|markdown|mdown)$/i.test(file.path)) return "markdown";
  return file.table ? "table" : "";
}

function localDestination(from, href) {
  if (/^[a-z][a-z\d+.-]*:|^\/\/|\\/i.test(href)) return null;
  try {
    const base = "https://reader.invalid/" + from.split("/").map(encodeURIComponent).join("/");
    const url = new URL(href, base);
    if (url.origin !== "https://reader.invalid") return null;
    return {path: decodeURIComponent(url.pathname.slice(1)), section: decodeURIComponent(url.hash.slice(1))};
  } catch { return null; }
}

function renderMarkdownDocument(file, parent) {
  const article = el("article", "markdown-document");
  const md = window.markdownit({html:false, linkify:false});
  md.renderer.rules.image = (tokens, i) => {
    const token = tokens[i], href = token.attrGet("src") || "";
    const dest = localDestination(file.path, href);
    const src = dest && DATA.images?.[dest.path];
    const alt = md.utils.escapeHtml(token.content);
    if (src) return '<img src="' + md.utils.escapeHtml(src) + '" alt="' + alt + '" loading="lazy">';
    if (/^https?:\/\//i.test(href))
      return '<a href="' + md.utils.escapeHtml(href) + '" target="_blank" rel="noopener noreferrer">' + (alt || md.utils.escapeHtml(href)) + '</a>';
    return alt;
  };
  article.innerHTML = md.render(file.code);
  const used = new Set();
  article.querySelectorAll("h1,h2,h3,h4,h5,h6").forEach(h => {
    const base = slug(h.textContent);
    let id = base, i = 0;
    while (used.has(id)) id = base + "-" + ++i;
    used.add(id);
    h.dataset.section = id;
  });
  article.querySelectorAll("a[href]").forEach(a => {
    const href = a.getAttribute("href");
    const dest = localDestination(file.path, href);
    if (dest && Object.hasOwn(fileIndexByPath, dest.path)) {
      const q = new URLSearchParams({file:dest.path});
      const range = /^L(\d+)(?:-L?(\d+))?$/.exec(dest.section);
      if (range) {
        q.set("start", range[1]); q.set("end", range[2] || range[1]);
      } else if (dest.section) q.set("section", dest.section);
      a.href = "#" + q;
    } else if (/^(https?:|mailto:)/i.test(href)) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    } else a.removeAttribute("href");
  });
  parent.append(article);
}

function renderTableDocument(file, parent) {
  const data = file.table;
  if (data.error) {
    parent.append(el("p", "document-message", caption("无法解析表格，请查看原文", "Cannot parse this table. Open the source") + " · L" + data.line + " · " + data.error));
    return;
  }
  if (!data.rows.length) {
    parent.append(el("p", "document-message", caption("空表格", "Empty table")));
    return;
  }
  const tools = el("div", "table-tools"), label = el("label"), header = el("input");
  header.type = "checkbox";
  header.checked = data.rows[0].some(value => /\p{L}/u.test(value));
  label.append(header, document.createTextNode(caption("首行作表头", "First row as header")));
  const prev = el("button", "", caption("上一页", "Previous"));
  const next = el("button", "", caption("下一页", "Next"));
  const status = el("span");
  status.setAttribute("role", "status");
  tools.append(label, prev, status, next);
  const wrap = el("div", "table-scroll"), table = el("table", "data-table");
  wrap.append(table);
  parent.append(tools, wrap);
  const width = data.rows.reduce((n, row) => Math.max(n, row.length), 0);
  const pageSize = 100;
  let page = 0;
  function paint() {
    const first = header.checked ? 1 : 0;
    const count = data.rows.length - first;
    const start = first + page * pageSize, end = Math.min(start + pageSize, data.rows.length);
    prev.disabled = page === 0;
    next.disabled = end >= data.rows.length;
    status.textContent = (count ? (start-first+1) + "–" + (end-first) : "0") + " / " + count;
    table.replaceChildren();
    const head = table.createTHead().insertRow();
    head.append(el("th", "", caption("源行", "Line")));
    for (let c = 0; c < width; c++)
      head.append(el("th", "", (header.checked && data.rows[0][c]) || caption("列 ", "Column ") + (c+1)));
    const body = table.createTBody();
    for (let i = start; i < end; i++) {
      const tr = body.insertRow(), a = (data.ends[i-1] || 0) + 1, b = data.ends[i];
      tr.insertCell().append(evidence(file.path, a, b, a === b ? String(a) : a + "–" + b));
      for (let c = 0; c < width; c++) tr.insertCell().textContent = data.rows[i][c] || "";
    }
  }
  header.onchange = () => { page = 0; paint(); };
  prev.onclick = () => { page--; paint(); };
  next.onclick = () => { page++; paint(); };
  paint();
}

function showDocument(file, format, reading) {
  const q = params();
  const source = q.get("view") === "source" || q.has("start");
  const bar = el("nav", "document-views");
  for (const [showSource, title] of [[false, caption("预览", "Preview")], [true, caption("原文与注释", "Source & notes")]]) {
    const route = new URLSearchParams(q);
    for (const key of ["start", "end", "section", "view"]) route.delete(key);
    if (showSource) route.set("view", "source");
    const a = link(route, title);
    if (source === showSource) a.setAttribute("aria-current", "page");
    bar.append(a);
  }
  reading.append(bar);
  if (source) return false;
  if (format === "markdown") renderMarkdownDocument(file, reading);
  else renderTableDocument(file, reading);
  return true;
}
