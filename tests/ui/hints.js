// 💡 suggerimenti mentre scrivi: solo proposte, il clic fa l'azione, ✕ nasconde, niente se è già a posto
newChat();
const chips = () => [...document.querySelectorAll("#hint-chips [data-hint]")].map((b) => b.dataset.hint);
const typeIn = async (t) => { $("#input").value = t; $("#input").dispatchEvent(new Event("input")); await wait(450); };
$("#tools-toggle").checked = false; $("#web-toggle").checked = false; $("#agent-toggle").checked = false;

await typeIn("ciao, come stai?");
ok(chips().length === 0, "una domanda normale: niente");
await typeIn("analizza questo csv delle misure e fammi un grafico");
ok(chips().includes("data") && chips().includes("python"), "dati: allega il file e accendi Python → " + chips());
ok(!$("#tools-toggle").checked, "non accende nulla da solo");
document.querySelector('#hint-chips [data-hint="python"]').click(); await wait(100);
ok($("#tools-toggle").checked && sent.some((x) => x.op === "save_settings" && x.settings.tools === true), "il clic accende Python");
ok(!chips().includes("python"), "e il suggerimento sparisce");
state.attachments.push({ name: "misure.csv", mime: "text/plain", text: "a,b", dataPath: "/d/misure.csv" }); renderAttachments(); await wait(50);
ok(!chips().includes("data"), "file allegato: non lo chiede più");
state.attachments = []; renderAttachments();

await typeIn("quali sono le ultime notizie sul prezzo del rame oggi?");
ok(chips().includes("web"), "notizie di oggi: Internet → " + chips());
document.querySelector('#hint-chips [data-hintx="web"]').click(); await wait(50);
ok(!chips().includes("web"), "✕ lo nasconde");
await typeIn("che prezzo ha oggi l'oro?");
ok(!chips().includes("web"), "e resta nascosto in questa chat");

await typeIn("traduci in inglese il mio documento word");
ok(chips().includes("translate"), "traduzione senza allegato → " + chips());
await typeIn("cosa vuol dire questo errore che vedo sullo schermo?");
ok(chips()[0] === "screen", "schermo → " + chips());
await typeIn("rinomina i pdf nella mia cartella degli articoli");
ok(chips().includes("agent"), "cartella → agente");
await typeIn("analyze this csv and plot the trend");
ok(chips().includes("data"), "anche in inglese");
await typeIn("calcola l'integrale di x^2 sin x tra 0 e pi, poi analizza un csv, traduci un pdf e cerca le ultime notizie");
ok(chips().length <= 3, "al massimo tre");
sendMessage(); await wait(50);
ok(document.querySelector("#hint-chips").hidden, "dopo l'invio spariscono");
state.streaming = false; newChat(); $("#tools-toggle").checked = false;
await typeIn("preparami un foglio excel per il budget con grafico delle spese");
ok(!chips().includes("data") && chips().includes("python"), "creare un Excel: non chiede un file, propone Python → " + chips());
