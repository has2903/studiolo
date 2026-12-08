newChat(); $("#input").value = "Scrivi un report"; sendMessage();
const rid = sent.find((x) => x.op === "chat").rid;
fromBackend({ kind: "tool_start", rid, tool: "plan", title: "Documento", code: "Report", plan: [{ title: "Intro", brief: "a" }, { title: "Controllo di coerenza", brief: "c" }, { title: "Correzioni e montaggio", brief: "d" }] });
for (let i = 0; i < 3; i++) { fromBackend({ kind: "delta", rid: rid + ":w" + i, content: "sub" + i, thinking: "" }); fromBackend({ kind: "plan_progress", rid, index: i, status: "done", secs: 3 }); }
fromBackend({ kind: "tool_end", rid, code: 0 });
fromBackend({ kind: "delta", rid, content: "# Titolo\n\n## Intro\n\ntesto", thinking: "" });
fromBackend({ kind: "done", rid, stats: {} });
await wait(150);
const el = document.querySelector(".msg:last-child");
ok(el.querySelector(".plan-head").textContent.startsWith("📝"), "riquadro 📝 Documento");
ok(!!el.querySelector(".bubble h1"), "il documento montato si vede sotto il piano");
