// aggiornamento disponibile: riquadro, ✕ chiude, Aggiorna scarica con avanzamento e Annulla
sent = []; hook();
fromBackend({ kind: "update_info", current: "0.2.0", info: { version: "0.3.0", url: "https://github.com/has2903/studiolo/releases/tag/v0.3.0", download: "https://x/w.zip", size: 30000000, method: "zip" } }); await wait(10);
ok(!$("#update-pop").hidden && $("#up-title").textContent.includes("0.3.0") && $("#up-text").textContent.includes("0.2.0"), "riquadro con la nuova versione");
$("#up-x").click(); await wait(10);
ok($("#update-pop").hidden, "✕ chiude il riquadro");
fromBackend({ kind: "update_info", current: "0.2.0", info: { version: "0.3.0", url: "u", download: "d", size: 100, method: "zip" } }); await wait(10);
$("#up-go").click(); await wait(10);
ok(sent.some((x) => x.op === "update_start") && $("#up-go").disabled && !$("#up-bar").hidden, "Aggiorna parte e mostra la barra");
fromBackend({ kind: "update_progress", done: 50, total: 100 }); await wait(10);
ok($("#up-bar > div").style.width === "50%", "avanzamento");
$("#up-x").click(); await wait(10);
ok(sent.some((x) => x.op === "update_stop") && !$("#update-pop").hidden, "✕ durante lo scaricamento annulla");
fromBackend({ kind: "update_progress", cancelled: true }); await wait(10);
ok(!$("#up-go").disabled && $("#up-bar").hidden, "dopo l'annullamento si può riprovare");
fromBackend({ kind: "update_info", current: "0.2.0", info: { version: "0.3.0", url: "u", download: "", size: 0, method: "" } }); await wait(10);
ok($("#up-go").textContent === "Apri la pagina", "senza pacchetto per questo sistema: apre la pagina");
$("#update-pop").hidden = true;
