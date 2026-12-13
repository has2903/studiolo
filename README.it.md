# Studiolo

**Un assistente privato sul tuo computer: chat con l'intelligenza artificiale locale, calcoli veri, analisi dei dati, documenti Word, Excel e PowerPoint, traduzioni, lettura dello schermo, dei PDF e dei paper. Senza internet.**

*[English](README.md) · Italiano*

> Nel Rinascimento lo *studiolo* era la piccola stanza privata dove si studiava circondati dai libri.
> Quest'app è la stessa idea: i tuoi documenti e un'intelligenza artificiale che gira sulla tua scheda video, e niente esce dalla stanza.

Chat con i modelli di intelligenza artificiale che girano **sul tuo PC** (gemma4 e altri), al posto di Alpaca.
Niente internet, niente account: tutto resta in questa cartella.

> **Quale modello.** Studiolo funziona con qualsiasi modello che Ollama sa far girare (Qwen, Llama, Mistral, gemma…),
> oppure con LM Studio, llama.cpp, Jan, vLLM o un altro server compatibile con OpenAI. Il modello si sceglie sotto la
> casella di scrittura. In questa guida "il modello" è quello che hai scelto; **gemma4** è quello consigliato e
> predefinito, e gli esempi di memoria e velocità sono misurati con gemma4. Per gli strumenti (Python, appunti, agente,
> ricerca sul web) serve un modello che sappia chiamare strumenti; per leggere immagini e schermate, uno con la visione.

- **Dove si trova:** `~/Progetti/studiolo/`, con gli altri progetti. `~/Documenti` resta per i documenti veri e propri.
- **Come si apre:** dal menu delle applicazioni ("Studiolo"), oppure da terminale:

      python3 ~/Progetti/studiolo/studiolo.py

- **Requisiti:** Fedora con GTK4, libadwaita e WebKitGTK 6 (già presenti), più Alpaca installato,
  perché Studiolo usa il suo motore e i suoi modelli. Nessun pacchetto Python da installare.

---

## 1. Uso quotidiano

### La finestra

| Zona | Cosa c'è |
|---|---|
| Barra laterale | **＋ Nuova chat**, ricerca nelle chat, elenco delle chat; in fondo stato del motore, **📖 Guida**, **⚙ Impostazioni** |
| Barra in alto | ☰ (nasconde la barra laterale), agente, interruttori **Python / Appunti / Immagini / Internet / Domande / Agente**, titolo della chat, memoria usata, **⤓ Esporta** |
| Centro | i messaggi |
| In basso (come Claude) | la casella di testo; sotto a sinistra 📎 allegati, 📄 studia un PDF, 🔬 ricerca approfondita, 🎙 conversazione a voce, 🎤 dettatura; sotto a destra 💡 Ragiona, **modello** (con ⚙ Gestisci modelli…) e ➤ invia (diventa ■ per fermare) |

### Scorciatoie

| Tasti | Effetto |
|---|---|
| Invio | invia |
| Maiusc+Invio | va a capo |
| Ctrl+N | nuova chat |
| Ctrl+M | avvia/ferma la dettatura |
| Ctrl+Maiusc+M | avvia/termina la conversazione a voce |
| Esc | ferma la risposta in corso, oppure annulla la dettatura |

### I comandi in alto

- **Modello**: tutti i modelli scaricati con Alpaca. Un modello nuovo compare da solo quando torni sulla finestra.
- **Ragiona**: il modello "pensa" prima di rispondere. È più lento ma più preciso su matematica e logica;
  il ragionamento si apre cliccando "Ragionamento".
