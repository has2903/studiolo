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

// un piano: mentre il passo 2 scrive, apro il passo 1 già finito; poi sopra compare il ragionamento
$("#input").value = "piano"; sendMessage();
const rid2 = sent.filter((x) => x.op === "chat").at(-1).rid;
fromBackend({ kind: "tool_start", rid: rid2, tool: "plan", code: "obiettivo", plan: [{ title: "Primo passo", brief: "a" }, { title: "Secondo passo", brief: "b" }] });
const m2 = state.chat.messages.at(-1), pst = m2.steps.find((x) => x.tool === "plan");
if (pst?.plan) { pst.plan[0].status = "done"; pst.plan[0].sub = { content: "fatto il primo", thinking: "", steps: [] }; pst.plan[1].status = "running"; }
await (async () => { fromBackend({ kind: "delta", rid: rid2 + ":w1", content: "scrivo…", thinking: "" }); await wait(30); })();
let p1 = document.querySelector('.msg:last-child details[data-plan="0"]');
ok(p1 && !p1.open, "passo finito chiuso");
p1.querySelector("summary").click();
for (let i = 0; i < 3; i++) { fromBackend({ kind: "delta", rid: rid2 + ":w1", content: " ancora", thinking: "" }); await wait(30); }
fromBackend({ kind: "delta", rid: rid2, content: "", thinking: "ragiono sopra" }); await wait(30);
p1 = document.querySelector('.msg:last-child details[data-plan="0"]');
ok(p1.open, "il passo vecchio aperto resta aperto mentre un altro scrive (anche con un riquadro nuovo sopra)");
