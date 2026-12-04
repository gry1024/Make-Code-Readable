// The file explorer and the whiteboard share a single inventory and source routes.
const boardViews = new Map();
let activeBoardSnapshot = () => null;
let leaveBoard = () => {};
const branchColors = ["#3768a6", "#258171", "#936036", "#765aa7", "#a34f6e", "#45758b"];

function boardIcon(kind) {
  const shapes = {
    root: "M4 3.5h12v13H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 1-2Zm1 10h11M6 4v9",
    dir: "M2 5a1 1 0 0 1 1-1h4l2 2h7a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1Z",
    file: "M5 2.5h6l4 4v10H5Zm6 0v4h4M7.5 10h5M7.5 13h3.5",
    type: "M3 5 10 2l7 3-7 3Zm0 0v9l7 4 7-4V5m-7 3v10",
    routine: "M15 3h-2c-2 0-3 2-3.5 5l-1 5c-.5 3-1.5 4-4 4H3M6 9h8",
    field: "m10 3 7 7-7 7-7-7Z",
    entry: "M4 10h10m-5-5 5 5-5 5m7-12v14",
    fit: "M7 3H3v4m10-4h4v4M3 13v4h4m10-4v4h-4"
  };
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 20 20");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", shapes[kind]);
  svg.append(path);
  return svg;
}

function boardTree() {
  const byPath = new Map();
  function visit(path, name, branch, dir) {
    const node = {path, name, branch, parent: null, kind: dir ? (path ? "dir" : "root") : "file",
      children: [], count: dir ? 0 : 1};
    byPath.set(path, node);
    if (dir) {
      Object.keys(dir.dirs).sort().forEach((key, index) => {
        const child = dir.dirs[key];
        const color = path ? branch : branchColors[index % branchColors.length];
        node.children.push(visit(child.path + "/", key, color, child));
      });
      dir.files.forEach(file => node.children.push(visit(file, file.split("/").pop(), branch, null)));
      node.children.forEach((child, index) => {
        child.parent = node; child.position = index + 1; node.count += child.count;
      });
    }
    return node;
  }
  return {root: visit("", DATA.repo, "#62768a", repoTree), byPath};
}

const symbolTitles = {
  class:["类 / 类型","Class / type"], function:["函数","Function"], method:["方法","Method"],
  entry:["执行入口","Entry point"], classvar:["类变量","Class variable"], attribute:["实例属性","Instance attribute"],
  field:["字段声明","Field declaration"], parameter:["初始化参数","Init parameter"], variable:["模块变量","Module variable"], key:["配置项","Key"], declaration:["声明","Declaration"],
  section:["章节","Section"], statement:["语句","Statement"], group:["分组","Group"], file:["文件","File"]
};

function fileBoardTree(path) {
  const file = DATA.files[fileIndexByPath[path]];
  const role = DATA.architecture.paths[path];
  const byPath = new Map();
  const groups = {field:["字段声明","Declared fields"], parameter:["初始化参数","Init parameters"], variable:["模块变量","Module variables"], classvar:["类变量","Class variables"], attribute:["实例属性","Instance attributes"]};
  function members(items) {
    const branches = items.filter(s => !Object.hasOwn(groups, s.kind));
    for (const [kind, label] of Object.entries(groups)) {
      const children = items.filter(s => s.kind === kind);
      if (children.length) branches.push({kind:"group", name:caption(...label), children, fieldGroup:true});
    }
    return branches;
  }
  function visit(data, key, parent, index) {
    const children = data.fieldGroup ? data.children : members(data.children || []);
    const title = typeof data.name === "string" ? data.name : data.name[state.lang];
    const suffix = ["function","method"].includes(data.kind) ? "()" : "";
    const name = data.kind === "class" ? caption("类 ", "class ") + title :
      data.kind === "entry" ? caption("入口 · ", "Entry · ") + title : title + suffix;
    const n = {path:key, name, type:data.kind, info:data, parent, children:[], position:index+1,
      branch:!parent ? "#62768a" : parent.parent ? parent.branch : branchColors[index % branchColors.length],
      kind:!parent ? "root" : children.length ? "dir" : "file"};
    byPath.set(key,n);
    n.children = children.map((child,i) => visit(child,key+"/"+i,n,i));
    n.count = n.children.reduce((sum,child) => sum + child.count, 0) || 1;
    return n;
  }
  const definitions = [...(file?.outline || file?.symbols || [])];
  if (!definitions.length) {
    const lang = file?.language || path.split("/").pop().split(".").slice(1).pop() || caption("资源", "Resource");
    definitions.push({kind:"declaration", name:lang, zh:role.zh, en:role.en});
    if (file) {
      const count = file.code ? file.code.replace(/\n$/, "").split("\n").length : 0;
      definitions.push({kind:"section",name:caption(count + " 行文本", count + " lines of text")});
    }
  }
  const data = {name:path.split("/").pop(), kind:"file", ...role, children:definitions};
  const root = visit(data,"",null,0);
  return {root, byPath};
}

