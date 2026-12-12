// agganci usati dall'estensione di VS Code (vscode/extension.js)
let viaVsc = [];
window.studioloBridge = (s) => viaVsc.push(JSON.parse(s));
send("ping_test", { a: 1 });
ok(viaVsc.at(-1)?.op === "ping_test", "con studioloBridge i messaggi passano da VS Code");
delete window.studioloBridge; hook();

window.studioloWorkspace("/home/prova/progetto");
newChat();
ok(state.chat.workdir === "/home/prova/progetto", "chat nuova sulla cartella aperta in VS Code");
window.STUDIOLO_WORKSPACE = "";

newChat();
$("#input").value = "";
window.studioloInsert("In `a.py` (righe 1-2):\n\n```python\nx = 1\n```\n\n");
ok($("#input").value.startsWith("In `a.py`") && document.activeElement === $("#input"), "selezione inserita nella casella");
window.studioloInsert("altro");
ok($("#input").value.includes("```\n\naltro"), "la seconda si aggiunge sotto");

window.studioloFileSrc = (p) => "https://file+.vscode-resource.vscode-cdn.net" + encodeURI(p);
state.chat.messages.push({ role: "assistant", content: "KXTOOL0KX", steps: [{ tool: "image", code_src: "gatto", image: { path: "/tmp/a b.png", secs: 1, seed: 2, size: "512x512" } }] });
renderChat(); await wait(30);
const img = document.querySelector(".tool-step.image img");
ok(img?.getAttribute("src") === "https://file+.vscode-resource.vscode-cdn.net/tmp/a%20b.png", "immagine dal percorso giusto in VS Code");
ok(document.querySelector(".tool-step.image a.img-link")?.getAttribute("href").startsWith("file:///tmp/"), "il link Apri resta un file");
delete window.studioloFileSrc;
