// dentro VS Code: niente barra laterale, 🕘 elenca le chat della cartella aperta
window.STUDIOLO_WORKSPACE = "/home/prova/progetto"; window.STUDIOLO_VSCODE = true;
let changed = [];
window.studioloChatChanged = (id, title) => changed.push([id, title]);
setupVSCode();
ok(document.body.classList.contains("no-sidebar") && getComputedStyle($("#sidebar")).display === "none", "barra laterale nascosta");
ok($("#vsc-history") && $("#vsc-new") && $("#vsc-settings"), "pulsanti 🕘 ＋ ⚙ in alto");
fromBackend({ kind: "chats", groups: [], chats: [
  { id: "a", title: "Bug nel parser", updated: 1765000000, group: "", workdir: "/home/prova/progetto" },
  { id: "b", title: "Sottocartella", updated: 1765000100, group: "", workdir: "/home/prova/progetto/src" },
  { id: "c", title: "Altro progetto", updated: 1765000200, group: "", workdir: "/home/prova/progetto2" },
  { id: "d", title: "Senza cartella", updated: 1765000300, group: "" } ] });
await wait(20);
$("#vsc-history").click(); await wait(20);
const titles = () => [...document.querySelectorAll(".vsc-item .t")].map((e) => e.textContent);
ok(JSON.stringify(titles()) === JSON.stringify(["Bug nel parser", "Sottocartella"]), "solo le chat di questa cartella: " + titles().join(", "));
$(".vsc-all input").click(); await wait(20);
ok(titles().length === 4, "con la spunta anche le altre");
$(".vsc-history input[type=search]").value = "parser"; $(".vsc-history input[type=search]").dispatchEvent(new Event("input")); await wait(20);
ok(titles().length === 1, "ricerca");
sent = []; hook();
document.querySelector(".vsc-item").click(); await wait(20);
ok(sent.some((x) => x.op === "load_chat" && x.id === "a") && !$(".vsc-history"), "clic apre la chat e chiude l'elenco");
fromBackend({ kind: "chat", chat: { id: "a", title: "Bug nel parser", messages: [{ role: "user", content: "ciao" }], workdir: "/home/prova/progetto" } }); await wait(30);
ok(changed.some(([id, t]) => id === "a" && t === "Bug nel parser"), "la scheda riceve chat e titolo");
$("#vsc-new").click(); await wait(20);
ok(state.chat.workdir === "/home/prova/progetto" && !state.chat.messages.length, "＋ nuova chat sulla cartella");
window.STUDIOLO_WORKSPACE = "";

// barra compatta e file aperto nell'editor
compactVSCode(); renderIde();
ok(!document.querySelector("header label.switch") && document.querySelectorAll(".vsc-tools-pop label.switch").length >= 6, "interruttori nel menu 🧰");
$("#vsc-tools").click(); await wait(10);
ok(!$(".vsc-tools-pop").hidden, "🧰 apre il menu");
$("#tools-toggle").click(); await wait(10);
ok($("#vsc-tools .n").textContent === String(document.querySelectorAll(".vsc-tools-pop input:checked").length), "il numero segue gli interruttori");
document.body.click(); await wait(10);
ok($(".vsc-tools-pop").hidden, "clic fuori lo chiude");
ok($(".plus-pop #pdf-btn") && $(".plus-pop #attach") && $(".cb-left #mic") && $(".cb-left #composer-plus"), "allegati, PDF & co. sotto ＋, il microfono resta");
window.studioloEditor({ path: "/p/src/a.py", rel: "src/a.py", lang: "python", sel: { a: 3, b: 5, text: "def f():\n  return 1" } });
ok(!$("#ide-chip").hidden && $("#ide-chip").textContent === "⧉ a.py:3-5", "⧉ mostra file e righe");
newChat();
$("#input").value = "cosa fa?"; sendMessage();
const um = state.chat.messages.filter((m) => m.role === "user").at(-1);
ok(um.content === "cosa fa?" && um.ide?.sel?.a === 3, "la domanda resta pulita, il contesto a parte: " + JSON.stringify([um.role, um.content, um.ide]));
const api = apiMessages(state.chat.messages.length).at(-1).content;
ok(api.includes("/p/src/a.py") && api.includes("```python\ndef f():") && api.trim().endsWith("cosa fa?"), "gemma riceve file e selezione");
fromBackend({ kind: "done", rid: sent.filter((x) => x.op === "chat").at(-1)?.rid, stats: {} }); await wait(20);
state.streaming = false;
$("#ide-chip").click();
ok($("#ide-chip").classList.contains("off") && ideContext() === null, "clic su ⧉ lo esclude");
$("#ide-chip").click();
window.studioloEditor(null);
ok($("#ide-chip").hidden, "nessun file aperto: niente ⧉");

