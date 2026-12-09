// librerie Python: stato nelle Impostazioni e proposta di installarle quando al codice ne manca una
$("#open-settings").click(); await wait(50);
ok(sent.some((x) => x.op === "pylibs_info"), "le Impostazioni controllano le librerie");
fromBackend({ kind: "pylibs", missing: ["sympy", "pandas"] });
ok(/sympy, pandas/.test($("#s-pylibs").textContent) && $("#s-pylibs [data-pylibs]"), "mostrano quelle mancanti con Installa");
$("#s-pylibs [data-pylibs]").click(); await wait(50);
ok(sent.some((x) => x.op === "pylibs_install") && $("#models-dlg").open && !$("#settings").open, "Installa: avanzamento nella finestra dei modelli");
$("#models-dlg").close();
fromBackend({ kind: "pylibs", missing: [] });
ok(/tutte presenti/.test($("#s-pylibs").textContent), "poi tutte presenti");
fromBackend({ kind: "settings_patch", settings: { python: "/x/pyenv/bin/python" } });
ok(state.settings.python === "/x/pyenv/bin/python", "il nuovo interprete arriva nelle impostazioni");
// codice che fallisce per una libreria mancante: la proposta compare una volta
newChat();
$("#input").value = "calcola"; sendMessage();
const c = sent.find((x) => x.op === "chat");
fromBackend({ kind: "tool_start", rid: c.rid, code: "import pandas" });
fromBackend({ kind: "tool_out", rid: c.rid, stream: "stderr", text: "ModuleNotFoundError: No module named 'pandas'\n" });
fromBackend({ kind: "tool_end", rid: c.rid, code: 1, images: [] });
await wait(50);
ok(/pandas/.test($("#ask-pop")?.textContent || ""), "propone di installare le librerie");
$("#ask-pop [data-ap=cancel]")?.click(); await wait(30);
fromBackend({ kind: "done", rid: c.rid, stats: {} });
