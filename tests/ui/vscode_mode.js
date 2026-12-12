// dentro VS Code: niente barra laterale, 🕘 elenca le chat della cartella aperta
window.STUDIOLO_WORKSPACE = "/home/prova/progetto";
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