// ⋯ in alto e pallino del modello
vscMenu(); setupModelDot();
ok($("#vsc-menu") && getComputedStyle($(".export")).display === "none", "guida, esporta e impostazioni sotto ⋯");
fromBackend({ kind: "models", models: ["gemma4:26b", "gemma3:4b"] }); $("#model-select").value = "gemma4:26b";
fromBackend({ kind: "engine", ok: true, text: "Motore pronto" });
fromBackend({ kind: "model_status", ok: true, loaded: [] }); await wait(10);
ok($("#model-dot").className === "off" && /prima domanda/.test($("#model-dot").title), "pronto ma non in memoria: pallino vuoto");
fromBackend({ kind: "model_status", ok: true, loaded: ["gemma4:26b"] }); await wait(10);
ok($("#model-dot").className === "on", "in memoria: pallino verde");
fromBackend({ kind: "model_status", ok: false, loaded: null }); await wait(10);
ok($("#model-dot").className === "err", "motore spento: rosso");
Object.defineProperty(document, "hidden", { value: false, configurable: true }); sent = []; hook(); pollModelStatus();
ok(sent.some((x) => x.op === "model_status"), "chiede solo lo stato");
window.STUDIOLO_VSCODE = false;
window.STUDIOLO_VSCODE = true;
window.studioloEditor({ path: "/p/learn/01_se2.md", rel: "learn/01_se2.md", lang: "markdown", preview: true, vis: { a: 1, b: 3, text: "# Teoria" } });
ok(ideText(ide.info).includes("anteprima") && ideText(ide.info).includes("# Teoria"), "anteprima Markdown: gemma riceve il file");
window.studioloEditor(null);
window.STUDIOLO_VSCODE = false;
window.STUDIOLO_VSCODE = true;
window.studioloEditor({ path: "/p/big.py", rel: "big.py", lang: "python", total: 1000, view: { a: 500, b: 540 }, vis: { a: 370, b: 669, text: "x = 1" } });
ok($("#ide-chip").textContent === "⧉ big.py:500-540", "⧉ con le righe sullo schermo");
ok(/sullo schermo le righe 500-540; qui le righe 370-669, 1000 righe in tutto/.test(ideText(ide.info)) && ideText(ide.info).includes("read_open_file"), "gemma sa dov'è e che può leggere il resto");
state.streaming = false; newChat(); sent = []; hook();
$("#input").value = "spiega"; sendMessage();
const pl = sent.find((x) => x.op === "chat");
ok(pl.tools.includes("open_file") && pl.open_file === "/p/big.py", "read_open_file disponibile anche senza agente");
fromBackend({ kind: "done", rid: pl.rid, stats: {} }); await wait(20); state.streaming = false;
window.studioloEditor(null);
window.STUDIOLO_VSCODE = false;
// clic sul pallino: motore e memoria a mano
window.STUDIOLO_VSCODE = true;
fromBackend({ kind: "engine", ok: true, text: "pronto" });
fromBackend({ kind: "model_status", ok: true, loaded: [], pinned: false }); await wait(10);
$("#model-dot").click(); await wait(10);
const ep = $(".vsc-engine-pop");
ok(ep && !ep.hidden && ep.textContent.includes("non in memoria") && ep.querySelector('[data-eng="stop"]'), "il pallino apre motore e memoria");
sent = []; hook();
ep.querySelector('[data-eng="load"]').click(); await wait(10);
ok(sent.some((x) => x.op === "model_load" && x.name === $("#model-select").value) && $("#model-dot").classList.contains("wait"), "Carica: chiede il caricamento, pallino giallo");
fromBackend({ kind: "model_status", ok: true, loaded: [$("#model-select").value], pinned: true }); await wait(10);
ok($("#model-dot").classList.contains("on") && $("#model-dot").classList.contains("pinned") && ep.textContent.includes("finché non lo togli"), "caricato: verde e fissato");
ep.querySelector('[data-eng="release"]').click(); await wait(10);
ok(sent.some((x) => x.op === "model_release"), "Togli dalla memoria");
ep.querySelector('[data-eng="stop"]').click(); await wait(10);
ok(sent.some((x) => x.op === "engine_stop"), "Ferma il motore");
fromBackend({ kind: "engine", ok: false, text: "Motore fermato" });
fromBackend({ kind: "model_status", ok: false, loaded: null, pinned: false }); await wait(10);
ok(ep.querySelector('[data-eng="start"]') && $("#model-dot").classList.contains("err"), "spento: rosso e ▶ Avvia");
document.body.click();
window.STUDIOLO_VSCODE = false;
// 🗂 Dati e spazio
sent = []; hook();
openData(); await wait(10);
ok(sent.some((x) => x.op === "data_info") && $("#data-dlg").open, "🗂 Dati: apre e chiede lo stato");
fromBackend({ kind: "data_info", folder: "/d", total: 3e8, parts: [
  { key: "chats", label: "Chat", desc: "d", how: "chat", path: "/d/chats", size: 5e6, count: 2 },
  { key: "files", label: "Allegati", desc: "d", how: "items", path: "/d/files", size: 2.9e8, count: 2, unused: 1, unused_size: 1.4e8 },
  { key: "ollama.log", label: "Registro del motore", desc: "d", how: "log", path: "/d/ollama.log", size: 2e5 },
  { key: "settings.json", label: "Impostazioni", desc: "d", how: "keep", path: "/d/settings.json", size: 1e3 }],
  items: [{ kind: "files", path: "/d/files/a", name: "a", inside: ["Report.docx"], size: 1.4e8, date: 1765550000, chats: [] },
          { kind: "files", path: "/d/files/b", name: "b", inside: ["b.pdf"], size: 1.5e8, date: 1765550000, chats: [{ id: "c1", title: "Tesi" }] }] });
