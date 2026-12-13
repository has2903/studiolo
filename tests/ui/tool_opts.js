// Impostazioni → Strumenti: ogni opzione già scritta col predefinito, ↺ per tornarci, salvataggio solo delle modifiche
fromBackend({ kind: "settings", settings: { ...state.settings, web_k: 9, python: "/usr/bin/python3" },
  defaults: { web_k: 6, max_tokens: 12288, plan_steps: 8, run_timeout: 120, python: "/usr/bin/python3", tool_rounds: 12, notes_k: 5,
    image_steps: 8, web_page_chars: 12000, research_queries: 6, research_pages: 10, agent_rounds: 40, autofix_max: 2 },
  limits: { web_k: [1, 20], max_tokens: [1024, 131072], plan_steps: [2, 20], run_timeout: [5, 3600] } });
$("#open-settings").click();
const inp = (k) => $(`[data-topt="${k}"]`);
ok(inp("max_tokens").value === "12288" && inp("plan_steps").value === "8" && inp("python").value === "/usr/bin/python3", "caselle piene col predefinito");
ok(inp("web_k").value === "9" && inp("web_k").closest(".topt-row").classList.contains("changed"), "un valore cambiato si vede come cambiato");
ok(!inp("max_tokens").closest(".topt-row").classList.contains("changed"), "uno predefinito no");
inp("max_tokens").value = "30000"; inp("max_tokens").dispatchEvent(new Event("input", { bubbles: true }));
inp("plan_steps").value = "99";
$('[data-treset="web_k"]').click();
ok(inp("web_k").value === "6", "↺ rimette il predefinito");
$("#s-save").click(); await wait(20);
const s = sent.filter((x) => x.op === "save_settings").at(-1).settings;
ok(s.max_tokens === 30000 && s.web_k === null && s.plan_steps === 20, "salva: valore nuovo, predefinito = vuoto, fuori limite = riportato nei limiti");
ok(s.python === "/usr/bin/python3" && !("run_timeout" in s && s.run_timeout !== null), "python e tempo restano predefiniti");
$("#settings").open && $("#settings").close();
