// 🖥 leggere lo schermo: il pulsante chiede la cattura, la cattura diventa un'immagine allegata ridotta
newChat();
$("#screen-btn").click();
ok(sent.some((x) => x.op === "screen_capture"), "chiede la cattura");
// PNG 2400×1200 fatto al volo
const c = document.createElement("canvas"); c.width = 2400; c.height = 1200;
c.getContext("2d").fillRect(0, 0, 100, 100);
fromBackend({ kind: "screen_shot", data: c.toDataURL("image/png").split(",")[1] });
await wait(400);
const a = state.attachments.at(-1);
ok(a && a.mime === "image/jpeg" && a.screen, "allegata come immagine");
const img = new Image(); img.src = "data:image/jpeg;base64," + a.data; await img.decode();
ok(img.width === 1920 && img.height === 960, "ridotta a 1920 px: " + img.width + "×" + img.height);
ok(/schermata/.test($("#input").placeholder), "suggerisce cosa chiedere");
sendMessage();
const chat = sent.filter((x) => x.op === "chat").at(-1);
const u = chat.messages.at(-1);
ok(/schermata/.test(u.content) && (u.images?.length || u.attachments?.length), "senza domanda: gemma la descrive");
ok(!/schermata/.test($("#input").placeholder), "il suggerimento torna normale");
fromBackend({ kind: "done", rid: chat.rid, stats: {} });
fromBackend({ kind: "screen_shot", cancelled: true });
fromBackend({ kind: "screen_shot", error: "niente portale" });
await wait(50);
ok(state.attachments.length === 0, "annullata o fallita: niente allegato");
