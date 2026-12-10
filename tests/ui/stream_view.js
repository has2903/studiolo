// mentre la risposta arriva: scorrere in su non riporta giù; i riquadri aperti o chiusi a mano restano così
window.requestAnimationFrame = (f) => setTimeout(f, 0);       // nella finestra nascosta i frame non scorrono
newChat();
for (let i = 0; i < 6; i++) state.chat.messages.push({ role: i % 2 ? "assistant" : "user", content: ("riga di testo\n\n").repeat(40) });
renderChat();
$("#input").value = "spiega"; sendMessage();
const rid = sent.filter((x) => x.op === "chat").at(-1).rid;
const delta = async (o) => { fromBackend({ kind: "delta", rid, content: "", thinking: "", ...o }); await wait(30); };
const el = messagesEl;
for (let i = 0; i < 5; i++) await delta({ thinking: "penso ancora un po'.\n\n".repeat(10) });
ok(el.scrollHeight - el.scrollTop - el.clientHeight < 5, "segue il testo nuovo finché sei in fondo");

// il ragionamento è aperto mentre pensa: chiuderlo a mano deve restare chiuso
let th = document.querySelector(".msg:last-child details.thinking");
ok(th && th.open, "ragionamento aperto mentre pensa");
th.querySelector("summary").click();
await delta({ thinking: "altro.\n\n" });
ok(!document.querySelector(".msg:last-child details.thinking").open, "chiuso a mano: resta chiuso al ridisegno");

// passo di Python finito (chiuso): aprirlo a mano mentre la risposta continua
fromBackend({ kind: "tool_start", rid, tool: "python", code: "print(1)" });
fromBackend({ kind: "tool_end", rid, output: "1", code: 0 });
await delta({ content: "Risultato" });
let py = [...document.querySelectorAll(".msg:last-child .tool-step details")].pop();
ok(py && !py.open, "passo finito: chiuso");
py.querySelector("summary").click();
for (let i = 0; i < 3; i++) await delta({ content: " ancora" });
py = [...document.querySelectorAll(".msg:last-child .tool-step details")].pop();
ok(py.open, "aperto a mano: resta aperto mentre arriva il testo");

// scorro in su di poco: non devo essere riportato giù
el.scrollTop = el.scrollTop - 60; el.dispatchEvent(new Event("scroll")); await wait(20);
const top = el.scrollTop;
for (let i = 0; i < 4; i++) await delta({ content: "\n\nnuovo paragrafo ".repeat(5) });
ok(Math.abs(el.scrollTop - top) < 3, `resta dove l'ho messa (${top} → ${el.scrollTop})`);
// torno in fondo: riprende a seguire
el.scrollTop = el.scrollHeight; el.dispatchEvent(new Event("scroll")); await wait(20);
await delta({ content: "\n\nfine ".repeat(10) });
ok(el.scrollHeight - el.scrollTop - el.clientHeight < 5, "tornato in fondo: segue di nuovo");
fromBackend({ kind: "done", rid, stats: {} }); await wait(30);
py = [...document.querySelectorAll(".msg:last-child .tool-step details")].pop();
ok(py.open && !document.querySelector(".msg:last-child details.thinking").open, "a risposta finita le scelte restano");
