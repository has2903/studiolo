# Studiolo per VS Code

Studiolo dentro l'editor, come Claude Code: la stessa chat dell'app, con Gemma in locale.

- **Una scheda dell'editor**: `Ctrl+Alt+J`, il pulsante di Studiolo sopra il file o "Studiolo" nella barra di stato la
  aprono accanto al file. La trascini dove vuoi: a destra, a sinistra, sotto, in un'altra finestra.
  *Studiolo: Apri in una scheda nuova* ne apre un'altra (ognuna con la sua chat).
- **Le chat della cartella**: niente elenco laterale di tutte le chat. In alto **🕘** mostra le chat della cartella
  aperta in VS Code (con la spunta anche quelle delle altre cartelle), **＋** ne apre una nuova, ⚙ e 📖 sono
  impostazioni e guida (nel menu ⋯ in alto a destra). Dopo un riavvio di VS Code le schede tornano sulla loro chat.
- **Vede il file aperto**, come Claude Code: sotto la casella **⧉ file:righe** dice cosa vede gemma (le righe
  selezionate o, senza selezione, quelle sullo schermo; al massimo 300 righe). Un clic lo esclude dalla domanda.
  Tasto destro sul codice → *Chiedi a Studiolo della selezione* lo copia anche nella casella.
- **Stato del modello**: il pallino accanto al nome del modello è verde se il modello è in memoria (risponde
  subito), vuoto se il motore è pronto ma il modello si caricherà alla prima domanda, giallo mentre il motore parte,
  rosso se il motore è spento. Non carica mai il modello in anticipo.
- **Scheda stretta**: gli interruttori (Python, Appunti, Internet…) stanno nel menu **🧰** in alto; schermo, PDF,
  ricerca e conversazione a voce in **⋯** accanto al microfono.
- **Agente sulla cartella aperta**: le chat nuove partono con la cartella del progetto; accendi 🤖 Agente per fargli
  leggere e modificare i file (con la tua conferma, come nell'app).
- I file di testo che Studiolo apre (appunti, codice, CSV…) si aprono in VS Code; immagini, PDF e documenti Office con
  l'app predefinita del sistema.

Chat, impostazioni e modelli sono gli stessi dell'app: è lo stesso programma (`shell_vscode.py`), senza finestra.
Non funziona dentro VS Code solo l'esportazione della chat in PDF (usa l'app).

## Installazione

Serve Studiolo già funzionante sul computer. Dalla cartella di Studiolo:

```bash
python3 vscode/build_vsix.py --install
```

Poi in VS Code: *Developer: Reload Window*. Funziona anche con VS Code in Flatpak: il programma parte fuori dal
Flatpak (`flatpak-spawn --host`), dove ci sono Ollama e le librerie. Se la cartella di Studiolo si sposta, indica
quella nuova nell'impostazione `studiolo.folder`; per un altro Python, `studiolo.python`. I messaggi del programma
sono nel pannello Output → *Studiolo*.
