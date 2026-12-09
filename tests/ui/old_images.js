// le immagini allegate vanno al modello solo nell'ultimo messaggio che ne ha
newChat();
const img = (n) => ({ name: n + ".png", mime: "image/png", data: "AAAA" + n });
state.chat.messages.push(
  { role: "user", content: "uno", attachments: [img("a")] }, { role: "assistant", content: "ok" },
  { role: "user", content: "due", attachments: [img("b")] }, { role: "assistant", content: "ok" },
  { role: "user", content: "tre", attachments: [img("c")] }, { role: "assistant", content: "ok" },
  { role: "user", content: "quattro" });
const api = apiMessages();
const users = api.filter((m) => m.role === "user");
ok(!users[0].images && !users[1].images && /già viste/.test(users[1].content), "le immagini vecchie non si mandano più, con una nota");
ok(users[2].images?.[0] === "AAAAc", "l'ultima sì");
ok(!users[3].images && users[3].content === "quattro", "la domanda nuova è intatta");