await wait(10);
ok($("#dd-items").textContent.includes("Report.docx") && !$("#dd-items").textContent.includes("b.pdf"), "di base solo gli allegati non usati");
$('#dd-filter [data-f="all"]').click();
ok($("#dd-items").textContent.includes("Tesi"), "Tutti: mostra quale chat usa l'allegato");
$('#dd-items [data-ddtrash="/d/files/a"]').click(); await wait(10);
ok($("#data-dlg #ask-pop"), "la conferma sta dentro la finestra (cliccabile)");
$('#ask-pop [data-ap="ok"]').click(); await wait(10);
ok(sent.some((x) => x.op === "data_trash" && x.paths[0] === "/d/files/a"), "🗑 manda nel cestino l'allegato");
$("#data-dlg").close();
sent = [];
fromBackend({ kind: "chat_files_left", id: "c9", items: [{ path: "/d/files/z", name: "z", size: 2e6 }] }); await wait(10);
ok($("#ask-pop")?.textContent.includes("Tienili"), "eliminando una chat chiede degli allegati");
$('#ask-pop [data-ap="ok"]').click(); await wait(10);
ok(sent.some((x) => x.op === "data_trash" && x.paths[0] === "/d/files/z"), "…e li mette nel cestino se dici sì");
// crediti Tavily
fromBackend({ kind: "web_quota", engine: "Tavily", used: 8, limit: 1000, left: 992 }); await wait(10);
ok($("#web-quota").textContent === "992" && !$("#web-quota").hidden && $("#web-quota-set").textContent.includes("992 ricerche rimaste su 1000"), "Tavily: 992 accanto a 🌐 e nelle Impostazioni");
fromBackend({ kind: "web_quota", engine: "Tavily", used: 995, limit: 1000, left: 5 }); await wait(10);
ok($("#web-quota").classList.contains("low"), "pochi crediti: in giallo");
fromBackend({ kind: "web_quota", engine: "" }); await wait(10);
ok($("#web-quota").hidden && $("#web-quota-set").hidden, "senza chiave Tavily: niente numero");
