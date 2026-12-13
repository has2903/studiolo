// Nome personalizzato di un modello: si vede nella barra della chat, ma alla chat va sempre il nome vero
const Q = "hf.co/unsloth/Qwen4-35B-A3B-GGUF:UD-IQ3_XXS";
fromBackend({ kind: "models", models: ["gemma4:26b", Q, "embeddinggemma:latest"] }); await wait(10);
$("#models-dlg").showModal();
fromBackend({ kind: "models_info", version: "0.40", standalone: true, engine_bin: "/x", models_dir: "/m", gpu: null, suggested: [],
  models: [{ name: "gemma4:26b", size: 1 }, { name: Q, size: 2 }, { name: "embeddinggemma:latest", size: 1, embedding: true }] }); await wait(10);
ok(!$('#md-list [data-md="rename"][data-name="embeddinggemma:latest"]'), "niente Rinomina per i modelli della ricerca negli appunti");
sent = []; hook();
$(`#md-list [data-md="rename"][data-name="${Q}"]`).click(); await wait(10);
$("#ask-pop .ask-input").value = "  Qwen4 codice ";
$('#ask-pop [data-ap="ok"]').click(); await wait(20);
const save = sent.find((x) => x.op === "save_settings");
ok(save && save.settings.model_names[Q] === "Qwen4 codice", "il nome scelto si salva, ripulito dagli spazi");
fromBackend({ kind: "models", models: ["gemma4:26b", Q] }); await wait(10);
const opt = [...$("#model-select").options].find((o) => o.value === Q);
ok(opt && opt.textContent === "Qwen4 codice" && opt.title === Q, "nella barra appare il nome scelto, quello vero nel suggerimento");
$("#model-select").value = Q; $("#model-select").dispatchEvent(new Event("change")); await wait(10);
ok($("#model-select").value === Q, "scegliendolo si usa il nome vero");
ok($("#md-list").textContent.includes("Qwen4 codice") && $("#md-list").textContent.includes(Q), "in Gestisci modelli si vedono tutti e due i nomi");
// nome vuoto: torna quello originale
sent = []; hook();
$(`#md-list [data-md="rename"][data-name="${Q}"]`).click(); await wait(10);
ok($("#ask-pop .ask-input").value === "Qwen4 codice", "la casella parte dal nome attuale");
$("#ask-pop .ask-input").value = "";
$('#ask-pop [data-ap="ok"]').click(); await wait(20);
const save2 = sent.find((x) => x.op === "save_settings");
ok(save2 && !(Q in save2.settings.model_names), "nome vuoto: si torna a quello originale");
$("#models-dlg").close();