- **Agente (ruolo)**: il menu accanto al modello. Ogni agente ha le sue istruzioni e può accendere da solo gli
  strumenti giusti quando lo scegli. Ogni chat ricorda il suo.
  - *Generale*
  - *Tutor di matematica*: passo per passo, verifica i conti, propone un esercizio
  - *Programmatore*: codice completo, conciso, provato
  - *Studio dagli appunti*: cerca sempre prima nei tuoi file
  - *Traduttore*
  - *Sviluppatore (agente)*: accende 🤖 Agente, Python, Internet e Domande, e lavora sul progetto nella cartella
  - *Revisore testi*
  - **⚙ Gestisci agenti…** (ultima voce del menu): crea agenti tuoi (nome, istruzioni, strumenti da accendere),
    modifica quelli predefiniti ("Ripristina originale" li rimette com'erano) o elimina i tuoi. Sono salvati in
    `settings.json` (chiave `agents`).
- **🤖 Agente** (spento all'inizio): modalità agente sui file, vedi sotto.
- **Python**: il modello può eseguire Python da solo per fare calcoli e grafici invece di calcolare a mente.
- **Appunti**: il modello può cercare nei tuoi documenti (vedi §2).
- **Immagini**: il modello può generare immagini (vedi §2).
- **Domande** (acceso all'inizio): il modello può farti domande con opzioni cliccabili (vedi §2).
- **Internet** (spento all'inizio): il modello può cercare sul web e leggere pagine (vedi §2). Spento, nulla esce dal PC.
- **Memoria (barra con %)**: quanta parte della "memoria a breve termine" del modello (il contesto) è occupata dalla chat.
  Sopra il 70% diventa gialla, sopra il 90% rossa. Quando è piena, il modello inizia a dimenticare l'inizio:
  apri una chat nuova o aumenta il contesto nelle Impostazioni. Con la finestra stretta resta solo la percentuale.
- **⤓ Esporta**: la chat in Markdown (.md) o in PDF, con formule, codice e immagini.

### Sotto ogni messaggio

- **Copia**: il testo in Markdown, con i passaggi degli strumenti scritti per esteso.
- **🔊 Leggi**: lettura ad alta voce, in italiano o inglese secondo la lingua del testo.
- **Rigenera**: nuova risposta.
- **⇄ Confronta**: la stessa domanda a un secondo modello, con le due risposte affiancate.
  Puoi tenere quella che preferisci.
- **Modifica**: solo sui tuoi messaggi; riscrivi e rimandi.
- **Elimina**.

---

## 2. Cosa sa fare

### In breve

| Chiedi… | Cosa succede |
|---|---|
| un calcolo, una formula, una conversione | il modello scrive ed esegue Python (numpy, scipy, sympy) e risponde con i numeri calcolati, non stimati |
| di analizzare un CSV o un Excel | prima i **dati grezzi**, poi i **dati elaborati** (tabelle, grafici), poi **cosa ne ricava**, anomalie comprese |
| una relazione Word, un foglio Excel, una presentazione | file `.docx` / `.xlsx` / `.pptx` veri, con titoli, tabelle e formule, e i pulsanti **Apri** e **Salva…** |
| di tradurre un documento | Word, PowerPoint, Excel, Markdown o PDF tradotti interi mantenendo titoli, tabelle e stili (un PDF diventa un Word) |
| «cosa c'è sullo schermo?» | 🖥 ti fa scegliere una finestra o un'area; il modello la vede e spiega errori, grafici, finestre |
| di riordinare una cartella di paper | titolo, anno e DOI letti dai PDF, nomi chiari (*Cognome Anno - Titolo.pdf*), doppioni in `Doppioni/`, un file BibTeX; ogni spostamento lo confermi e si annulla |
| un'app o una simulazione | si apre nel pannello accanto; se va in errore il modello riceve l'errore e la corregge (di base 2 volte di fila) |
| calendario, database, GitHub… | con i server [MCP](https://modelcontextprotocol.io) che aggiungi nelle Impostazioni (**Strumenti esterni**, stesso formato `{"mcpServers": …}` degli altri assistenti); ogni azione chiede conferma |
| domande sui tuoi appunti, PDF e paper | risposte con nome del file e pagina |

Al primo avvio una **guida iniziale** (lingua, modello adatto alla scheda video, cosa ti serve, prime prove) prepara
tutto; si riapre da **Impostazioni → Rivedi la guida iniziale**.

### Testo, formule, codice
- **Markdown completo**: titoli, elenchi, tabelle, citazioni, link.
- **LaTeX** con KaTeX: `$...$`, `$$...$$`, `\[...\]`, matrici (`bmatrix`, `pmatrix`), `aligned`, `cases`...
  Le formule larghe scorrono in orizzontale. Una formula sbagliata appare in rosso, invece di far crashare l'app
  (era la causa dei crash di Alpaca).
- **Zoom della chat**: Ctrl + rotellina, Ctrl + +/− o il pizzico sul touchpad ingrandiscono solo i messaggi
  (testo, formule e codice); barra laterale e barra in alto restano uguali. Ctrl + 0 torna al 100%.
  Il livello resta salvato.
- **Codice** colorato, con i pulsanti ✎ Modifica, Copia e Salva. Le funzioni di modifica qui sotto valgono per
  **tutti i linguaggi**: Python, C/C++, MATLAB/Octave, LaTeX, Markdown, Julia, R, Fortran, Java, Rust, Go, SQL e altri
  (i colori di MATLAB, LaTeX, Julia, Fortran, Haskell, Scala, CMake, VHDL, Verilog e assembly sono in
  `web/vendor/hljs/languages.min.js`).
- **✎ Modifica**: scrivi direttamente dentro il riquadro del codice (per esempio per cambiare masse o gravità).
  Il codice resta colorato mentre scrivi. Tab inserisce 4 spazi, Invio mantiene il rientro, **Ctrl+Invio** chiude la modifica ed esegue, Esc o "✓ Fatto" chiudono la modifica.
  Il codice modificato resta salvato nella chat, e il modello vede la versione nuova.
  Alla prima modifica l'**originale** viene conservato: nella barra del riquadro compaiono
  **Modificata / Originale / Affiancate**. Affiancate mostra le due versioni una accanto all'altra con le righe cambiate
  evidenziate. ▶ Esegui esegue la versione che stai guardando (in Affiancate, la modificata).
  **↺ Ripristina** elimina la versione modificata e rimette il codice originale.
- **▶ Esegui** su Python, bash, JavaScript, **C e C++**: l'output appare in diretta, ■ ferma l'esecuzione.
  I grafici di matplotlib (`plt.show()`) e le immagini salvate dal programma vengono mostrati sotto.
  C++ si compila con `g++ -std=c++23 -O2 -Wall -Wextra` (C con `gcc -std=c17`): errori e avvisi del compilatore
  compaiono nell'output.
- **Programmi con finestra** (SFML, SDL2, raylib, GLFW, OpenGL): le librerie vengono riconosciute dagli `#include`
  e collegate da sole; il programma apre la sua finestra e resta aperto finché lo chiudi (niente timeout).
  Se la libreria non è installata, l'output dice quale pacchetto installare (es. `sudo dnf install SFML-devel`).
- **Input da tastiera** (`std::cin`, `scanf`, `input()`, `read`): mentre il programma gira, sotto l'output c'è
  la casella ⌨. Scrivi e premi Invio: il testo va al programma e resta nell'output, colorato. **Fine input**
  (o Ctrl+D nella casella) chiude l'input, per i programmi che leggono "fino alla fine". Un programma che aspetta
  input senza riceverlo resta in attesa fino a ■ Ferma o al timeout. Gli strumenti del modello non ricevono input.
- **🔧 Correggi**: se il codice eseguito va in errore, lo rimanda al modello insieme al messaggio d'errore.
- **SVG e Mermaid** (diagrammi) disegnati direttamente, con il pulsante "Codice" per vedere il sorgente.
  I blocchi HTML hanno un'"Anteprima" isolata.
- **Anteprima di Markdown e LaTeX**: il pulsante "Anteprima" mostra il testo impaginato sotto al codice e si aggiorna
  mentre lo modifichi. Per LaTeX è approssimata (titoli, grassetto, elenchi, formule con KaTeX), non un PDF compilato.

### Strumenti che il modello usa da solo
Ogni uso è mostrato in chat in un riquadro che puoi aprire.

| Strumento | Cosa fa | Limiti / sicurezza |
|---|---|---|
| 🐍 **run_python** | esegue Python (numpy, matplotlib) per calcoli, verifiche, grafici | isolato con bubblewrap: niente rete, file di casa in sola lettura, massimo 60 s |
| 📚 **search_notes** | cerca nei tuoi appunti e cita i file | solo le cartelle scelte nelle Impostazioni (predefinite `~/Documenti` e `~/Progetti`) |
| 🎨 **generate_image** | genera un'immagine da una descrizione | circa 20-35 s per 1024×1024, sulla scheda video |
| 🌐 **web_search** | cerca su internet (DuckDuckGo) | solo con l'interruttore **Internet** acceso; manda a DuckDuckGo il testo della ricerca |
| 📄 **fetch_url** | legge il testo di una pagina web | massimo ~12.000 caratteri; niente PDF; alcuni siti con controllo anti-robot non si lasciano leggere |
| ❓ **ask_user** | ti fa una domanda con 2-5 opzioni in una finestrella sopra la barra della chat, e aspetta la risposta | solo quando la risposta cambia il risultato, o quando le chiedi di farti domande (quiz, interrogazioni, scelte guidate) |
| 🧠 **save_memory** | ricorda un fatto su di te per tutte le chat | i ricordi si vedono e si cancellano nelle Impostazioni |

**Immagini.** Chiedi per esempio "disegnami un faro in tempesta, acquerello, orizzontale". Il modello scrive da solo
un prompt dettagliato in inglese, che è la lingua che il modello capisce meglio, e sceglie un formato:

- quadrata 1024×1024;
- orizzontale 1216×832;
- verticale 832×1216.

Durante la generazione vedi una barra con gli 8 passi. Sotto l'immagine ci sono **Salva** e **Apri**, che la apre
nel visualizzatore. Le immagini restano in `data/images/`. Le scritte da far comparire nell'immagine vanno tra virgolette.

**Appunti.** Formati letti:

- PDF;
- Word (.docx), LibreOffice (.odt), PowerPoint (.pptx);
- Markdown, LaTeX, testo;
- codice;
- notebook Jupyter.

L'indice si aggiorna a ogni avvio, solo per i file cambiati, e con "Aggiorna indice" nelle Impostazioni.
I risultati sono link che aprono il file.

**Domande.** Nella finestrella clicchi un'opzione, oppure premi il suo numero (1, 2, 3…), oppure scrivi
una risposta tua in "Altro…" e premi Invio. Alcune domande accettano più risposte: le selezioni e premi Conferma.
✕ o Esc chiudono senza rispondere, e il modello procede con la scelta più ragionevole. Le formule nelle opzioni
vengono disegnate. Per un quiz scrivi per esempio "interrogami sulle derivate, 5 domande".

### Modalità agente (🤖)
Il modello lavora su **una cartella** che scegli tu (📂 nella barra sopra la casella di scrittura; la nuova chat tiene
l'ultima cartella usata), come un programmatore: esplora il progetto, modifica i file, compila, lancia i test e
corregge finché funziona, fino a 40 passi per risposta.

- **Liberi**: `list_files`, `read_file`, `search_files` (solo lettura).
- **Con la tua conferma**: `write_file`, `edit_file`, `run_command`. Sopra la casella compare il riquadro con la
  modifica in verde e rosso, o il comando: **Consenti**, **Consenti sempre in questa chat** (separato per modifiche
  e per comandi; "chiedi sempre" nella barra della cartella lo revoca), oppure **Rifiuta** scrivendo cosa preferisci
  (Esc rifiuta). ■ ferma tutto, anche un comando in corso.
- **↺ Annulla** su ogni modifica rimette il file com'era prima (un file creato dal modello va nel cestino).
- **Sicurezza**: ogni percorso è chiuso nella cartella scelta (niente `../`, percorsi assoluti o link che escono).
  I comandi invece girano come te, senza isolamento: per questo li approvi uno per uno. Tempo massimo per comando:
  quello delle Impostazioni (120 s). Codice in `agent_tools.py`.

### Studiare un PDF (📄)
Il PDF si apre a sinistra della chat, pagina per pagina (disegnate con `pdftoppm` solo quando stanno per comparire).
La domanda riguarda la pagina che stai guardando: al messaggio vengono aggiunti il testo della pagina (`pdftotext`)
e, per l'ultima domanda, anche l'immagine della pagina, così il modello vede formule e figure. Il chip 📄 sul messaggio
riporta a quella pagina. Si può spegnere l'allegato della pagina dalla barra sopra la casella.

### Ricerca approfondita (🔬)
Il messaggio dopo 🔬 diventa una ricerca (`research.py`): il modello pianifica 4-6 ricerche, legge fino a 10 pagine in
parallelo, estrae appunti da ognuna, fa un secondo giro sulle lacune e scrive un rapporto con citazioni [n] e
l'elenco delle fonti. Circa 2-4 minuti; ■ la ferma.

### App e simulazioni nel pannello (⧉)
Una risposta con un'app HTML (più di qualche riga) si apre da sola in un pannello a destra, in un iframe isolato
(script sì, accesso ai tuoi file e alla rete dell'app no). Anteprima / Codice, ↻ riavvia, ⇔ allarga, Salva come .html.
Il bordo si trascina. Modificare il blocco con ✎ aggiorna il pannello. Ogni blocco HTML o SVG ha "⧉ Pannello".

### Dentro VS Code
L'estensione in `vscode/` mette Studiolo in VS Code come un assistente di programmazione: una scheda dell'editor che
si sposta dove vuoi (Ctrl+Alt+J), 🕘 con le chat della cartella aperta, il modello vede il file aperto e la selezione (⧉ sotto la casella), chat nuove sulla cartella aperta
(con 🤖 Agente lavora sui file del progetto). È lo stesso programma senza finestra (`shell_vscode.py`), con le stesse
chat e impostazioni. Si installa dall'app: **Impostazioni → ＋ Aggiungi a VS Code** (VS Code o VSCodium, anche in Flatpak; da sorgente anche `python3 vscode/build_vsix.py --install`).
Dettagli in [vscode/README.md](vscode/README.md).

### Modelli e motore (⚙ Gestisci modelli…, in fondo al menu dei modelli)
- Elenco dei modelli installati, con dimensione e quale è caricato nella scheda video (⏏ lo scarica dalla memoria).
- **Trova e scarica**: cerca mentre scrivi tra tutti i modelli aperti, nella libreria di Ollama (ricerca di
  ollama.com) e tra i modelli **GGUF di Hugging Face** (API pubblica, ordinati per download), filtrabili per fonte.
  Ogni risultato mostra cosa sa fare (immagini, strumenti, ragionamento) e le taglie; aperto, elenca le versioni
  con peso, memoria necessaria e contesto, e il semaforo: 🟢 sta tutto nella scheda video, 🟡 in parte nella RAM
  (più lento; per i modelli "a esperti" come 30b-a3b resta abbastanza veloce), 🔴 troppo grande. È evidenziata la
  versione migliore che sta nella scheda. I modelli Hugging Face si scaricano come `hf.co/utente/modello:Q4_K_M`;
  quelli divisi in più file (che Ollama rifiuta) li scarica Studiolo pezzo per pezzo, riprendendo se si interrompe, e li importa nel motore.
  Sotto, "Consigliati e nome esatto" per scrivere un nome a mano. Avanzamento e ■ per fermare; **Elimina** chiede conferma.
- **Rendi indipendente da Alpaca**: copia il motore in `~/.local/share/studiolo/ollama` e sposta i modelli in
  `~/.local/share/studiolo/models`, lasciando un collegamento al vecchio posto (Alpaca continua a vederli).
  Dopo, Alpaca si può disinstallare.
- **Controlla aggiornamenti**: confronta con l'ultima versione di Ollama su GitHub e, se vuoi, la scarica (circa 2 GB).
  La versione precedente resta in `ollama.old`.

### Compiti impegnativi: piano e assistenti per ogni passo (📋)
Con l'interruttore **📋 Piano** acceso, prima di rispondere a una richiesta lunga (più di qualche riga) il modello decide in un
secondo se è un **compito impegnativo** (più parti da produrre, più analisi, codice con più componenti, ricerca + sintesi).
Se sì:
1. scrive un **piano** di 2-8 passi, ognuno con un brief dettagliato e autosufficiente (dati e vincoli tuoi riportati per intero);
2. ogni passo lo svolge un **assistente nuovo, con il contesto pulito**: vede solo l'obiettivo, il suo brief e i risultati
   dei passi precedenti (accorciati se tanti), e ha gli stessi strumenti (Python, appunti, web, file dell'agente…);
3. alla fine il modello riceve tutti i risultati e scrive **la risposta finale completa**.

In chat il riquadro 📋 mostra i passi che avanzano (○ ✱ ✓), e ogni passo si apre per vedere istruzioni, strumenti usati e
risultato. ■ ferma anche i passi; le domande (❓) e le conferme dell'agente funzionano anche dentro i passi.
Il modello può anche decidere da solo di fare un piano (strumento `create_plan`). Codice: `_maybe_plan` e `_plan_call` in
`studiolo.py`, `planStepHtml` in `web/app.js`. Prova reale: uno studio in 4 punti sul pendolo smorzato, 3 passi, circa 4 minuti.

**Testi lunghi** (report, relazione, tesina, articolo, manuale): il piano è di tipo `documento`, fino a 12 passi, e ogni
passo con `sezione=true` scrive una sezione che verrà incollata così com'è. Dopo le sezioni ci sono due passi automatici:
- **Controllo di coerenza**: un revisore legge tutto il documento (le sezioni lunghe accorciate nel mezzo se non ci sta) e
  restituisce un elenco di problemi: contraddizioni, ripetizioni, termini o notazione diversi, tono, titoli, requisiti
  mancanti, riferimenti inesistenti, salti tra le sezioni;
- **Correzioni e montaggio**: ogni sezione con problemi viene riscritta cambiando il meno possibile (se la versione nuova
  è molto più corta si tiene la vecchia), poi le sezioni vengono unite sotto un titolo e il documento viene mostrato
  intero, senza farlo riscrivere al modello (così non si accorcia).
Codice: `_doc_review` in `studiolo.py`.

### Documenti grandi: lettura a parti e mappa (📄)
Un PDF o un file di testo che supera il 45% di `num_ctx` non va nel messaggio. Viene salvato in `data/docs/<id>.json`
(`docs.py`: testo pagina per pagina, id = hash del testo) e il messaggio porta solo il riferimento (`docs`).
- **Prima domanda**: le pagine vengono divise in parti consecutive di circa il 45% della memoria. Ogni parte la legge un
  assistente nuovo, che scrive **Contenuto** (riassunto con le pagine, per la mappa) e **Per la richiesta** (il materiale
  utile alla domanda, con le pagine). Il modello risponde con quegli appunti.
- **Domande successive**: la mappa (i riassunti delle parti) va nel prompt di sistema e il modello ha due strumenti:
  `search_document` (pagine più pertinenti per parole chiave) e `read_document_pages` (testo completo di alcune pagine).
- Prova reale: il manuale di hwloc, 314 pagine e circa 216.000 token, con `num_ctx` 40.960. È stato letto in 13 parti
  (25-55 s ciascuna) e la risposta è arrivata in 7 min 40 s in tutto. Le pagine citate sono giuste.
Codice: `_docs_prepare`, `_doc_read`, `_doc_tool` in `studiolo.py`.

**Quando un PDF va a parti.** Ogni PDF allegato viene salvato come documento. Va a parti se da solo supera il 45% di `num_ctx`,
oppure se gli allegati di testo **tutti insieme** lo superano: in quel caso tutti i PDF passano alla lettura a parti.

### Più documenti insieme: studio di paper (📚)
Se allo stesso messaggio vanno a parti **due o più documenti**:
1. per ogni documento un assistente nuovo compila una **scheda** uguale per tutti: riferimento, citazione breve, tipo,
   obiettivo, metodo, dati e setup, risultati con i numeri, limiti, parole chiave, ciò che serve per la richiesta, sempre
   con le pagine. Un documento troppo lungo per una sola lettura (es. una tesi) prima si legge a parti, poi la scheda
   si scrive dagli appunti;
2. **Classificazione e confronto**: da tutte le schede escono le categorie (le tue, se le indichi), una **tabella di
   confronto** (metodo, dati, risultato chiave, categorie) e i **risultati principali** per categoria, segnando se i
   documenti concordano, sono in contrasto o se il risultato è di uno solo;
3. il modello risponde con schede e visione d'insieme, citando (Autore anno, pag. N). Se chiedi un **report**, il piano di tipo
   documento riceve schede e confronto come materiale per ogni sezione, e alla fine c'è il controllo di coerenza.

Le schede restano salvate nei documenti: alle domande dopo vanno nel prompt di sistema e `search_document` senza
`document` cerca in tutti i documenti della chat. Codice: `_papers_read`, `_overview_md` in `studiolo.py`.

### Domande sui documenti: risposte affidabili (🎯)
Un modello locale riporta bene **numeri e fatti di un singolo documento**; gli errori stanno soprattutto nelle
**generalizzazioni tra più documenti** («entrambi», «tutti», «nessuno»). Quindi:
- chiedi la prova: *«cita la frase esatta e la pagina»*;
- chiedi documento per documento e fai tu il confronto, invece di *«cosa hanno in comune?»*;
- una domanda per volta, e 💡 Ragiona acceso per i confronti;
- dopo la risposta, **✓ Verifica la risposta** (sopra la casella) le fa ricontrollare le frasi su più documenti.

Quando alleghi dei documenti, sopra la casella compaiono domande di esempio scritte così (`DOC_PROMPTS` in `web/app.js`).

### Memoria della chat e compattazione (📝)
La barretta in alto a destra è il contesto usato. Quando supera l'**80%**, **alla fine della risposta in corso** (mai a
metà di un compito, anche lungo), l'app compatta la chat:
1. dalla fine all'indietro tiene **interi** i messaggi che stanno in circa un quarto del contesto (almeno l'ultimo scambio),
   partendo sempre da un tuo messaggio;
2. i **primissimi** messaggi (la tua richiesta iniziale e la prima risposta) restano **sempre interi**: il modello li riceve
   alla lettera (accorciati nel mezzo solo se enormi, per esempio un file incollato);
3. quelli in mezzo li fa riassumere dal modello in un **riassunto di lavoro strutturato** (Obiettivo, Fatti e dati,
   Decisioni, Codice e file con i frammenti essenziali alla lettera, Formule, Stato attuale, Preferenze), con i risultati
   degli strumenti accorciati; se sono troppi per una passata li fa a pezzi, aggiornando il riassunto pezzo per pezzo;
4. alle compattazioni successive **aggiorna** il riassunto con i soli messaggi nuovi, invece di riassumere un riassunto.

Al modello arriva il riassunto nel prompt di sistema + gli ultimi messaggi. Tu continui a vedere tutta la chat; la riga
"📝 Conversazione compattata qui" mostra il riassunto e permette di annullare. Clic sulla barretta: compatta subito.
Rigenerare o modificare un messaggio che sta prima del taglio annulla la compattazione. Il riassunto è salvato nella chat
(`chat.compact`). Codice: `compactChat` in `web/app.js`, `do_compact` in `studiolo.py`.

### Allegati (📎, trascina o incolla)
- **Immagini**: le leggono i modelli con visione (gemma4 la ha).
- **PDF con testo**: il testo viene estratto e allegato. Se è più grande del 45% della memoria della chat (`num_ctx`)
  diventa un **documento grande** letto a parti (vedi sotto).
- **PDF scansionati**: OCR con tesseract, in italiano e inglese, fino a 40 pagine. Se tesseract mancasse,
  le prime 8 pagine vengono allegate come immagini.
- **File di testo e codice**: allegati così come sono.

### Voce
- **🎙 Conversazione a mani libere**: parli, l'app capisce da sola quando hai finito (pausa di circa 0,85 s),
  trascrive, il modello risponde e la risposta viene detta **frase per frase mentre il modello la scrive**, poi l'app torna ad
  ascoltarti. Se parli mentre il modello parla, si ferma e ascolta te. In questa modalità il modello risponde breve e senza
  codice o formule (a meno che tu li chieda); i blocchi di codice non vengono letti. Con le casse a volume alto meglio
  le cuffie. **■ Termina** nella barra blu.
- **🎤 Dettatura**: clic e parli, clic di nuovo e il testo compare nella casella. Riconosce da solo italiano o inglese,
  oppure puoi fissare la lingua nelle Impostazioni. Whisper *large-v3-turbo* sul processore, circa 2 s.
- **🔊 Leggi** e conversazione usano **Piper** (voce naturale, neurale, sul PC). In Impostazioni → **Voce che legge**
  scegli il motore (Piper oppure espeak-ng, robotico ma leggerissimo), la voce Piper (Paola o Riccardo in italiano,
  Lessac o Alan in inglese: una risposta in inglese usa la voce inglese se scaricata) e la velocità. Tono e timbro
  valgono solo per espeak. Le voci mancanti si scaricano lì (circa 60 MB l'una). "▶ Ascolta" prova senza salvare.

### Memoria e chat
- **Ricordi**: di' "ricordati che studio Ingegneria al PoliMi". Il modello lo salva e lo saprà in tutte le chat.
- **Titoli automatici**: dopo la prima risposta il modello dà un titolo breve alla chat.
- **Ricerca**: la casella "Cerca chat…" cerca nel testo di tutte le chat, non solo nei titoli.
- Eliminare una chat la sposta nel **cestino**, quindi si può recuperare.
- **Categorie**: "＋ Nuova categoria" in cima all'elenco. Le chat si spostano trascinandole su una categoria o con 📁
  accanto alla chat. Clic sul nome della categoria per comprimerla; passandoci sopra compaiono ＋ (nuova chat lì dentro),
  ✎ (rinomina) e 🗑 (elimina la categoria: le chat restano). Le categorie sono in `data/groups.json`.

### Impostazioni (⚙)

| Voce | Significato |
|---|---|
| Lingua dell'interfaccia | italiano o inglese (anche la guida; con l'inglese anche gli assistenti interni scrivono in inglese) |
| Prompt di sistema | istruzioni di base per il modello (vuoto = quelle predefinite, che spiegano cosa sa mostrare l'app) |
| Temperatura | creatività: 0,2 dà risposte precise e ripetibili, 1 risposte più varie (predefinita 0,7) |
| Contesto (token) | quanta chat il modello ricorda (predefinito 16384, massimo di gemma4 262144). Vedi "Quanto contesto usare" qui sotto |
| Tieni il modello in memoria | per quanto il modello resta caricato dopo l'ultima risposta (5m = 5 minuti) |
| Opzioni di ogni strumento (Strumenti) | caselle già scritte col valore predefinito e ↺ per tornarci: interprete Python, tempo massimo per il codice (120 s), strumenti per risposta (12), brani degli appunti (5), passi per un'immagine (8), risultati web (6) e testo letto per pagina (12.000 caratteri), ricerche (6) e pagine (10) della ricerca approfondita, passi del piano (8), passaggi dell'agente (40), lunghezza massima di una risposta (12.288 token), correzioni automatiche dell'anteprima (2) |
| Memoria | i ricordi salvati: aggiungi o cancella |
| Lingua della dettatura | automatica, italiano o inglese |
| Interprete Python per ▶ | predefinito `~/micromamba/envs/vision/bin/python` (numpy, matplotlib) |
| Cartelle degli appunti | una per riga (predefinite `~/Documenti` e `~/Progetti`) |
| Motore | **Ollama integrato** (consigliato) oppure un server già acceso compatibile con OpenAI: LM Studio (`http://127.0.0.1:1234/v1`), llama.cpp server (`:8080/v1`), Jan (`:1337/v1`), vLLM (`:8000/v1`) o un altro indirizzo, con la chiave API se serve. Con un server esterno i modelli si scaricano e si caricano nel suo programma, e «Contesto» va impostato uguale al suo. Codice: `backend.py` |
| Indirizzo Ollama | `http://127.0.0.1:11435` |
| Chiave per la ricerca web | facoltativa. Consigliata **Tavily** (chiave `tvly-...`, gratuita su app.tavily.com, 1000 ricerche al mese, senza carta). Va bene anche una chiave Ollama, ma la sua ricerca web richiede crediti (senza, risponde "402"). Se la chiave non funziona l'app usa DuckDuckGo. Senza chiave la ricerca usa DuckDuckGo, che blocca per qualche minuto chi cerca troppo spesso. Con una chiave gratuita del tuo account (ollama.com/settings/keys) usa la ricerca ufficiale di Ollama. Resta in `data/settings.json` |

#### Quanto contesto usare
Il contesto è quanta conversazione, compresi i PDF allegati, il modello tiene a mente. Il massimo di gemma4, sia 12b sia 26b,
è **262.144 token**, circa 200.000 parole. Ecco le misure su questo PC (RTX 5070 Ti 12 GB, 30 GB di RAM):

| Modello | 32.768 token | 131.072 token |
|---|---|---|
| gemma4:12b | 9,7 GB di scheda video | 11,0 GB, tutto ancora nella scheda video |
| gemma4:26b | scheda video piena, più 18 GB di RAM | quasi uguale |

gemma4 tiene il contesto lungo solo in pochi strati del modello, quindi aumentarlo costa poca memoria. Il prezzo vero è la
velocità: con testi molto lunghi la prima risposta può richiedere decine di secondi.

- **32.768**: uso normale.
- **131.072**: PDF o dispense lunghe, meglio con gemma4:12b, che resta tutto nella scheda video.
- **262.144**: solo per documenti enormi; con gemma4:26b è lento.

---

## 3. Come è fatta (know-how)

### Architettura in breve

```
┌──────────── finestra GTK4 / libadwaita (studiolo.py) ─────────────┐
│  WebKitGTK: tutta l'interfaccia è una pagina web locale (web/)       │
│     app.js  ──postMessage──►  Python  ──evaluate_javascript──► app.js │
└───────┬──────────────┬──────────────┬──────────────┬─────────────────┘
        │ HTTP         │ processi     │ processi     │ file
        ▼              ▼              ▼              ▼
   Ollama (CUDA)   bwrap+python   sd-cli (Vulkan)  data/ (chat, ricordi,
   porta 11435     run_python     immagini         indice appunti, immagini)
                   ▶ Esegui       Whisper, espeak
```

- **Interfaccia = HTML/CSS/JS** in `web/`, mostrata da WebKitGTK. È più facile da curare di un'interfaccia GTK
  e rende Markdown, LaTeX e SVG con librerie web collaudate, tutte locali in `web/vendor/` (funziona offline).
- **Ponte**: la pagina manda messaggi JSON `{op: "...", ...}` a Python (`window.webkit.messageHandlers.bridge`).
  Python li smista ai metodi `do_<op>` della finestra e risponde chiamando `window.fromBackend({kind: ...})`.
- **Lavori lunghi** (risposte, codice, immagini, dettatura) girano in thread separati: la finestra non si blocca mai.
- **Aspetto**: `web/style.css` usa una griglia di 4 px (`--s1`…`--s8`), tre raggi (`--r-sm`, `--r`, `--r-lg`) e
  tre altezze (`--h-sm` 28, `--h` 36, `--h-lg` 44). L'accento è il viola del logo (`--accent`), su grigi neutri,
  e il tema chiaro o scuro segue quello di sistema. Le icone sono SVG lineari disegnati nel codice, non emoji.

### Il motore dei modelli
- Se esistono, usa **il proprio motore e i propri modelli** in `~/.local/share/studiolo/ollama` e
  `~/.local/share/studiolo/models` (creati da "Rendi indipendente da Alpaca"). Altrimenti usa l'Ollama scaricato
  da Alpaca (`~/.var/app/com.jeffser.Alpaca/data/ollama_installation/bin/ollama`, con CUDA) e i suoi modelli
  (`~/.var/app/com.jeffser.Alpaca/data/.ollama/models`). I modelli si scaricano da ⚙ Gestisci modelli, senza Alpaca.
- All'avvio Studiolo **chiude Alpaca**, se è aperto, così i due programmi non si contendono la scheda video.
  Poi riusa Ollama se è già attivo, altrimenti lo avvia.
- Alla chiusura ferma Ollama e tutti i suoi processi figli (`killpg`), così non resta memoria video occupata.
  Log in `data/ollama.log`.
- Le risposte arrivano in streaming da `/api/chat`. `think` viene sempre mandato in modo esplicito, perché gemma4,
  se non lo riceve, ragiona comunque.

### Come funzionano gli strumenti
1. Python manda a Ollama la chat con l'elenco degli strumenti attivi.
2. Se il modello chiede uno strumento, Python lo esegue e mostra il riquadro in chat (`tool_start` → `tool_end`).
3. Python rimanda il risultato al modello, che continua. Al massimo ci sono 8 giri.
4. Nella chat salvata ogni passaggio è un segnaposto `KXTOOLnKX` nel testo, più il dettaglio in `steps`.
   Quando si riprende la chat, ogni passaggio torna al modello come una vera chiamata allo strumento
   (`tool_calls` più la risposta `tool`), non come testo: se fosse testo, il modello imparerebbe a "scrivere"
   l'uso dello strumento invece di usarlo (era la causa delle immagini annunciate ma mai generate).
   Se capita lo stesso, Python riconosce il testo finto `[Immagine generata con generate_image: «...»]`
   e genera davvero l'immagine con quel prompt. Solo Copia ed Esporta riscrivono i passaggi in testo.

### Formule senza crash
Prima vengono messi da parte i blocchi di codice, poi le formule vengono sostituite da segnaposto. Il Markdown
viene convertito (marked) e ripulito (DOMPurify), infine le formule vengono disegnate da KaTeX con
`throwOnError: false`. Una formula sbagliata diventa testo rosso e non tocca il resto della pagina.

### Generazione immagini
- **Perché non Ollama**: su Linux Ollama non genera immagini; quella funzione esiste solo su Mac (MLX).
- **Programma**: `imagegen/bin/sd-cli`, cioè stable-diffusion.cpp (release ufficiale Vulkan, versione master-1204).
  Usa la RTX tramite Vulkan.
- **Modelli** in `imagegen/models/`, 6,7 GB in tutto:
  - `z_image_turbo-Q4_K.gguf`: il generatore Z-Image Turbo;
  - `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`: legge il prompt;
  - `ae.safetensors`: il VAE, che trasforma il risultato in pixel.
- **Parametri**: 8 passi, `cfg-scale 1`, flash attention.
- **Memoria video**: prima di generare, il modello della chat viene scaricato dalla scheda video (`keep_alive: 0`), perché servono
  circa 8 GB liberi sui 12 disponibili. Il modello si ricarica da solo per la risposta successiva, qualche secondo in più.

### Voce: dettatura, Piper, conversazione
Tutto gira nell'ambiente **micromamba `studiolo-voice`** (Python 3.12 + faster-whisper + piper-tts, circa 650 MB),
separato dal Python di sistema. `voice.py` (nell'app) avvia `voice_worker.py` in quell'ambiente e gli parla con una
riga JSON per messaggio; il processo resta aperto, quindi i modelli si caricano una volta sola.

- **Trascrizione**: faster-whisper `large-v3-turbo`, sul processore in int8 (la scheda video è occupata dal modello).
  Il wav viene letto con numpy invece che con PyAV, che nella versione installata ha un'incompatibilità.
- **Voce**: Piper genera l'audio a pezzi e lo manda a `pw-cat` in un unico flusso, quindi tra una frase e l'altra
  non ci sono pause. Le voci stanno in `~/.local/share/studiolo/piper/` (da huggingface rhasspy/piper-voices).
- **Conversazione**: `pw-record` resta aperto a 16 kHz; ogni 30 ms si misura l'energia del segnale con una soglia
  che si adatta al rumore di fondo. 0,2 s di voce aprono una frase, 0,85 s di silenzio la chiudono. Mentre il modello parla
  la soglia è 2,6 volte più alta (per non interrompersi da sola con le casse) e 0,33 s di voce la interrompono.
- Se l'ambiente non c'è, la dettatura torna al Whisper di Alpaca (`stt.py`) e la lettura a espeak-ng.

Per ricrearlo su un altro PC:

    micromamba create -n studiolo-voice -c conda-forge python=3.12 -y
    ~/micromamba/envs/studiolo-voice/bin/pip install faster-whisper piper-tts

Il modello Whisper si scarica da solo al primo uso (circa 1,6 GB, in `~/.cache/huggingface`); le voci dalle Impostazioni.

### Ricerca su internet
Con l'interruttore **Internet** acceso il modello ha `web_search` e `fetch_url` (codice in `web_tools.py`).
La ricerca prova i motori in quest'ordine e passa al successivo se uno non risponde o non trova nulla:

1. **Tavily** (o Ollama), se c'è una chiave nelle Impostazioni. Tavily dà 1000 ricerche gratuite al mese.
2. **SearXNG** sul PC, su `http://127.0.0.1:8888`. È un metamotore gratuito, senza chiave, che interroga
   insieme Google, DuckDuckGo, Wikipedia e altri. Gira in un container podman che parte da solo al login:
   - configurazione: `searxng/settings.yml` (accetta solo connessioni da questo PC);
   - servizio: `~/.config/containers/systemd/searxng.container`;
   - comandi: `systemctl --user status searxng` (stato), `systemctl --user restart searxng` (riavvio),
     `podman pull docker.io/searxng/searxng:latest` e poi restart (aggiornamento);
   - da browser: http://127.0.0.1:8888 è un normale motore di ricerca, usabile anche a mano.
3. **DuckDuckGo**, come ultima risorsa: blocca per qualche minuto chi cerca troppo spesso.

Nel riquadro 🌐 della chat, accanto al numero di risultati, è scritto quale motore è stato usato.

### Ricerca negli appunti
La ricerca è **ibrida**: BM25 (parole) più **embeddinggemma** (significato), unite con Reciprocal Rank Fusion.
I vettori stanno in `data/notes_vectors.bin` e si calcolano solo per i brani nuovi o cambiati (1175 brani in circa 10 s);
una ricerca costa circa 0,05 s. Senza il modello `embeddinggemma` resta solo BM25. I risultati riportano la pagina
dei PDF. La parte BM25 in `notes.py`:

- i file vengono divisi in brani di circa 1200 caratteri;
- le parole vengono normalizzate (minuscole, senza accenti, tagliate a 7 lettere, così "matrice" e "matrici" coincidono);
- l'indice è salvato in `data/notes_index.json`.

La parte BM25 non usa modelli ed è istantanea.

### Esportazione PDF
Usa la stampa di WebKit verso la stampante virtuale "Stampa su file". Il nome cambia con la lingua del sistema,
per questo viene cercata per tipo. C'è un foglio di stile apposito per la stampa: colori chiari, senza pulsanti.

---

## 4. Cartelle e file

```
studiolo/
├── docs.py               documenti grandi: pagine, parti, ricerca per pagina
├── studiolo.py        finestra, ponte JS↔Python, motore, strumenti, esecuzione codice, PDF
├── notes.py              indice e ricerca negli appunti (BM25)
├── stt.py                dettatura con il Whisper di Alpaca (riserva)
├── voice.py              voce: processo Piper/Whisper, conversazione a mani libere (rilevamento della voce)
├── voice_worker.py       gira nell'ambiente studiolo-voice: faster-whisper + Piper
├── agent_tools.py        strumenti della modalità agente (file, comandi, annulla)
├── backend.py            il motore: Ollama oppure un server compatibile con OpenAI (LM Studio, llama.cpp, Jan, vLLM)
├── models_mgr.py         gestione modelli e motore (scarica, elimina, indipendenza da Alpaca, aggiornamenti)
├── research.py           ricerca approfondita
├── installa.sh           installatore per un altro PC
├── imagegen.py           generazione immagini (sd-cli)
├── web/
│   ├── index.html        struttura della pagina
│   ├── app.js            logica dell'interfaccia, rendering, modalità, prompt
│   ├── guide.js          testi ed esempi della 📖 Guida
│   ├── style.css         aspetto (tema chiaro/scuro automatico, stampa)
│   └── vendor/           KaTeX, marked, DOMPurify, highlight.js, Mermaid (offline)
├── imagegen/
│   ├── bin/              stable-diffusion.cpp (sd-cli + librerie Vulkan)
│   └── models/           Z-Image Turbo, Qwen3 4B, VAE
├── data/                 i TUOI dati (da salvare nei backup)
│   ├── chats/*.json      una chat per file
│   ├── images/           immagini generate
│   ├── memories.json     ricordi
│   ├── settings.json     impostazioni
│   ├── notes_index.json  indice degli appunti (si ricrea da solo)
│   ├── notes_vectors.bin vettori degli appunti per la ricerca per significato (si ricrea da solo)
│   └── ollama.log        log del motore
├── icon.svg              logo ("Vortice")
└── io.github.has2903.Studiolo.desktop   lanciatore per il menu delle app
```

### Lanciatore nel menu
Il file `.desktop` va copiato una volta tra le applicazioni di sistema:

    sudo cp ~/Progetti/studiolo/io.github.has2903.Studiolo.desktop /usr/share/applications/

Se sposti la cartella, aggiorna i percorsi `Exec=` e `Icon=` in quel file e ricopialo.

### Spostare la cartella sullo stesso PC
L'app non ha percorsi scritti nel codice, quindi la cartella si può spostare dove vuoi. Dopo lo spostamento:
1. Chiudi l'app prima di spostarla: le chat si salvano dentro `data/`.
2. Correggi `Exec=` e `Icon=` nel file `.desktop`, poi esegui:

       sudo cp <nuova-cartella>/io.github.has2903.Studiolo.desktop /usr/share/applications/
       sudo update-desktop-database /usr/share/applications

3. **Esci e rientra nella sessione**: finché non lo fai, GNOME continua ad aprire il vecchio percorso e a mostrare la vecchia icona.

### SearXNG su un altro PC
I modelli sono in `extra/searxng/`:

    mkdir -p searxng && cp extra/searxng/settings.example.yml searxng/settings.yml
    sed -i "s/CAMBIAMI/$(openssl rand -hex 32)/" searxng/settings.yml
    mkdir -p ~/.config/containers/systemd && cp extra/searxng/searxng.container ~/.config/containers/systemd/

Se la cartella dell'app non è `~/Progetti/studiolo`, correggi la riga `Volume=` di `searxng.container`.
Poi `podman pull docker.io/searxng/searxng:latest`, `systemctl --user daemon-reload` e
`systemctl --user start searxng`.

### Backup
Basta copiare `data/`. Tutto il resto si può ricreare. `imagegen/models` si può riscaricare da Hugging Face:

- `leejet/Z-Image-Turbo-GGUF`;
- `unsloth/Qwen3-4B-Instruct-2507-GGUF`;
- `Comfy-Org/z_image_turbo` (file `split_files/vae/ae.safetensors`).

---

## 5. Portarla su un altro PC

Studiolo nasce per **Linux** con GNOME o un desktop simile, ma gira anche su **Windows e macOS** (vedi
"Su Windows e macOS" qui sotto). La cartella è autonoma, quindi basta copiarla. Prima però serve installare
alcune cose sul nuovo PC.

### Su Windows e macOS
La stessa app si apre in una finestra **pywebview** (WebView2 su Windows, WebKit su macOS); la finestra GTK resta
quella di Linux (`shell_gtk.py`, `shell_webview.py`). Windows è provato su macchine vere (GitHub Actions); sui **Mac** veri (Intel e chip Apple)
l'app si apre nelle prove automatiche, ma nessuno l'ha ancora usata a mano.
Le versioni pronte (`Studiolo-windows.zip`, `Studiolo-macos-apple-silicon.dmg`,
`Studiolo-macos-intel.dmg`) sono nella pagina Releases su GitHub: non
sono firmate (Windows: **Ulteriori informazioni → Esegui comunque**; Mac: tasto destro sull'app → **Apri** la prima
volta) e non contengono la voce. Le immagini su Mac richiedono il chip Apple.

Requisiti: Windows 10/11 a 64 bit, oppure macOS 13 o più nuovo (meglio con chip Apple); Python 3.11 o più nuovo;
Ollama. Scheda NVIDIA consigliata su Windows (gemma4:26b vuole circa 12 GB di memoria video, gemma4:e4b ne basta 8);
su Mac il modello usa la memoria condivisa: 16 GB per gemma4:e4b, 32 GB o più per gemma4:26b.

1. Installa **Ollama** da ollama.com/download, avvialo e scarica un modello (`ollama pull gemma4:e4b`), oppure usa
   LM Studio o un altro server da **Impostazioni → Modello → Motore**.
2. Installa Python 3.11 o più nuovo: su Windows da python.org, spuntando **"Add python.exe to PATH"**; su Mac da
   python.org o con `brew install python`.
3. Scarica Studiolo (su GitHub **Code → Download ZIP**, poi estrai) o clonalo, e nella cartella:
   `python -m pip install -r requirements.txt` (su Mac `python3`).
4. Avvialo con `python studiolo.py` (su Mac `python3 studiolo.py`).

Facoltativi: la voce con `python -m pip install -r requirements-voice.txt` (poi scarichi una voce nelle
Impostazioni); le immagini con un clic sull'interruttore grigio 🎨, che scarica stable-diffusion.cpp adatto al
sistema e i modelli (circa 6,7 GB).

Differenze rispetto a Linux: il codice eseguito dal modello **non** è isolato con bwrap (non esiste lì), quindi
guarda cosa esegue; l'esportazione in PDF apre la stampa del
sistema ("Salva come PDF"); i PDF si leggono con pypdfium2 invece di poppler; Ollama è quello ufficiale, sulla
porta 11434, con i suoi modelli. Le versioni impacchettate
(`Studiolo.exe`, `Studiolo.app`) le prepara GitHub Actions (`.github/workflows/build.yml`), che intanto avvia
l'app su Windows e macOS veri per controllare che funzioni.

### Il modo veloce: il link e installa.sh
In **Impostazioni → Condividi l'app** ci sono **⧉ Copia link** e **🔗 Apri**: l'indirizzo del progetto su GitHub
(https://github.com/has2903/studiolo). Lì ci sono le versioni pronte nelle Release e il codice; le tue chat, i ricordi,
le impostazioni e le chiavi (`data/`) non escono mai dal PC.

Chi lo riceve, su Linux:

    git clone https://github.com/has2903/studiolo.git && cd studiolo && ./installa.sh

`installa.sh` (Fedora con dnf, Ubuntu/Debian con apt) installa i pacchetti, scarica l'ultimo motore Ollama in
`~/.local/share/studiolo/ollama`, crea l'ambiente della voce con micromamba (chiede conferma), sceglie il modello
adatto alla scheda video (gemma4:26b da 12 GB in su, e4b da 8 GB, e2b sotto) e lo scarica se vuoi, scarica i modelli per
le immagini se la scheda li regge (facoltativo, 6,3 GB) e aggiunge Studiolo al menu. Si può rilanciare: salta quello
che c'è già. SearXNG non viene installato (la ricerca web usa DuckDuckGo o una chiave Tavily).

I passi qui sotto sono il modo manuale, o per portare anche i tuoi dati.

### 1. Cosa copiare
- **Tutta la cartella `studiolo/`** (6,4 GB) su chiavetta o disco esterno, oppure in rete con
  `rsync -a ~/Progetti/studiolo/ utente@altro-pc:~/Progetti/studiolo/`.
- Per risparmiare spazio puoi non copiare `imagegen/models/` e riscaricare i modelli (vedi §4, Backup).
- **Attenzione alla privacy:** `data/` contiene le tue chat, i ricordi e le immagini. Se il PC non è tuo,
  oppure dai l'app a qualcun altro, copia la cartella **senza `data/`**. L'app la ricrea vuota al primo avvio.

### 2. Cosa installare sul nuovo PC
Su Fedora, in un solo comando:

    sudo dnf install python3-gobject gtk4 libadwaita webkitgtk6.0 poppler-utils bubblewrap espeak-ng tesseract tesseract-langpack-ita

Su Ubuntu o Debian recenti (24.04 o successive):

    sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-webkit-6.0 poppler-utils bubblewrap espeak-ng tesseract-ocr tesseract-ocr-ita

A cosa serve ciascuno:

| Pacchetto | Serve per | Se manca |
|---|---|---|
| python3-gobject, gtk4, libadwaita, webkitgtk6.0 | la finestra | l'app non parte |
| poppler-utils | leggere i PDF | i PDF non si allegano |
| bubblewrap | Python del modello, in isolamento | il modello non può eseguire codice |
| espeak-ng | 🔊 Leggi | niente lettura ad alta voce |
| micromamba + ambiente studiolo-voice | voce naturale, conversazione, dettatura senza Alpaca | vedi "Voce" nella parte 3 |
| tesseract + lingua ita | PDF scansionati | usa le immagini delle pagine al posto del testo |

### 3. Il motore e i modelli
**Strada più semplice: Alpaca.** Installa Alpaca da Flathub (`flatpak install flathub com.jeffser.Alpaca`), aprilo una
volta e scarica gemma4 (per esempio `gemma4:12b` se la scheda video ha meno di 12 GB). Studiolo trova da solo sia
il motore sia i modelli. La dettatura usa il Whisper di Alpaca: copia anche `~/.var/app/com.jeffser.Alpaca/data/whisper/small.pt`
dal vecchio PC nella stessa cartella del nuovo. È circa 460 MB e dà la qualità migliore in italiano.

**In alternativa, Ollama già installato:** se sul nuovo PC c'è Ollama di sistema, apri Impostazioni e metti
`http://127.0.0.1:11434` in "Indirizzo Ollama". Senza Alpaca però non c'è la dettatura.

### 4. Generazione immagini
Serve una scheda video con almeno 8 GB di memoria e i driver Vulkan, che di solito ci sono già (controlla con
`vulkaninfo --summary`). Va bene NVIDIA, AMD o Intel Arc. Senza una scheda adatta l'app funziona lo stesso: l'interruttore
Immagini diventa grigio, oppure la generazione dà un errore.

### 5. Lanciatore e impostazioni
1. Apri `io.github.has2903.Studiolo.desktop` con un editor di testo. Nelle righe `Exec=` e `Icon=` sostituisci
   `~/Progetti/studiolo` con il nuovo percorso, poi:

       sudo cp studiolo/io.github.has2903.Studiolo.desktop /usr/share/applications/
       sudo update-desktop-database /usr/share/applications

2. Apri l'app e, in **Impostazioni**, controlla "Interprete Python" e "Cartelle degli appunti", che contengono percorsi
   di questo PC. Se non c'è micromamba, l'app usa il `python3` di sistema, che per ▶ Esegui ha bisogno di numpy e matplotlib
   (`sudo dnf install python3-numpy python3-matplotlib`).

---

## 6. Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| "Motore non raggiungibile" in basso a sinistra | guarda `data/ollama.log`; controlla che Alpaca sia installato |
| Le risposte sono lente o il PC rallenta | il modello non sta tutto nella scheda video: usa gemma4:12b, o riduci il Contesto |
| Il modello dice di aver generato un'immagine ma non si vede | corretto l'8 dicembre 2026 (vedi §3, "Come funzionano gli strumenti"); se ricapita, chiedi "generala davvero" |
| La ricerca su internet dice "verifica anti-robot" | DuckDuckGo limita chi fa molte ricerche ravvicinate: aspetta qualche minuto e riprova, oppure metti una chiave Tavily nelle Impostazioni |
| La generazione di immagini dà errore di memoria | chiudi altri programmi che usano la GPU (giochi, Blender) e riprova |
| Un modello nuovo non compare | scaricalo in Alpaca, poi torna su Studiolo: la lista si aggiorna |
| La dettatura non parte | serve il microfono attivo in PipeWire, e il modello Whisper in `~/.var/app/com.jeffser.Alpaca/data/whisper/` |
| Il modello non trova nei miei appunti | controlla le cartelle nelle Impostazioni e premi "Aggiorna indice"; prova parole chiave diverse |
| Super+A non apre l'app, o mostra il logo vecchio, dopo averla spostata | ricopia il `.desktop` (vedi §4), poi `sudo update-desktop-database /usr/share/applications` ed esci e rientra nella sessione. GNOME Shell tiene in memoria il vecchio lanciatore e la vecchia icona finché non rientri |

## Licenza

[MIT](LICENSE): chiunque può usare, modificare e ridistribuire Studiolo, citando l'autore. Le librerie in
`web/vendor/` hanno le loro licenze (`web/vendor/LICENSE-*`); modelli e voci si scaricano con le loro.
