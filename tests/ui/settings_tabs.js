// Impostazioni: schede, ricerca tra le schede, Avanzate aperte se contengono un risultato
$("#open-settings").click(); await wait(20);
ok($('#settings .set-pane.on').dataset.pane === "general" && $("#s-ui_lang").offsetParent, "si apre su Generale");
$('#set-tabs [data-tab="voice"]').click(); await wait(10);
ok($("#s-tts_engine").offsetParent && !$("#s-ui_lang").offsetParent, "scheda Voce");
$("#s-search").value = "temperatura"; $("#s-search").dispatchEvent(new Event("input")); await wait(10);
ok($("#s-temperature").offsetParent && $("#s-temperature").closest("details").open && !$("#s-tts_engine").offsetParent, "la ricerca trova Temperatura dentro Avanzate");
$("#s-search").value = "chiave"; $("#s-search").dispatchEvent(new Event("input")); await wait(10);
ok($("#s-web_key").offsetParent && !$("#s-engine").offsetParent, "non trova le parti nascoste (chiave dei server OpenAI)");
$("#s-search").value = "zzzz"; $("#s-search").dispatchEvent(new Event("input")); await wait(10);
ok(!$("#set-none").hidden, "nessun risultato: lo dice");
$('#set-tabs [data-tab="app"]').click(); await wait(10);
ok($("#s-search").value === "" && $("#s-uninstall").offsetParent && $("#s-temperature").closest("details").open === false, "clic su una scheda azzera la ricerca");
state.settings.keep_alive = "45m"; $("#settings").close(); $("#open-settings").click(); await wait(10);
ok($("#s-keep_alive").value === "45m" && $('#settings .set-pane.on').dataset.pane === "app", "un valore scritto a mano resta; si riapre sull'ultima scheda");
$("#settings").close(); state.setTab = "general";
