newChat();
fromBackend({ kind: "pdf_text", name: "a.pdf", doc: { id: "aaaaaaaa01", name: "a.pdf", pages: 30, tokens: 40000 } });
fromBackend({ kind: "pdf_text", name: "b.pdf", doc: { id: "aaaaaaaa02", name: "b.pdf", pages: 30, tokens: 40000 } });
const btns = [...document.querySelectorAll("#doc-prompts .doc-p")];
ok(btns.map((b) => b.textContent).join("|") === "Compare document by document|Agreements and disagreements, with evidence|The same aspect in each document", "buttons in English");
btns[1].click();
ok($("#input").value.startsWith("Where do they agree"), "prompt in English");
ok(GUIDE_L.some((g) => g.id === "docask" && g.title.startsWith("Questions about documents")), "guide section in English");
