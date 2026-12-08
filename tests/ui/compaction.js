// la compattazione non deve mai svuotare una chat (bug del 8/12) e usa il riquadro piccolo
fromBackend({ kind: "settings", settings: { model: "gemma4:26b", mode: "generale", agents: {}, num_ctx: 4096 } });
fromBackend({ kind: "chats", chats: [{ id: "X", title: "t", updated: 1 }] });
await wait(20); hook();
newChat(); state.chat.id = "X";
for (let i = 0; i < 6; i++) { state.chat.messages.push({ role: "user", content: "D" + i + " " + "x ".repeat(400) }); state.chat.messages.push({ role: "assistant", content: "R" + i + " " + "y ".repeat(400), steps: [] }); }
renderChat();
$("#ctx").click();
ok(!!$("#ctx-pop"), "Compatta apre il riquadro piccolo");
$("#ctx-pop [data-cp=go]").click();
ok(sent.some((x) => x.op === "compact"), "parte il riassunto");
sent = []; hook();
fromBackend({ kind: "compact_done", cid: state.compacting.cid, summary: "riassunto" });
const sv = sent.find((x) => x.op === "save_chat");
ok(sv?.chat.messages.length === 12, "salvataggio con tutti i 12 messaggi");
ok(sv?.chat.compact?.summary === "riassunto" && (sv.chat.compact.head || 0) >= 1, "riassunto salvato, primi messaggi tenuti interi");
const api = apiMessages();
ok(api[0].content.includes("riassunto") && api[1].content.startsWith("D0"), "a gemma: richiesta iniziale intera + riassunto");
// chat cambiata mentre compatta: si aggiorna solo il campo compact, mai i messaggi
$("#ctx").click(); $("#ctx-pop [data-cp=go]").click();
const cid = state.compacting?.cid;
newChat(); sent = []; hook();
fromBackend({ kind: "compact_done", cid, summary: "r2" });
ok(!sent.some((x) => x.op === "save_chat") && sent.some((x) => x.op === "chat_set_compact" && x.id === "X"), "chat cambiata: chat_set_compact, niente save_chat");
