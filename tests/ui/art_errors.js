// errori JavaScript nell'anteprima: barra con l'errore e «Manda a gemma» che lo scrive nel messaggio
newChat();
$("#input").value = "app"; sendMessage();
const c = sent.find((x) => x.op === "chat");
fromBackend({ kind: "delta", rid: c.rid, content: "```html\n<!doctype html><html><head><title>Rotta</title></head><body><p>x</p><script>funzioneCheNonEsiste();</script></body></html>\n```", thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(300);
const block = [...document.querySelectorAll(".codeblock[data-kind=html]")].at(-1);
if ($("#artifact").hidden) block.querySelector('[data-act="panel"]').click();
for (let i = 0; i < 40 && $("#art-errors").hidden; i++) await wait(50);
ok(!$("#art-errors").hidden && /funzioneCheNonEsiste/.test($("#art-errors .ae-text").textContent), "l'errore della pagina compare nella barra");
$('#art-errors [data-ae="send"]').click();
ok(/funzioneCheNonEsiste/.test($("#input").value) && /senza riscriverlo da capo/.test($("#input").value), "«Manda a gemma» scrive l'errore nel messaggio");
ok($("#art-errors").hidden, "poi la barra si chiude");
$("#input").value = "";
$('#artifact [data-art="reload"]').click();
for (let i = 0; i < 40 && $("#art-errors").hidden; i++) await wait(50);
ok(!$("#art-errors").hidden, "dopo ↻ l'errore si rivede (la barra riparte da zero)");
$('#artifact [data-art="close"]').click();
// l'app accetta la navigazione verso data: (per l'anteprima): i link data: scritti dal modello vanno tolti
const md = document.createElement("div");
md.innerHTML = renderMarkdown("[clicca](data:text/html,<script>alert(1)</script>)");
ok(!md.querySelector('a[href^="data:"]'), "nessun link data: nelle risposte");
