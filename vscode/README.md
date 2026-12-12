# Studiolo per VS Code

Studiolo dentro l'editor, come un assistente di programmazione: la stessa chat dell'app, con Gemma in locale.

- **Pannello laterale**: icona di Studiolo nella barra delle attività (si può trascinare nella barra laterale
  secondaria, a destra), oppure `Ctrl+Alt+J`, oppure "Studiolo" nella barra di stato.
- **Scheda nell'editor**: pulsante ↗ sopra il pannello o sopra un file, o il comando *Studiolo: Apri in una scheda
  dell'editor*.
- **Chiedi della selezione**: seleziona del codice e premi `Ctrl+Alt+J` (o tasto destro → *Chiedi a Studiolo della
  selezione*): il codice, con il percorso del file e le righe, finisce nella casella del messaggio.
- **Agente sulla cartella aperta**: le chat nuove partono con la cartella del progetto aperto in VS Code; accendi 🤖
  Agente per fargli leggere e modificare i file (con la tua conferma, come nell'app).
- I file di testo che Studiolo apre (appunti, codice, CSV…) si aprono in VS Code; immagini, PDF e documenti Office con
  l'app predefinita del sistema.

Chat, impostazioni e modelli sono gli stessi dell'app: è lo stesso programma (`shell_vscode.py`), senza finestra.
Non funziona dentro VS Code solo l'esportazione della chat in PDF (usa l'app).

## Installazione

Serve Studiolo già funzionante sul computer. Dalla cartella di Studiolo:

```bash
python3 vscode/build_vsix.py --install
```

Funziona anche con VS Code in Flatpak: il programma parte fuori dal Flatpak (`flatpak-spawn --host`), dove ci sono
Ollama e le librerie. Se la cartella di Studiolo si sposta, indica quella nuova nell'impostazione `studiolo.folder`;
per un altro Python, `studiolo.python`. I messaggi del programma sono nel pannello Output → *Studiolo*.
