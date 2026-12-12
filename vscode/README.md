# Studiolo per VS Code

Studiolo dentro l'editor, come Claude Code: la stessa chat dell'app, con un modello che gira sul tuo PC.

- **Una scheda dell'editor**: `Ctrl+Alt+J`, il pulsante di Studiolo sopra il file o "Studiolo" nella barra di stato la
  aprono accanto al file. La trascini dove vuoi: a destra, a sinistra, sotto, in un'altra finestra.
  *Studiolo: Apri in una scheda nuova* ne apre un'altra (ognuna con la sua chat).
- **Le chat della cartella**: niente elenco laterale di tutte le chat. In alto **🕘** mostra le chat della cartella
  aperta in VS Code (con la spunta anche quelle delle altre cartelle), **＋** ne apre una nuova, ⚙ e 📖 sono
  impostazioni e guida (nel menu ⋯ in alto a destra). Dopo un riavvio di VS Code le schede tornano sulla loro chat.
- **Vede il file aperto**, come Claude Code: sotto la casella **⧉ file:righe** dice cosa vede il modello. Con una
  selezione riceve quella; senza, le righe sullo schermo con 150 righe sopra e sotto. Nelle anteprime (Markdown…) VS Code
  non dice dove sei: il modello riceve il file intero fino a 300 righe (⧉ dice «tutto»), altrimenti le prime 300, o la zona
  del sorgente se è aperto accanto. Per il resto il modello legge il file da solo con `read_open_file` (solo quel file, solo
  lettura, anche con l'Agente spento). Un clic su ⧉ lo esclude dalla domanda.
- **Motore e modello a mano**: il pallino accanto al nome del modello è verde se il modello è in memoria, vuoto se
  si caricherà alla prima domanda, giallo mentre si carica o il motore parte, rosso se il motore è spento. Un clic
  apre i comandi: ▶ Avvia / ⏻ Ferma il motore, **Carica in memoria** / **Togli dalla memoria** il modello. Caricato a
  mano resta in memoria finché non lo togli (anche chiudendo la scheda o VS Code); altrimenti si toglie da solo 5
  minuti dopo l'ultima risposta. Da solo non carica mai niente.
- **Scheda stretta**: gli interruttori (Python, Appunti, Internet…) stanno nel menu **🧰** in alto; schermo, PDF,
  ricerca e conversazione a voce in **⋯** accanto al microfono.
- **Agente sulla cartella aperta**: le chat nuove partono con la cartella del progetto; accendi 🤖 Agente per fargli
  leggere e modificare i file (con la tua conferma, come nell'app).
- I file di testo che Studiolo apre (appunti, codice, CSV…) si aprono in VS Code; immagini, PDF e documenti Office con
  l'app predefinita del sistema.

Chat, impostazioni e modelli sono gli stessi dell'app: è lo stesso programma (`shell_vscode.py`), senza finestra.
Non funziona dentro VS Code solo l'esportazione della chat in PDF (usa l'app).

## Installazione

Serve Studiolo installato sul computer (da sorgente o l'app per Windows e macOS). Nell'app: **⚙ Impostazioni →
Studiolo in VS Code → ＋ Aggiungi a VS Code**. Trova da solo VS Code o VSCodium (anche in Flatpak), costruisce
l'estensione per quella copia di Studiolo e la installa. Da sorgente si può anche:

```bash
python3 vscode/build_vsix.py --install
```

Con l'app impacchettata l'estensione avvia `Studiolo --vscode` (niente finestra, solo il programma).

Poi in VS Code: *Developer: Reload Window*. Funziona anche con VS Code in Flatpak: il programma parte fuori dal
Flatpak (`flatpak-spawn --host`), dove ci sono Ollama e le librerie. Se la cartella di Studiolo si sposta, indica
quella nuova nell'impostazione `studiolo.folder`; per un altro Python, `studiolo.python`. I messaggi del programma
sono nel pannello Output → *Studiolo*.