function renderArchitecture(container, filePath = "") {
  const isFile = Boolean(filePath);
  const {root, byPath} = isFile ? fileBoardTree(filePath) : boardTree();
  const dirCount = [...byPath.values()].filter(n => n.kind === "dir").length;
  if (!boardViews.has(filePath)) boardViews.set(filePath, {folded:new Set(), camera:null, selected:null, fit:true, initialized:false});
  const boardView = boardViews.get(filePath);
  activeBoardSnapshot = () => ({key:filePath, camera:{...boardView.camera}, folded:[...boardView.folded], fit:boardView.fit, selected:boardView.selected});
  const stage = el("div", "tree-stage");
  stage.setAttribute("role", "tree");
  stage.setAttribute("aria-label", isFile ? caption("文件结构图", "File structure") : caption("仓库文件目录树", "Repository file tree"));
  const scene = el("div", "tree-scene");
  const ns = "http://www.w3.org/2000/svg";
  const edges = document.createElementNS(ns, "svg");
  edges.setAttribute("class", "tree-edges");
  edges.setAttribute("aria-hidden", "true");
  scene.append(edges);
  stage.append(scene);
  const tip = el("div", "tree-tip");
  tip.id = "path-description";
  tip.setAttribute("role", "tooltip");
  tip.hidden = true;
  const controls = el("div", "tree-controls");
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", caption("画布视图", "Canvas view"));
  container.append(stage, controls, tip);

  $("crumb").textContent = isFile ? filePath : caption("仓库目录树", "Repository tree") + "  /  " +
    caption(dirCount + " 个目录 · " + root.count + " 个文件", dirCount + " directories · " + root.count + " files");
  if (isFile) {
    const header = el("div","structure-heading");
    const back = link({node:filePath}, caption("← 返回仓库图", "← Repository map"), "structure-back");
    back.id = "structure-back";
    const desc = DATA.architecture.paths[filePath]?.[state.lang] || "";
    header.append(back, el("p","",desc));
    container.prepend(header);
    container.classList.add("file-board");
  }
  if (chapters.length) {
    const articles = link(firstEdition ? {book:1} : {chapter:chapters[0].id}, caption("专题文章", "Articles"), "board-articles");
    $("lang-toggle").before(articles);
  }

  function control(action, name, content, fn) {
    const b = el("button", "board-control");
    b.type = "button";
    b.dataset.action = action;
    b.setAttribute("aria-label", name);
    b.title = name;
    b.append(content);
    b.onclick = fn;
    controls.append(b);
    return b;
  }
  const zoomOut = control("out", caption("缩小", "Zoom out"), "−", () => zoomCenter(1 / 1.25));
  const scaleText = control("actual", caption("原始大小", "Actual size"), "100%", () => zoomCenter(1 / boardView.camera.k));
  const zoomIn = control("in", caption("放大", "Zoom in"), "+", () => zoomCenter(1.25));
  control("fit", caption("适应画布", "Fit tree"), boardIcon("fit"), () => fitTree());
  const foldControl = dirCount ? control("fold", "", "", () => {
    if (boardView.folded.size) boardView.folded.clear();
    else root.children.filter(n => n.kind === "dir").forEach(n => boardView.folded.add(n.path));
    boardView.selected = null;
    hideTip();
    layout(); fitTree();
  }) : null;

  const measure = document.createElement("canvas").getContext("2d");
  const font = getComputedStyle(container);
  const mono = font.getPropertyValue("--mono").trim();
  const ui = font.getPropertyValue("--ui").trim();
  for (const n of byPath.values()) {
    const isRoot = n.kind === "root";
    measure.font = isRoot ? "600 19px " + ui : (n.kind === "dir" ? "600 " : "400 ") + "15px " + mono;
    n.labelWidth = Math.ceil(measure.measureText(n.name).width);
  }
  const saved = history.state?.tree || history.state?.resume?.tree;
  const restore = saved && (saved.key || "") === filePath;
  const hadCamera = !!boardView.camera || restore;
  const leafBudget = Math.max(10, Math.min(40, Math.floor((stage.clientHeight - 64) / 34)));
  if (restore) {
    boardView.camera = {...saved.camera};
    boardView.selected = saved.selected ?? null;
    boardView.folded = new Set(saved.folded.filter(path => byPath.has(path)));
    boardView.fit = saved.fit;
  } else if (!boardView.initialized && isFile && root.count > 24) {
    for (const n of byPath.values()) if (n.info.fieldGroup && n.children.length > 4) boardView.folded.add(n.path);
  } else if (!boardView.initialized && !isFile && root.count > leafBudget) {
    const queue = root.children.filter(n => n.kind === "dir");
    for (const n of byPath.values()) if (n.kind === "dir") boardView.folded.add(n.path);
    let leaves = root.children.length;
    for (let i = 0; i < queue.length; i++) {
      const n = queue[i];
      if (leaves > 1 && leaves + n.children.length - 1 > leafBudget) continue;
      leaves += n.children.length - 1;
      boardView.folded.delete(n.path);
      queue.push(...n.children.filter(child => child.kind === "dir"));
    }
  }
  boardView.initialized = true;
  let target = !isFile ? (restore ? saved.selected : null) ?? params().get("node") : null;
  if (!isFile && target === null && params().has("module")) {
    const legacy = (DATA.architecture.modules || []).find(m => m.id === params().get("module"));
    target = legacy?.files[0];
  }
  if (byPath.has(target)) {
    boardView.selected = target;
    for (let n = byPath.get(target).parent; n; n = n.parent) boardView.folded.delete(n.path);
  }
  let visible = [], bounds = {}, tipNode = null, hideTimer;
  const buttons = new Map(), lines = new Map();
  let lastSize = [stage.clientWidth, stage.clientHeight];
  let touched = false, moved = false;
  const pointers = new Map();

  function hideTip() {
    clearTimeout(hideTimer);
    if (tipNode) {
      buttons.get(tipNode.path)?.removeAttribute("aria-describedby");
      for (let n = tipNode; n; n = n.parent) {
        buttons.get(n.path)?.classList.remove("on-route");
        lines.get(n.path)?.classList.remove("on-route");
      }
    }
    tipNode = null;
    tip.hidden = true;
  }
  function delayedHide() { clearTimeout(hideTimer); hideTimer = setTimeout(() => { if (!tip.contains(document.activeElement)) hideTip(); }, 320); }
  tip.onpointerenter = () => clearTimeout(hideTimer);
  tip.onpointerleave = delayedHide;
  tip.onfocusin = () => clearTimeout(hideTimer);
  tip.onfocusout = delayedHide;
  function appendDefinitions(file) {
    if (!file) return;
    const symbols = file.symbols || [];
    if (!symbols.length) return;
    const groups = new Map();
    const names = {
      class:caption("类与类型", "Classes and types"),
      function:caption("函数", "Functions"),
      method:caption("方法", "Methods"),
      declaration:caption("声明", "Declarations")
    };
    for (const sym of symbols) {
      const kind = Object.hasOwn(names, sym.kind) ? sym.kind : "declaration";
      if (!groups.has(kind)) groups.set(kind, []);
      groups.get(kind).push(sym);
    }
    for (const kind of Object.keys(names)) {
      const items = groups.get(kind);
      if (!items) continue;
      const section = el("section", "tip-definitions");
      section.append(el("h3", "", names[kind] + " · " + items.length));
      const list = el("dl");
      for (const sym of items) {
        const term = el("dt");
        term.append(el("code", "", sym.name), el("small", "tip-line", "L" + sym.start));
        list.append(term);
        if (sym[state.lang]) list.append(el("dd", "", sym[state.lang]));
      }
      section.append(list);
      tip.append(section);
    }
  }
  function showTip(n, touch = false) {
    hideTip();
    const b = buttons.get(n.path);
    if (!b) return;
    tipNode = n;
    for (let p = n; p; p = p.parent) {
      buttons.get(p.path)?.classList.add("on-route");
      lines.get(p.path)?.classList.add("on-route");
    }
    b.setAttribute("aria-describedby", tip.id);
    const info = isFile ? n.info : n.path ? DATA.architecture.paths[n.path] : DATA.architecture.summary;
    const category = isFile ? caption(...(symbolTitles[n.type] || symbolTitles.declaration)) + (info.start ? " · L" + info.start + (info.end > info.start ? "–" + info.end : "") : "") : n.kind === "file" ? caption("文件", "File") :
      (n.kind === "dir" ? caption("目录", "Directory") : caption("仓库", "Repository")) +
      caption(" · " + n.count + " 个文件", " · " + n.count + " files");
    tip.style.setProperty("--branch", n.branch);
    tip.replaceChildren(el("small", "tip-kind", category), el("strong", "tip-path", isFile ? n.name : n.path || DATA.repo),
      el("p", "tip-purpose", info[state.lang] || (isFile ? n.children.map(child => child.name).join(", ") : "")));
    if (touch && n.kind === "dir") {
      const label = foldLabel(n);
      const action = el("button", "tip-action", label);
      action.onclick = () => activate(n);
      tip.append(action);
    }
    if (!isFile) appendDefinitions(DATA.files[fileIndexByPath[n.path]]);
    tip.style.maxHeight = "";
    tip.hidden = false;
    tip.scrollTop = 0;
    const a = b.getBoundingClientRect(), box = stage.getBoundingClientRect();
    const left = a.left - box.left, right = a.right - box.left;
    const top = a.top - box.top, bottom = a.bottom - box.top;
    const w = tip.offsetWidth, margin = 7;
    if (left < w + 2*margin && box.width - right < w + 2*margin) {
      const space = Math.max(top, box.height - bottom) - 2*margin;
      if (space > 0 && space < tip.offsetHeight) tip.style.maxHeight = space + "px";
    }
    const h = tip.offsetHeight;
    tip.tabIndex = tip.scrollHeight > tip.clientHeight ? 0 : -1;
    const clamp = (v, max) => Math.max(margin, Math.min(v, max - margin));
    const candidates = [
      [right + margin, top], [right + margin, bottom - h],
      [left, bottom + margin], [left, top - h - margin],
      [left - w - margin, top], [right - w, bottom + margin], [right - w, top - h - margin],
      [right + 52, top], [right + 105, top], [right + 52, bottom - h]
    ];
    const c = boardView.camera;
    let chosen, least = Infinity;
    for (const [px, py] of candidates) {
      const x = clamp(px, box.width - w), y = clamp(py, box.height - h);
      let overlap = 0;
      for (const node of visible) {
        const l = c.x + node.x*c.k, mid = c.y + node.y*c.k;
        const ix = Math.min(x+w,l+node.width*c.k) - Math.max(x,l);
        const iy = Math.min(y+h,mid+15*c.k) - Math.max(y,mid-15*c.k);
        if (ix > 0 && iy > 0) overlap += ix*iy*(node === n ? 100 : 1);
      }
      if (overlap < least) { chosen = [x,y]; least = overlap; }
      if (!overlap) break;
    }
    tip.style.left = chosen[0] + "px";
    tip.style.top = chosen[1] + stage.offsetTop + "px";
  }
  function foldLabel(n) {
    return boardView.folded.has(n.path) ? caption("展开分支", "Expand branch") : caption("收起分支", "Fold branch");
  }
  function focusNode(n) {
    const c = boardView.camera;
    const x = c.x + (n.x + n.width / 2) * c.k, y = c.y + n.y * c.k;
    if (x < 30 || x > stage.clientWidth - 30 || y < 25 || y > stage.clientHeight - 55) {
      c.x += stage.clientWidth / 2 - x; c.y += stage.clientHeight / 2 - y;
      boardView.fit = false;
      paintCamera();
    }
    buttons.get(n.path)?.focus({preventScroll:true});
  }
  function activate(n) {
    boardView.selected = n.path;
    if (n.kind === "dir") {
      const before = {x:n.x, y:n.y};
      if (boardView.folded.has(n.path)) boardView.folded.delete(n.path);
      else boardView.folded.add(n.path);
      hideTip(); layout();
      const c = boardView.camera;
      c.x += (before.x - n.x) * c.k; c.y += (before.y - n.y) * c.k;
      boardView.fit = false; paintCamera();
      if (!touched) focusNode(n);
    } else if (!isFile && n.kind === "file") {
      navigate("#" + new URLSearchParams({outline:n.path}));
    } else showTip(n);
  }
  function createNode(n) {
    const b = el("button", "map-node node-" + n.kind);
    b.type = "button";
    b.dataset.path = n.path;
    b.dataset.kind = n.kind;
    if (isFile) { b.dataset.symbolKind = n.type; b.dataset.name = n.name; }
    b.setAttribute("role", "treeitem");
    b.setAttribute("aria-level", n.depth + 1);
    b.setAttribute("aria-setsize", n.parent ? n.parent.children.length : 1);
    b.setAttribute("aria-posinset", n.position || 1);
    b.style.setProperty("--branch", n.branch);
    const glyph = isFile ? ({class:"type", function:"routine", method:"routine", attribute:"field", classvar:"field",
      variable:"field", key:"field", entry:"entry", group:"dir"}[n.type] || "file") : n.kind;
    b.append(boardIcon(glyph), el("span", "node-name", n.name));
    if (n.kind === "dir") b.append(el("span", "node-fold"));
    b.onpointerenter = e => { if (e.pointerType !== "touch" && !pointers.size) showTip(n); };
    b.onpointerleave = delayedHide;
    b.onfocus = () => {
      boardView.selected = n.path;
      for (const btn of buttons.values()) if (btn.tabIndex === 0) btn.tabIndex = -1;
      b.tabIndex = 0;
      if (!touched && !pointers.size) showTip(n);
    };
    b.onblur = delayedHide;
    b.onclick = e => {
      if (moved && e.detail !== 0) return;
      if (touched && e.detail !== 0 && (isFile || n.kind !== "file")) showTip(n, true);
      else activate(n);
    };
    b.onkeydown = e => {
      touched = false;
      if (tipNode === n && ["PageDown", "PageUp"].includes(e.key) && tip.scrollHeight > tip.clientHeight) {
        e.preventDefault();
        tip.scrollBy(0, (e.key === "PageDown" ? 1 : -1) * tip.clientHeight * .8);
        return;
      }
      if (e.key === "Escape" && tipNode) { e.stopPropagation(); hideTip(); return; }
      if (e.key === "ArrowLeft" && n.kind === "dir" && !boardView.folded.has(n.path)) {
        e.preventDefault(); activate(n); return;
      }
      const i = visible.indexOf(n);
      const dest = {ArrowLeft:n.parent, ArrowRight:boardView.folded.has(n.path) ? null : n.children[0],
        ArrowUp:visible[i-1], ArrowDown:visible[i+1], Home:root, End:visible[visible.length-1]}[e.key];
      if (dest) { e.preventDefault(); focusNode(dest); }
      else if (e.key === "ArrowRight" && boardView.folded.has(n.path)) { e.preventDefault(); activate(n); }
    };
    return b;
  }
  function layout() {
    const widths = [], columns = [0];
    let y = 0, lastParent = null;
    visible = [];
    function place(n, depth) {
      visible.push(n);
      n.depth = depth;
      const folded = boardView.folded.has(n.path);
      const suffix = folded ? String(n.count).length * 8 : 0;
      n.width = n.labelWidth + ({root:55, dir:59, file:32}[n.kind]) + suffix;
      if (n.children.length && !folded) {
        widths[depth] = Math.max(widths[depth] || 0, n.width);
        for (const child of n.children) place(child, depth + 1);
        n.y = (n.children[0].y + n.children[n.children.length-1].y) / 2;
      } else {
        if (lastParent && n.parent !== lastParent) y += 10;
        n.y = y; y += 34; lastParent = n.parent;
      }
    }
    place(root, 0);
    const gap = stage.clientWidth < 680 ? 49 : 98;
    widths.forEach((w, i) => {columns[i+1] = columns[i] + w + gap;});
    bounds = {width:root.width, height:Math.max(38, y - 34 + 38)};
    for (const n of visible) {
      n.x = columns[n.depth]; n.y += 19;
      bounds.width = Math.max(bounds.width, n.x + n.width);
    }
    if (!visible.some(n => n.path === boardView.selected)) boardView.selected = "";
    if (foldControl) {
      const name = boardView.folded.size ? caption("展开全树", "Expand all") : (isFile ? caption("收起分支", "Fold branches") : caption("折叠目录", "Fold folders"));
      foldControl.textContent = name; foldControl.title = name; foldControl.setAttribute("aria-label",name);
    }
    if (boardView.camera || visible.length <= 500) draw();
  }
  function draw() {
    const c = boardView.camera;
    const clip = c && visible.length > 500 ? {l:(-c.x-80)/c.k, r:(stage.clientWidth-c.x+80)/c.k,
      t:(-c.y-60)/c.k, b:(stage.clientHeight-c.y+60)/c.k} : null;
    const seen = new Set(), seenLines = new Set();
    for (const n of visible) {
      if (!clip || (n.x+n.width >= clip.l && n.x <= clip.r && n.y+20 >= clip.t && n.y-20 <= clip.b)) {
        seen.add(n.path);
        let b = buttons.get(n.path);
        if (!b) { b = createNode(n); buttons.set(n.path,b); scene.append(b); }
        b.tabIndex = boardView.selected === n.path ? 0 : -1;
        b.style.left = n.x + "px"; b.style.top = n.y + "px"; b.style.width = n.width + "px";
        if (n.kind === "dir") {
          const folded = boardView.folded.has(n.path);
          b.setAttribute("aria-expanded", String(!folded));
          b.lastChild.textContent = folded ? "+" + n.count : "−";
          b.lastChild.setAttribute("aria-hidden","true");
        }
      }
      const p = n.parent;
      if (!p) continue;
      const x = p.x+p.width, dx = (n.x-x) * .5;
      if (clip && (x > clip.r || n.x < clip.l || Math.max(p.y,n.y) < clip.t || Math.min(p.y,n.y) > clip.b)) continue;
      seenLines.add(n.path);
      let line = lines.get(n.path);
      if (!line) {
        line = document.createElementNS(ns, "path");
        line.dataset.child = n.path; line.dataset.parent = p.path;
        line.style.setProperty("--branch", n.branch);
        edges.append(line); lines.set(n.path,line);
      }
      line.setAttribute("d", "M "+x+" "+p.y+" C "+(x+dx)+" "+p.y+" "+(n.x-dx)+" "+n.y+" "+n.x+" "+n.y);
    }
    for (const [key,b] of buttons) if (!seen.has(key)) { b.remove(); buttons.delete(key); }
    for (const [key,line] of lines) if (!seenLines.has(key)) { line.remove(); lines.delete(key); }
  }
  function paintCamera() {
    const c = boardView.camera;
    scene.style.transform = "translate("+c.x+"px,"+c.y+"px) scale("+c.k+")";
    stage.style.backgroundPosition = c.x + "px " + c.y + "px";
    scaleText.textContent = Math.round(c.k*100) + "%";
    zoomIn.disabled = c.k >= 4; zoomOut.disabled = c.k <= minZoom();
    if (visible.length > 500) draw();
  }
  function minZoom() {
    return Math.min(.15, Math.max(1, stage.clientWidth-20)/bounds.width, Math.max(1,stage.clientHeight-70)/bounds.height);
  }
  function fitTree() {
    hideTip();
    const w = stage.clientWidth, h = stage.clientHeight;
    if (w < 1 || h < 1) return;
    const pad = w < 680 ? 14 : 38;
    const k = Math.min(1.17, Math.max(1,w-2*pad)/bounds.width, Math.max(1,h-82)/bounds.height);
    const x = Math.max(pad, (w-bounds.width*k)/2);
    const y = bounds.height*k < h-70 ? (h-46-bounds.height*k)/2 : (h-46)/2-root.y*k;
    boardView.camera = {x, y, k};
    boardView.fit = true;
    paintCamera();
  }
  function zoomAt(next, x, y) {
    const c = boardView.camera;
    const k = Math.max(minZoom(), Math.min(4, next));
    c.x = x-(x-c.x)*k/c.k; c.y = y-(y-c.y)*k/c.k; c.k = k;
    boardView.fit = false; hideTip(); paintCamera();
  }
  function zoomCenter(factor) {zoomAt(boardView.camera.k * factor, stage.clientWidth/2, stage.clientHeight/2);}
  stage.addEventListener("wheel", e => {
    e.preventDefault();
    const rect = stage.getBoundingClientRect();
    const delta = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? stage.clientHeight : 1);
    zoomAt(boardView.camera.k * Math.exp(-Math.max(-300, Math.min(300,delta))*.002), e.clientX-rect.left, e.clientY-rect.top);
  }, {passive:false});
  stage.onpointerdown = e => {
    if (e.button !== 0) return;
    touched = e.pointerType === "touch";
    if (!pointers.size) moved = false;
    pointers.set(e.pointerId, {x:e.clientX,y:e.clientY,ox:e.clientX,oy:e.clientY});
    if (!e.target.closest(".map-node") || pointers.size > 1) stage.setPointerCapture(e.pointerId);
    if (!e.target.closest(".map-node")) hideTip();
  };
  stage.onpointermove = e => {
    const last = pointers.get(e.pointerId);
    if (!last) return;
    const other = [...pointers.entries()].find(([id]) => id !== e.pointerId)?.[1];
    if (!moved && !other && Math.hypot(e.clientX-last.ox,e.clientY-last.oy) < 4) return;
    moved = true;
    stage.setPointerCapture(e.pointerId); stage.classList.add("panning");
    const c = boardView.camera, dx = e.clientX-last.x, dy = e.clientY-last.y;
    if (other) {
      const a = Math.hypot(last.x-other.x, last.y-other.y), b = Math.hypot(e.clientX-other.x,e.clientY-other.y);
      const rect = stage.getBoundingClientRect();
      if (a && b) zoomAt(c.k*b/a, (last.x+other.x)/2-rect.left,(last.y+other.y)/2-rect.top);
      c.x += dx/2; c.y += dy/2;
    } else { c.x += dx; c.y += dy; }
    last.x = e.clientX; last.y = e.clientY;
    boardView.fit = false; hideTip(); paintCamera();
  };
  function endPointer(e) {
    pointers.delete(e.pointerId);
    if (!pointers.size) stage.classList.remove("panning");
  }
  stage.onpointerup = stage.onpointercancel = endPointer;
  stage.onlostpointercapture = e => { if (e.target === stage && !stage.hasPointerCapture(e.pointerId)) endPointer(e); };
  stage.onpointerleave = e => { if (!stage.hasPointerCapture(e.pointerId)) endPointer(e); };
  const escape = e => {
    if (e.key !== "Escape" || !$("ask-panel").classList.contains("hidden")) return;
    if (tipNode) hideTip();

  };
  document.addEventListener("keydown", escape);
  layout();
  if (!boardView.camera || boardView.fit) fitTree();
  else paintCamera();
  if (byPath.has(target) && target) {
    const n = byPath.get(target);
    if (hadCamera && buttons.has(n.path)) buttons.get(n.path).focus({preventScroll:true});
    else focusNode(n);
    hideTip();
  }
  const sizeObserver = new ResizeObserver(() => {
    const pair = [stage.clientWidth, stage.clientHeight];
    if (!pair[0] || !pair[1] || (pair[0] === lastSize[0] && pair[1] === lastSize[1])) return;
    lastSize = pair; hideTip(); layout();
    if (boardView.fit) fitTree(); else paintCamera();
  });
  sizeObserver.observe(stage);
  leaveBoard = () => {
    sizeObserver.disconnect(); clearTimeout(hideTimer);
    document.removeEventListener("keydown", escape);
    document.querySelector(".board-articles")?.remove();
    activeBoardSnapshot = () => null;
    leaveBoard = () => {};
  };
}
