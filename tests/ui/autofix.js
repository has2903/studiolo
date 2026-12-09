// 🔧 l'app scritta da gemma va in errore all'apertura: gemma riceve l'errore e corregge da sola, al massimo 2 volte
newChat();
const BAD = "```html\n<!doctype html><html><head><title>Rotta</title></head><body><p>" + "x".repeat(450) + "</p><script>nonEsiste();</script></body></html>\n```";
const GOOD = "```html\n<!doctype html><html><head><title>Ok</title></head><body><p>" + "y".repeat(450) + "</p><script>1;</script></body></html>\n```";
async function answer(text) {
  const c = sent.filter((x) => x.op === "chat").at(-1);
  fromBackend({ kind: "delta", rid: c.rid, content: text, thinking: "" });
  fromBackend({ kind: "done", rid: c.rid, stats: {} });
  await wait(3300);
}
$("#input").value = "fammi un'app"; sendMessage();
await answer(BAD);
let chats = sent.filter((x) => x.op === "chat");
ok(chats.length === 2 && /Correzione automatica/.test(state.chat.messages.at(-2).content) && state.chat.messages.at(-2).auto, "primo errore: gemma lo riceve da sola");
ok(/nonEsiste/.test(chats[1].messages.at(-1).content), "con il testo dell'errore");
await answer(BAD);
await answer(BAD);
chats = sent.filter((x) => x.op === "chat");
ok(chats.length === 3, `si ferma dopo 2 tentativi (richieste: ${chats.length})`);
ok(!$("#art-errors").hidden, "poi resta la barra rossa per decidere");
$("#input").value = "riprova"; sendMessage();
await answer(GOOD);
ok(sent.filter((x) => x.op === "chat").length === 4, "app senza errori: nessuna correzione");
state.settings.preview_autofix = false;
$("#input").value = "ancora"; sendMessage();
await answer(BAD);
ok(sent.filter((x) => x.op === "chat").length === 5, "si può spegnere");
delete state.settings.preview_autofix;
$('#artifact [data-art="close"]').click();
$("#open-settings").click(); await wait(50);
ok($("#s-preview_autofix").checked, "nelle Impostazioni è acceso");
$("#s-preview_autofix").checked = false; $("#s-save").click(); await wait(50);
ok(state.settings.preview_autofix === false && sent.some((x) => x.op === "save_settings" && x.settings.preview_autofix === false), "e si spegne da lì");
if ($("#settings").open) $("#settings").close();
delete state.settings.preview_autofix;
