// Render upstream index.md and NN_concept.md as independent offline pages.
const editions = DATA.book || {};
const editionFor = lang => editions[lang] || editions.zh || editions.en;
const firstEdition = editionFor("zh");
const slug = s => s.trim().toLowerCase().replace(/[^\p{L}\p{N}_ -]/gu, "").replace(/\s+/g, "-");
const bookId = i => String(i + 1).padStart(2, "0");
function bookChapters() {
  if (!firstEdition) return DATA.structure.chapters || [];
  return firstEdition.chapters.map((page,i) => {
    const zh = editionFor("zh").chapters[i], en = editionFor("en").chapters[i];
    return {id:bookId(i), title:{zh:zh.title,en:en.title}, refs:zh.refs.map(r => {
      const peer = en.refs.find(x => x.file===r.file && x.start===r.start && x.end===r.end);
      return {...r,zh:r.label.replaceAll("`",""),en:(peer ? peer.label : r.label).replaceAll("`","")};
    })};
  });
}

let diagramNumber = 0;
async function drawBookDiagram(pre, source, edition, indexPage) {
  const figure = el("figure", "book-diagram");
  pre.replaceWith(figure);
  // Keep renderer configuration under the host's control, including for imported books.
  if (/^\s*(?:%%\s*\{|---)/m.test(source)) { figure.append(pre); return; }
  try {
    const output = await mermaid.render("bookDiagram" + ++diagramNumber, source);
    figure.innerHTML = output.svg;
    if (indexPage) figure.querySelectorAll("g.node").forEach(node => {
      const label = node.querySelector(".nodeLabel")?.textContent.trim();
      const i = edition.chapters.findIndex(ch => ch.title.replace(/"/g,"") === label);
      if (i < 0) return;
      const open = () => navigate("#chapter=" + bookId(i));
      node.setAttribute("role","link");
      node.setAttribute("tabindex","0");
      node.setAttribute("aria-label",label);
      node.onclick = open;
      node.onkeydown = e => { if (e.key === "Enter") open(); };
    });
  } catch {
    figure.replaceChildren(pre);
  }
}
function renderBook(container) {
  const edition = editionFor(state.lang);
  const i = chapters.findIndex(ch => ch.id === params().get("chapter"));
  const current = edition.chapters[i];
  const nav = el("details", "book-nav");
  nav.open = !matchMedia("(max-width: 900px)").matches;
  nav.append(el("summary","",caption("教程目录","Contents")));
  const contents = el("nav");
  contents.append(link({},"‹ " + caption("教程首页","Tutorial home")));
  chapters.forEach((ch,n) => {
    const a = chapterLink(ch, bookId(n) + "   " + ch.title[state.lang]);
    if (n === i) a.setAttribute("aria-current","page");
    contents.append(a);
  });
  nav.append(contents);
  const article = el("article","book-page");
  const md = window.markdownit({html:false, linkify:false});
  md.renderer.rules.image = (tokens,n) => md.utils.escapeHtml(tokens[n].content);
  article.innerHTML = md.render(current ? current.markdown : edition.index);
  if (!current) {
    const list = article.querySelector("ol");
    const title = list?.previousElementSibling;
    const diagram = article.querySelector("pre:has(.language-mermaid)");
    if (list && diagram && title?.tagName === "H2") {
      const spread = el("div","book-index-spread");
      const directory = el("section","book-directory");
      const map = el("section","book-index-diagram");
      diagram.before(spread);
      directory.append(title,list);
      map.append(el("h2","",caption("架构图","Architecture")),diagram);
      spread.append(directory,map);
    }
  }
  const layout = el("div",current ? "book-layout" : "book-home");
  if (current) layout.append(nav);
  layout.append(article);
  container.append(layout);
  const headings = new Map();
  article.querySelectorAll("h1,h2,h3,h4,h5,h6").forEach(h => {
    const base = slug(h.textContent);
    let key = base, n = 0;
    while (headings.has(key)) key = base + "-" + ++n;
    headings.set(key,h);
  });
  let refIndex = 0;
  article.querySelectorAll("a[href]").forEach(a => {
    const href = a.getAttribute("href");
    let dest;
    try { dest = decodeURIComponent(href); } catch { return; }
    if (dest.startsWith("source:")) {
      const ref = /^source:(.+)#L(\d+)(?:-L?(\d+))?$/.exec(dest);
      if (!ref) { a.removeAttribute("href"); return; }
      const q = {file:ref[1],start:ref[2],end:ref[3] || ref[2],ref:refIndex++};
      if (current) q.chapter = bookId(i);
      a.href = "#" + new URLSearchParams(q);
      a.classList.add("book-source");
    } else if (/^https?:\/\//i.test(dest)) {
      a.target="_blank"; a.rel="noopener noreferrer";
    } else {
      const [name,section] = dest.replace(/^\.\//,"").split("#");
      let target = name ? edition.chapters.findIndex(c => c.name===name) : i;
      if (name && target < 0 && name !== "index.md") { a.removeAttribute("href"); return; }
      const q = new URLSearchParams();
      if (target >= 0) q.set("chapter",bookId(target));
      if (section) q.set("section",section);
      a.href = "#" + (q.toString() || "overview");
    }
  });
  const diagrams = [];
  article.querySelectorAll("pre > code").forEach(code => {
    if (code.className === "language-mermaid") {
      diagrams.push(drawBookDiagram(code.parentElement,code.textContent,edition,!current));
    } else if (window.hljs && hljs.getLanguage(code.className.slice(9))) hljs.highlightElement(code);
  });
  if (current) {
    const steps = el("nav","book-steps");
    if (i>0) steps.append(chapterLink(chapters[i-1],"‹ " + chapters[i-1].title[state.lang]));
    if (i+1<chapters.length) steps.append(chapterLink(chapters[i+1],chapters[i+1].title[state.lang] + " ›"));
    article.append(steps);
  }
  const heading = headings.get(params().get("section"));
  const resume = history.state?.resume;
  const anchor = resume && article.querySelectorAll(".book-source")[Number(resume.ref)];
  if (anchor && resume.hash === (location.hash || "#overview")) {
    const content = $("content");
    const restore = () => {
      if (!article.isConnected) return;
      content.scrollTop += anchor.getBoundingClientRect().top - content.getBoundingClientRect().top - resume.offset;
    };
    // Diagrams can change the height above the citation after the first paint.
    // Honour any new reading gesture while those diagrams are being laid out.
    let interrupted = false;
    const cancel = () => { interrupted = true; };
    const gestures = ["wheel", "touchstart", "pointerdown", "keydown"];
    gestures.forEach(type => window.addEventListener(type, cancel, {passive:true}));
    const align = () => { if (!interrupted) restore(); };
    requestAnimationFrame(align);
    Promise.allSettled(diagrams).then(() => requestAnimationFrame(() => {
      align();
      gestures.forEach(type => window.removeEventListener(type, cancel));
    }));
  } else if (params().has("at")) {
    const cited = article.querySelectorAll(".book-source")[Number(params().get("at"))];
    Promise.allSettled(diagrams).then(() => {
      if (cited?.isConnected) cited.scrollIntoView({block:"center"});
    });
  } else if (heading) requestAnimationFrame(() => heading.scrollIntoView());
}
if (firstEdition) mermaid.initialize({startOnLoad:false,securityLevel:"strict",theme:"neutral",
  flowchart:{htmlLabels:false,useMaxWidth:true},sequence:{useMaxWidth:true},suppressErrorRendering:true});
