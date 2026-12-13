// mentre una chat risponde se ne può aprire un'altra per leggerla; la risposta continua e si salva
window.requestAnimationFrame = (f) => setTimeout(f, 0);
newChat();
$("#input").value = "domanda lunga"; sendMessage();
const rid = sent.filter((x) => x.op === "chat").at(-1).rid;
const A = state.chat;
const delta = async (t) => { fromBackend({ kind: "delta", rid, content: t, thinking: "" }); await wait(30); };
await delta("prima parte. ");
const old = { id: "vecchia", title: "Chat vecchia", messages: [{ role: "user", content: "ciao" }, { role: "assistant", content: "risposta vecchia" }] };
fromBackend({ kind: "chat", chat: old });
await wait(20);
ok(state.chat.id === "vecchia" && messagesEl.textContent.includes("risposta vecchia"), "si apre la chat vecchia mentre l'altra risponde");
await delta("seconda parte. ");
ok(!messagesEl.textContent.includes("seconda parte") && A.messages[1].content.includes("seconda parte"), "il testo nuovo va nella chat giusta, non in quella aperta");
sent = []; $("#input").value = "nuova domanda"; sendMessage();
ok(!sent.some((x) => x.op === "chat"), "da qui non si manda una domanda finché l'altra risponde");
fromBackend({ kind: "chat", chat: { ...A, messages: A.messages.slice(0, 1) } });   // da disco manca la risposta in corso
await wait(20);
ok(state.chat === A && messagesEl.textContent.includes("prima parte") && messagesEl.textContent.includes("seconda parte"), "tornando indietro si vede la risposta in corso");
await delta("terza. ");
ok(messagesEl.textContent.includes("terza"), "e continua ad arrivare lì");
fromBackend({ kind: "chat", chat: old }); await wait(20);
sent = [];
fromBackend({ kind: "done", rid, stats: { eval_count: 5 } }); await wait(20);
const saved = sent.find((x) => x.op === "save_chat");
ok(saved && saved.chat.id === A.id && saved.chat.messages[1].content.includes("terza") && state.chat.id === "vecchia" && !state.streaming,
  "finita mentre si legge l'altra: salvata, e la chat aperta resta quella");
