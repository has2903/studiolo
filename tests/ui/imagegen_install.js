// 🎨 non installata: un clic propone di scaricarla e apre la finestra con l'avanzamento
fromBackend({ kind: "imagegen", ok: false, text: "mancano: sd-cli" });
const lab = $("#images-toggle").closest("label");
ok($("#images-toggle").disabled && lab.classList.contains("off"), "🎨 grigio");
lab.click(); await wait(30);
ok(!!$("#ask-pop") && !document.querySelector("dialog[open]"), "chiede prima di scaricare");
$("#ask-pop [data-ap=ok]").click(); await wait(30);
ok(sent.some((x) => x.op === "imagegen_install") && $("#models-dlg").open, "scarica, con l'avanzamento nella finestra dei modelli");
fromBackend({ kind: "engine_job", text: "Scarico ae.safetensors… 10 / 300 MB", done_bytes: 10, total: 300 });
ok($("#md-job .vbar") && !$("#md-job").hidden, "barra di avanzamento");
fromBackend({ kind: "imagegen", ok: true, text: "Z-Image Turbo" });
ok(!$("#images-toggle").disabled, "poi 🎨 si accende");
$("#models-dlg").close();
