"use strict";
/* Studiolo dentro VS Code, come Claude Code: una scheda dell'editor (si trascina a destra, a sinistra, in un'altra
   finestra), con le chat della cartella aperta sotto 🕘. Ogni scheda avvia il suo processo Python (shell_vscode.py), che è
   il programma di Studiolo senza finestra; la pagina è la stessa di web/index.html. Il ponte:
   pagina → postMessage → qui → stdin del processo;  processo → stdout (righe JSON) → qui → pagina.
   Con VS Code in Flatpak il processo parte sul sistema vero (flatpak-spawn --host), dove ci sono Ollama, Python e
   le librerie di Studiolo. */
const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const readline = require("readline");

const IN_FLATPAK = fs.existsSync("/.flatpak-info");
let output;
let dataDir = "";     // cartella dei dati dell'app impacchettata (da build.json)
let lastEditor;      // l'ultimo editor di testo usato: i pannelli prendono il fuoco, la selezione resta lì
const sessions = new Set();

/* build.json, scritto da chi ha installato l'estensione (il pulsante dell'app o build_vsix.py):
   folder = dove sono web/ e (da sorgente) shell_vscode.py; cmd = come avviare il programma se è l'app impacchettata
   (["…/Studiolo.exe", "--vscode"]); data = la cartella dei dati, se non è folder/data */
function buildInfo(ctx) {
  try { return JSON.parse(fs.readFileSync(path.join(ctx.extensionPath, "build.json"), "utf8")); } catch { return {}; }
}
function studioloFolder(ctx) {
  const set = vscode.workspace.getConfiguration("studiolo").get("folder");
  if (set) return set.replace(/^~(?=\/|$)/, os.homedir());
  return buildInfo(ctx).folder || path.join(os.homedir(), "Progetti", "ChatLocale");
}

function workspaceFolder() {
  const ed = vscode.window.activeTextEditor || lastEditor;
  const f = (ed && vscode.workspace.getWorkspaceFolder(ed.document.uri)) || (vscode.workspace.workspaceFolders || [])[0];
  return f && f.uri.scheme === "file" ? f.uri.fsPath : "";
}

