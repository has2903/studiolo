// impostazioni del motore: Ollama integrato oppure un server compatibile con OpenAI (LM Studio, llama.cpp…)
$("#open-settings").click();
ok($("#s-engine").value === "ollama" && document.querySelector(".openai-only").hidden, "di base: Ollama integrato, niente campi del server");
$("#s-engine").value = "lmstudio"; $("#s-engine").dispatchEvent(new Event("change"));
ok(!document.querySelector(".openai-only").hidden && $("#s-openai_url").value === "http://127.0.0.1:1234/v1", "LM Studio: indirizzo predefinito");
$("#s-engine").value = "llamacpp"; $("#s-engine").dispatchEvent(new Event("change"));
ok($("#s-openai_url").value === "http://127.0.0.1:8080/v1", "llama.cpp: indirizzo predefinito");
$("#s-save").click();
const saved = sent.filter((x) => x.op === "save_settings").at(-1);
ok(saved?.settings.backend === "openai" && saved.settings.openai_url === "http://127.0.0.1:8080/v1", "salvato come server OpenAI");
$("#settings").open && $("#settings").close();
$("#open-settings").click();
ok($("#s-engine").value === "llamacpp", "riaperte: si riconosce llama.cpp dall'indirizzo");
$("#settings").close();
fromBackend({ kind: "models_info", external: true, name: "llama.cpp server", url: "http://127.0.0.1:8080/v1", models: [{ name: "qwen3-8b" }], suggested: [] });
ok($("#md-engine").textContent.includes("llama.cpp server") && $("#md-list").textContent.includes("qwen3-8b") && !$("#md-sugg").innerHTML,
  "gestione modelli: elenco del server, niente download");
