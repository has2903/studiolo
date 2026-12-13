// mentre arriva la risposta la casella non viene ricreata: i riquadri restano gli stessi elementi, i clic non si perdono
window.requestAnimationFrame = (f) => setTimeout(f, 0);
newChat();
$("#input").value = "fammi un piano"; sendMessage();
const rid = sent.filter((x) => x.op === "chat").at(-1).rid;
const delta = async (o, r = rid) => { fromBackend({ kind: "delta", rid: r, content: "", thinking: "", ...o }); await wait(30); };
await delta({ thinking: "penso.\n\n" });
const th = document.querySelector(".msg:last-child details.thinking");
await delta({ thinking: "penso ancora.\n\n" });
ok(document.querySelector(".msg:last-child details.thinking") === th, "il ragionamento è lo stesso elemento tra un pezzo e l'altro");
ok(th.textContent.includes("penso ancora"), "e il testo nuovo c'è");
th.open = false;   // come un clic tra un frame e l'altro
await delta({ thinking: "e ancora.\n\n" });
ok(!th.open, "chiuso a mano: resta chiuso");

// piano: il passo in corso si può chiudere e riaprire mentre lavora
fromBackend({ kind: "tool_start", rid, tool: "plan", code: "obiettivo", plan: [{ title: "Primo passo", brief: "a" }, { title: "Secondo passo", brief: "b" }] });
fromBackend({ kind: "plan_progress", rid, index: 0, status: "running" });
await delta({ thinking: "x" }, rid + ":w0");
let step = document.querySelector('.msg:last-child details[data-plan="0"]');
ok(step && step.open, "il passo in corso è aperto");
const sum = step.querySelector(":scope > summary");
sum.click();
for (let i = 0; i < 4; i++) await delta({ thinking: "lavoro sul passo.\n\n" }, rid + ":w0");
ok(document.querySelector('.msg:last-child details[data-plan="0"]') === step && !step.open, "chiuso durante il lavoro: resta chiuso ed è lo stesso elemento");
sum.click();
await delta({ content: "codice" }, rid + ":w0");
ok(step.open, "riaperto: resta aperto");
fromBackend({ kind: "plan_progress", rid, index: 0, status: "done", secs: 3 });
fromBackend({ kind: "plan_progress", rid, index: 1, status: "running" });
await delta({ thinking: "y" }, rid + ":w1");
ok(document.querySelector('.msg:last-child details[data-plan="1"]').open, "il passo successivo si apre da solo quando parte");
