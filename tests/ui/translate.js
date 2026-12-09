// traduzione di un documento: passo con avanzamento, file con Apri/Salva, cronologia come vera chiamata
newChat();
$("#input").value = "traducilo in inglese"; sendMessage();
const c = sent.find((x) => x.op === "chat");
fromBackend({ kind: "tool_start", rid: c.rid, tool: "translate", code: "tesi.docx", lang: "inglese", path: "/d/files/x/tesi.docx" });
fromBackend({ kind: "tool_progress", rid: c.rid, step: 50, total: 200 });
await wait(200);
ok(/25%/.test(stepHtml(state.chat.messages.at(-1).steps[0])), "avanzamento");   // (rAF non gira a finestra nascosta)
fromBackend({ kind: "tool_end", rid: c.rid, code: 0, images: [{ name: "tesi (en).docx", file: "/d/outputs/y/tesi (en).docx", size: 9000 }] });
fromBackend({ kind: "delta", rid: c.rid, content: "Fatto.", thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(300);
const step = document.querySelector(".tool-step.translate");
ok(step && /✓/.test(step.textContent) && step.querySelector('[data-outf="open"]'), "file tradotto con Apri");
const api = assistantApi(state.chat.messages.at(-1));
const call = api.find((m) => m.tool_calls)?.tool_calls[0].function;
ok(call?.name === "translate_document" && call.arguments.path === "/d/files/x/tesi.docx" && call.arguments.target_language === "inglese", "cronologia strutturata");
