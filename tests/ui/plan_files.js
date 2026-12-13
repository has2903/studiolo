// i file creati nei passi del piano compaiono in fondo alla risposta; i link inventati a file locali diventano testo
newChat();
const f1 = { name: "parte1.pptx", file: "/d/outputs/a/parte1.pptx", size: 30000 };
const f2 = { name: "Finale.pptx", file: "/d/outputs/b/Finale.pptx", size: 36000 };
state.chat.messages = [{ role: "user", content: "presentazione" }, { role: "assistant", content: "KXTOOL0KX\n\nEcco: **[Finale.pptx](sandbox:/home/x/Finale.pptx)** e [sito](https://example.com)",
  steps: [{ tool: "plan", code: 0, plan: [
    { title: "a", status: "done", sub: { content: "ok", steps: [{ tool: "python", code: 0, images: [f1] }] } },
    { title: "b", status: "done", sub: { content: "ok", steps: [{ tool: "python", code: 0, images: [f2] }] } }] }] }];
renderChat();
const pf = messagesEl.querySelector(".plan-files");
ok(pf && pf.querySelectorAll(".out-file").length === 2, "i file dei passi sono in fondo alla risposta");
ok(pf.querySelector(".out-file b").textContent === "Finale.pptx", "l'ultimo creato per primo");
ok(!messagesEl.querySelector('a[href^="sandbox:"]') && messagesEl.innerHTML.includes("<strong>Finale.pptx</strong>"), "il link sandbox: diventa il nome in grassetto");
ok(messagesEl.querySelector('a[href="https://example.com"]'), "i link veri restano");