function uiLang(folder) {
  try {
    return JSON.parse(fs.readFileSync(path.join(dataDir || path.join(folder, "data"), "settings.json"), "utf8")).ui_lang || "it";
  } catch {
    return "it";
  }
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class Session {
  constructor(ctx, webview, opts = {}) {
    this.ctx = ctx;
    this.webview = webview;
    this.onChat = opts.onChat || (() => {});
    this.resume = opts.chatId || "";    // chat da riaprire (scheda ripristinata dopo un riavvio di VS Code)
    this.folder = studioloFolder(ctx);
    const info = buildInfo(ctx);
    const custom = vscode.workspace.getConfiguration("studiolo").get("folder");
    this.cmd = !custom && Array.isArray(info.cmd) && info.cmd.length ? info.cmd : null;
    dataDir = custom ? "" : info.data || "";
    this.proc = null;
    this.pending = [];   // messaggi della pagina arrivati prima che il processo fosse pronto
    this.ready = false;
    this.pageReady = false;
    this.pageQueue = [];  // testo da inserire prima che la pagina abbia finito di caricarsi
    this.disposables = [];
    webview.options = {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.file("/")],   // immagini generate, file degli appunti, pagina di Studiolo
    };
    this.disposables.push(webview.onDidReceiveMessage((m) => this.fromPage(m)));
    sessions.add(this);
    this.start();
    this.render(uiLang(this.folder));
  }

  render(lang) {
    this.pageReady = false;
    const web = path.join(this.folder, "web");
    const index = path.join(web, "index.html");
    if (!fs.existsSync(index)) {
      this.webview.html = `<!DOCTYPE html><meta charset="utf-8"><body style="font-family:sans-serif;padding:1em">
        <p>Non trovo Studiolo in <code>${esc(this.folder)}</code>.</p>
        <p>Indica la cartella giusta nell'impostazione <b>studiolo.folder</b>.</p></body>`;
      return;
    }
    const base = this.webview.asWebviewUri(vscode.Uri.file(web + "/")).toString();
    const root = this.webview.asWebviewUri(vscode.Uri.file("/")).toString().replace(/\/$/, "");
    // prima di tutto il resto: il ponte, la lingua e come mostrare i file del disco
    const boot = `<base href="${esc(base)}">
<script>
(function () {
  const vsc = acquireVsCodeApi();
  window.studioloBridge = (s) => vsc.postMessage({ t: "msg", s });
  window.studioloSetLang = (lang) => vsc.postMessage({ t: "lang", lang });
  window.studioloChatChanged = (id, title) => { vsc.setState({ chatId: id }); vsc.postMessage({ t: "chat", id, title }); };
  window.STUDIOLO_VSCODE = true;
  window.studioloFileSrc = (p) => ${JSON.stringify(root)} + encodeURI(p);
  try { localStorage.setItem("lang", ${JSON.stringify(lang)}); } catch (e) {}
  window.STUDIOLO_WORKSPACE = ${JSON.stringify(workspaceFolder())};
  window.addEventListener("message", (e) => {
    const m = e.data || {};
    if (m.t === "js") { try { (0, eval)(m.js); } catch (err) { console.error(err); } }
    else if (m.t === "insert" && window.studioloInsert) window.studioloInsert(m.text);
    else if (m.t === "workspace" && window.studioloWorkspace) window.studioloWorkspace(m.path);
    else if (m.t === "editor" && window.studioloEditor) window.studioloEditor(m.info);
  });
})();
</script>`;
    let html = fs.readFileSync(index, "utf8").replace(/<head>/i, "<head>\n" + boot);
    html = html.replace(/<html([^>]*)>/i, (all, attrs) => /lang=/.test(attrs) ? all.replace(/lang="[^"]*"/, `lang="${lang}"`) : all);
    this.webview.html = html;
  }

  start() {
    const conf = vscode.workspace.getConfiguration("studiolo");
    const py = conf.get("python") || (process.platform === "linux" ? "/usr/bin/python3" : "python3");
    const script = path.join(this.folder, "shell_vscode.py");
    let cmd = py, args = ["-u", script];
    if (this.cmd) [cmd, ...args] = this.cmd;          // l'app impacchettata: Studiolo --vscode
    if (IN_FLATPAK) {
      args = ["--host", "--watch-bus", `--directory=${this.folder}`, cmd, ...args];
      cmd = "flatpak-spawn";
    }
    output.appendLine(`avvio: ${cmd} ${args.join(" ")}`);
    this.ready = false;
    const proc = cp.spawn(cmd, args, { cwd: this.folder, stdio: ["pipe", "pipe", "pipe"] });
    this.proc = proc;
    readline.createInterface({ input: proc.stdout }).on("line", (line) => this.fromProcess(line));
    readline.createInterface({ input: proc.stderr }).on("line", (line) => output.appendLine(line));
    proc.on("error", (e) => {
      output.appendLine(`errore: ${e.message}`);
      vscode.window.showErrorMessage(`Studiolo non parte: ${e.message}`);
    });
    proc.on("exit", (code, sig) => {
      output.appendLine(`Studiolo terminato (codice ${code}${sig ? ", " + sig : ""})`);
      if (this.proc === proc) {
        this.proc = null;
        if (!this.closed) this.toPage({ t: "js", js: `window.fromBackend && fromBackend({kind: "error", text: "Studiolo si è fermato: usa Studiolo › Riavvia"})` });
      }
    });
  }

  restart() {
    if (this.proc) {
      const old = this.proc;
      this.proc = null;
      old.stdin.end();
      setTimeout(() => { try { old.kill(); } catch {} }, 3000);
    }
    this.pending = [];
    this.start();
    this.render(uiLang(this.folder));
  }

  queueOrWrite(m) {
    if (this.ready) this.write(m);
    else this.pending.push(m);
  }

  write(obj) {
    if (this.proc && this.proc.stdin.writable) this.proc.stdin.write(JSON.stringify(obj) + "\n");
  }

  toPage(m) {
    if (!this.pageReady && m.t !== "js") this.pageQueue.push(m);
    else this.webview.postMessage(m);
  }

  fromPage(m) {
    if (m.t === "msg") {
      const first = !this.pageReady;
      if (!this.pageReady && /"op":\s*"init"/.test(m.s)) {
        this.pageReady = true;
        for (const q of this.pageQueue.splice(0)) this.webview.postMessage(q);
        editorInfo().then((info) => this.webview.postMessage({ t: "editor", info }));
      }
      this.queueOrWrite(m);
      if (first && this.pageReady && this.resume) {
        this.queueOrWrite({ t: "msg", s: JSON.stringify({ op: "load_chat", id: this.resume }) });
      }
    } else if (m.t === "chat") {
      this.resume = m.id || "";
      this.onChat(m.id || "", m.title || "");
    } else if (m.t === "lang") {
      this.render(m.lang);
    }
  }

  fromProcess(line) {
    let m;
    try { m = JSON.parse(line); } catch { output.appendLine(line); return; }
    if (m.t === "ready") {
      this.ready = true;
      for (const p of this.pending.splice(0)) this.write(p);
    } else if (m.t === "js") {
      this.toPage(m);
    } else if (m.t === "dialog") {
      this.dialog(m).then((p) => this.write({ t: "reply", id: m.id, path: p || null }),
        (e) => { output.appendLine(`dialogo: ${e}`); this.write({ t: "reply", id: m.id, path: null }); });
    } else if (m.t === "open_editor") {
      vscode.window.showTextDocument(vscode.Uri.file(m.path), { preview: false, viewColumn: (lastEditor && lastEditor.viewColumn) || vscode.ViewColumn.One })
        .then(undefined, () => vscode.env.openExternal(vscode.Uri.file(m.path)));
    }
  }

  async dialog(m) {
    const start = m.start ? vscode.Uri.file(m.start) : undefined;
    if (m.kind === "save") {
      const u = await vscode.window.showSaveDialog({ defaultUri: start });
      return u && u.fsPath;
    }
    const opts = { defaultUri: start, canSelectMany: false, title: m.title || undefined };
    if (m.kind === "folder") Object.assign(opts, { canSelectFolders: true, canSelectFiles: false });
    else if (m.filters) opts.filters = m.filters;
    const r = await vscode.window.showOpenDialog(opts);
    return r && r[0] && r[0].fsPath;
  }

  dispose() {
    this.closed = true;
    sessions.delete(this);
    for (const d of this.disposables) d.dispose();
    if (this.proc) {
      const p = this.proc;
      this.proc = null;
      p.stdin.end();     // il processo si chiude da solo (fermando motore e lavori), poi lo forziamo
      setTimeout(() => { try { p.kill(); } catch {} }, 5000);
    }
  }
}

/* ---------- schede ---------- */
const tabs = new Set();   // { panel, session }
let lastTab = null;       // l'ultima scheda attiva: lì finisce la selezione

function setupTab(ctx, p, chatId) {
  p.iconPath = vscode.Uri.file(path.join(ctx.extensionPath, "media", "logo.svg"));   // il logo a colori
  const tab = { panel: p, session: null };
  tab.session = new Session(ctx, p.webview, {
    chatId,
    onChat: (id, title) => { p.title = title ? (title.length > 28 ? title.slice(0, 27) + "…" : title) : "Studiolo"; },
  });
  tabs.add(tab);
  lastTab = tab;
  p.onDidChangeViewState(() => { if (p.active) lastTab = tab; });
  p.onDidDispose(() => {
    tab.session.dispose();
    tabs.delete(tab);
    if (lastTab === tab) lastTab = [...tabs].at(-1) || null;
  });
  return tab;
}

function newTab(ctx) {
  // come Claude Code: accanto al file aperto; poi la scheda si trascina dove si vuole
  const column = vscode.window.activeTextEditor ? vscode.ViewColumn.Beside : vscode.ViewColumn.Active;
  const p = vscode.window.createWebviewPanel("studiolo.tab", "Studiolo", { viewColumn: column, preserveFocus: false },
    { enableScripts: true, retainContextWhenHidden: true, localResourceRoots: [vscode.Uri.file("/")] });
  return setupTab(ctx, p, "");
}

function openTab(ctx) {
  if (lastTab) { lastTab.panel.reveal(lastTab.panel.viewColumn, false); return lastTab; }
  return newTab(ctx);
}

function selectionText() {
  const ed = vscode.window.activeTextEditor || lastEditor;
  if (!ed) return null;
  const doc = ed.document;
  const sel = ed.selection;
  const rel = vscode.workspace.asRelativePath(doc.uri, false);
  const lang = doc.languageId === "plaintext" ? "" : doc.languageId;
  if (sel.isEmpty) return `Nel file \`${doc.uri.fsPath}\` (aperto nell'editor, ${rel}): `;
  const a = sel.start.line + 1, b = sel.end.character === 0 && sel.end.line > sel.start.line ? sel.end.line : sel.end.line + 1;
  const where = a === b ? `riga ${a}` : `righe ${a}-${b}`;
  return `In \`${doc.uri.fsPath}\` (${where}):\n\n\`\`\`${lang}\n${doc.getText(sel).replace(/\s+$/, "")}\n\`\`\`\n\n`;
}

/* cosa c'è nell'editor (come Claude Code): file, righe selezionate o visibili, e il loro testo (con un limite) */
const MAX_LINES = 300, MAX_CHARS = 12000;
function rangeInfo(doc, start, end) {
  let a = start.line, b = end.line;
  if (end.character === 0 && b > a) b--;
  b = Math.min(b, a + MAX_LINES - 1);
  let text = doc.getText(new vscode.Range(a, 0, b, doc.lineAt(b).text.length));
  if (text.length > MAX_CHARS) text = text.slice(0, MAX_CHARS) + "\n…";
  return { a: a + 1, b: b + 1, text };
}
/* l'ultima cosa guardata: un editor di testo, oppure una scheda che non è un editor di testo ma mostra un file
   (anteprima Markdown, editor personalizzati, notebook): allora si legge il file intero, fino al limite */
let lastShown = null;    // vscode.Uri della scheda non di testo, se è stata l'ultima attiva
async function tabUri(tab) {
  const inp = tab && tab.input;
  if (!inp) return null;
  if (inp.uri) return inp.uri;                       // testo, editor personalizzato, notebook
  if (inp.modified) return inp.modified;             // confronto
  // anteprima Markdown integrata ("Preview x.md" / "Anteprima x.md"): il file con quel nome tra quelli aperti
  if (inp.viewType && !/studiolo/i.test(inp.viewType)) {
    // anteprime e altre viste: l'etichetta è "x.md" o "Preview x.md" / "Anteprima x.md" / "[Preview] x.md"
    const name = String(tab.label || "").split(/\s+/).filter((w) => /\.\w+$/.test(w)).pop() || "";
    const doc = vscode.workspace.textDocuments.find((d) => d.uri.scheme === "file" && path.basename(d.uri.fsPath) === name);
    if (doc) return doc.uri;
    if (name && !/[*?{}[\]]/.test(name)) {                    // non è tra quelli aperti: lo si cerca nel progetto
      const found = await vscode.workspace.findFiles("**/" + name, "**/node_modules/**", 2);
      if (found.length === 1) return found[0];
    }
  }
  return null;
}
async function onTabs() {
  const tab = vscode.window.tabGroups.activeTabGroup && vscode.window.tabGroups.activeTabGroup.activeTab;
  if (!tab || (tab.input && tab.input.viewType && /studiolo\.tab/.test(tab.input.viewType))) return;  // la scheda di Studiolo
  const inp = tab.input;
  if (inp instanceof vscode.TabInputText) { lastShown = null; return; }  // ci pensa l'editor
  const uri = await tabUri(tab);
  output.appendLine(`scheda attiva: «${tab.label}» ${tab.input ? (tab.input.viewType || tab.input.constructor.name) : "?"} → ${uri ? uri.fsPath : "nessun file"}`);
  if (uri && uri.scheme === "file") { lastShown = uri; pushEditor(); }
}
function windowInfo(doc, center) {
  // MAX_LINES righe centrate su center (riga da 0), dentro il file
  const n = doc.lineCount;
  let a = Math.max(0, center - MAX_LINES / 2);
  const b = Math.min(n - 1, a + MAX_LINES - 1);
  a = Math.max(0, b - MAX_LINES + 1);
  return rangeInfo(doc, new vscode.Position(a, 0), new vscode.Position(b, doc.lineAt(b).text.length));
}
async function fileInfo(uri) {
  try {
    const doc = await vscode.workspace.openTextDocument(uri);
    // un'anteprima non dice dove sei: se il sorgente è aperto in un editor visibile (scorrono insieme) si usa quello
    const src = vscode.window.visibleTextEditors.find((e) => e.document.uri.toString() === uri.toString());
    const v = src && src.visibleRanges && src.visibleRanges[0];
    const center = v ? Math.floor((v.start.line + src.visibleRanges[src.visibleRanges.length - 1].end.line) / 2) : MAX_LINES / 2;
    return { path: uri.fsPath, rel: vscode.workspace.asRelativePath(uri, false), lang: doc.languageId === "plaintext" ? "" : doc.languageId,
             preview: true, total: doc.lineCount, whole: doc.lineCount <= MAX_LINES, vis: windowInfo(doc, center) };
  } catch {
    return { path: uri.fsPath, rel: vscode.workspace.asRelativePath(uri, false), lang: "" };   // non è testo: solo il nome
  }
}
async function visibleTabUri() {
  // dopo un riavvio il fuoco può essere su Studiolo: si guarda cosa c'è nelle altre colonne
  for (const g of vscode.window.tabGroups.all) {
    const t = g.activeTab;
    if (!t || (t.input && t.input.viewType && /studiolo/i.test(t.input.viewType))) continue;
    const u = await tabUri(t);
    if (u && u.scheme === "file") return u;
  }
  return null;
}
async function editorInfo() {
  if (lastShown) return fileInfo(lastShown);
  if (!vscode.window.activeTextEditor && !lastEditor) {
    lastEditor = vscode.window.visibleTextEditors.find((e) => e.document.uri.scheme === "file");
    if (!lastEditor) {
      const u = await visibleTabUri();
      if (u) { lastShown = u; return fileInfo(u); }
    }
  }
  const ed = vscode.window.activeTextEditor || lastEditor;
  if (!ed || ed.document.isClosed || !["file", "untitled"].includes(ed.document.uri.scheme)) return null;
  const doc = ed.document;
  const info = { path: doc.uri.scheme === "file" ? doc.uri.fsPath : doc.uri.path,
                 rel: vscode.workspace.asRelativePath(doc.uri, false), lang: doc.languageId === "plaintext" ? "" : doc.languageId };
  info.total = doc.lineCount;
  const sel = ed.selection;
  if (sel && !sel.isEmpty) info.sel = rangeInfo(doc, sel.start, sel.end);
  else if (ed.visibleRanges && ed.visibleRanges.length) {
    // le righe sullo schermo e, attorno, ±150 righe (gemma legge il resto con read_open_file se serve)
    const v = ed.visibleRanges;
    const a = v[0].start.line, b = v[v.length - 1].end.line;
    info.view = { a: a + 1, b: b + 1 };
    info.vis = windowInfo(doc, Math.floor((a + b) / 2));
  }
  return info;
}
let editorTimer = null;
function pushEditor() {
  clearTimeout(editorTimer);
  editorTimer = setTimeout(async () => {
    const info = await editorInfo();
    output.appendLine("file visto da gemma: " + (info ? info.path + (info.sel ? " (selezione)" : info.preview ? " (anteprima)" : "") : "nessuno"));
    for (const s of sessions) s.toPage({ t: "editor", info });
  }, 250);
}

function activate(ctx) {
  output = vscode.window.createOutputChannel("Studiolo");
  ctx.subscriptions.push(output);
  lastEditor = vscode.window.activeTextEditor;
  ctx.subscriptions.push(vscode.window.onDidChangeActiveTextEditor((ed) => { if (ed) { lastEditor = ed; lastShown = null; pushEditor(); } }));
  ctx.subscriptions.push(vscode.window.onDidChangeTextEditorSelection((e) => { if (e.textEditor === (vscode.window.activeTextEditor || lastEditor)) pushEditor(); }));
  ctx.subscriptions.push(vscode.window.onDidChangeTextEditorVisibleRanges((e) => { if (e.textEditor === (vscode.window.activeTextEditor || lastEditor)) pushEditor(); }));
  ctx.subscriptions.push(vscode.workspace.onDidCloseTextDocument((doc) => {
    if (lastEditor && lastEditor.document === doc) { lastEditor = vscode.window.visibleTextEditors[0]; pushEditor(); }
  }));
  ctx.subscriptions.push(vscode.window.tabGroups.onDidChangeTabs(onTabs));
  ctx.subscriptions.push(vscode.window.tabGroups.onDidChangeTabGroups(onTabs));
  onTabs();
  ctx.subscriptions.push(vscode.workspace.onDidChangeWorkspaceFolders(() => {
    for (const s of sessions) s.toPage({ t: "workspace", path: workspaceFolder() });
  }));
  // le schede aperte restano dopo un riavvio di VS Code, sulla stessa chat
  ctx.subscriptions.push(vscode.window.registerWebviewPanelSerializer("studiolo.tab", {
    async deserializeWebviewPanel(p, state) { setupTab(ctx, p, (state && state.chatId) || ""); },
  }));

  ctx.subscriptions.push(vscode.commands.registerCommand("studiolo.open", () => openTab(ctx)));
  ctx.subscriptions.push(vscode.commands.registerCommand("studiolo.newTab", () => newTab(ctx)));
  ctx.subscriptions.push(vscode.commands.registerCommand("studiolo.restart", () => {
    for (const s of sessions) s.restart();
  }));
  ctx.subscriptions.push(vscode.commands.registerCommand("studiolo.askSelection", () => {
    const text = selectionText();
    const tab = openTab(ctx);
    if (text) tab.session.toPage({ t: "insert", text });
  }));

  const item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  // la barra di stato accetta solo icone di un font, a un colore: il logo (media/studiolo.woff) nel viola del logo
  item.text = "$(studiolo-logo) Studiolo";
  item.color = "#9a7bff";
  item.tooltip = "Apri Studiolo (Ctrl+Alt+J)";
  item.command = "studiolo.open";
  item.show();
  ctx.subscriptions.push(item);
}

function deactivate() {
  for (const s of [...sessions]) s.dispose();
}

module.exports = { activate, deactivate };
