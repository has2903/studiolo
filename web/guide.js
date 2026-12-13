/* Guida dentro l'app: una scheda per funzione, con istruzioni brevi ed esempi da provare con un clic.
   Ogni esempio: { p: testo da scrivere, on: interruttori da accendere, agent: agente da scegliere }.
   Si apre da "📖 Guida" nella barra laterale. */
const GUIDE = [
  { id: "start", icon: "👋", title: "Primi passi", text: `
Scrivi nella casella in basso e premi **Invio** (Maiusc+Invio va a capo). Il modello risponde mentre scrive; **■** la ferma. Intanto puoi aprire altre chat per leggerle: la risposta continua e si salva da sola.
- Sotto la casella, a destra, scegli il **modello** (in fondo all'elenco *⚙ Gestisci modelli…*) e **💡 Ragiona**;
  a sinistra **＋** apre il menu con 📎 allegati, 🖥 schermo, 📄 PDF, 🔬 ricerca e 🎙 conversazione; accanto c'è 🎤 dettatura.
- In alto scegli l'**agente** (il ruolo: Tutor, Programmatore…).
- Gli **interruttori** nel menu **＋** (sotto *Strumenti*) dicono cosa il modello può usare da solo: 🐍 Python, 📚 Appunti, 🎨 Immagini, 🌐 Internet, ❓ Domande, 🤖 Agente.
  Quanto lavora ognuno (risultati, pagine, passi, tempi, lunghezza delle risposte) si regola in **Impostazioni → Strumenti**: ogni casella mostra il valore predefinito e **↺** lo rimette.
- Non ti ricordi cosa serve? Scrivi la richiesta: sopra la casella compaiono **suggerimenti** ("🐍 Accendi Python", "📊 Allega il file di dati"…). Un clic li attiva, ✕ li nasconde per quella chat; da solo non si accende niente.
- **Ctrl+N** apre una chat nuova; le chat sono nella barra laterale e si possono cercare e raggruppare.
- Tutto gira sul tuo PC: nulla esce, tranne quando accendi 🌐 Internet.`,
    ex: [{ p: "Ciao! Cosa sai fare? Rispondi con un elenco breve." }] },

  { id: "math", icon: "∑", title: "Formule, tabelle e diagrammi", text: `
Il modello scrive le formule in LaTeX e l'app le disegna (\`$x^2$\` nel testo, \`$$...$$\` a parte). Anche tabelle,
diagrammi **Mermaid** (flussi, sequenze, mappe) e disegni **SVG** vengono mostrati già pronti; il pulsante "Codice"
mostra il sorgente.`,
    ex: [{ p: "Scrivi la formula della trasformata di Fourier e spiega ogni simbolo." },
      { p: "Fammi un diagramma Mermaid del ciclo di vita di un processo nel sistema operativo." },
      { p: "Tabella di confronto tra metodo di Eulero, Runge-Kutta 4 e Verlet: ordine, stabilità, costo." }] },

  { id: "code", icon: "✎", title: "Codice: modificare e confrontare", text: `
Ogni blocco di codice ha **✎ Modifica**: scrivi dentro il riquadro (resta colorato). Tab = 4 spazi, Ctrl+Invio chiude
ed esegue, Esc chiude. Alla prima modifica l'originale resta: **Modificata / Originale / Affiancate** (le righe cambiate
sono evidenziate) e **↺ Ripristina**. Vale per ogni linguaggio: Python, C/C++, MATLAB, LaTeX, Markdown…
Markdown e LaTeX hanno anche **Anteprima**, che si aggiorna mentre scrivi.`,
    ex: [{ p: "Scrivimi un programma C++ che simula la caduta di un corpo con attrito, con g e massa come costanti in cima." },
      { p: "Scrivi un breve documento LaTeX con titolo, una sezione e l'equazione di Schrödinger." }] },

  { id: "run", icon: "▶", title: "Eseguire il codice", text: `
**▶ Esegui** sui blocchi Python, bash, JavaScript, **C e C++**: l'output arriva in diretta e ■ lo ferma.
- Grafici matplotlib (\`plt.show()\`) e immagini salvate compaiono sotto.
- Se il programma legge da tastiera (\`cin\`, \`input()\`), sotto l'output c'è la casella ⌨.
- C/C++ con finestra (SFML, SDL2, raylib, OpenGL): le librerie si collegano da sole.
- Se va in errore, **🔧 Correggi** lo rimanda al modello con il messaggio d'errore.`,
    ex: [{ p: "Programma C++ che chiede due numeri all'utente e stampa il massimo comun divisore." },
      { p: "Codice Python che disegna sin(x) e cos(x) tra 0 e 2π con matplotlib." }] },

  { id: "python", icon: "🐍", title: "Python del modello (calcoli)", text: `
Con **🐍 Python** acceso il modello esegue codice da solo per fare i conti invece di farli a mente: algebra lineare,
integrali numerici, statistiche, grafici. Gira isolato, senza rete e senza poter modificare i tuoi file. Ogni
esecuzione è in un riquadro che puoi aprire.`,
    ex: [{ p: "Calcola autovalori e autovettori della matrice [[2,1],[1,3]] e verifica il risultato.", on: ["tools-toggle"] },
      { p: "Integra numericamente e^(-x^2) tra 0 e 3 e confronta con il valore esatto.", on: ["tools-toggle"] }] },

  { id: "data", icon: "📊", title: "Analizzare dati", text: `
Allega un **CSV, Excel, ODS o JSON** (📎 o trascinalo): il file resta sul PC e il modello lo apre con Python. La risposta ha
tre parti: **Dati grezzi** (le prime righe com'erano), **Dati elaborati** (tabelle e grafici calcolati) e **Cosa ne
ricavo** (la sua lettura, con le anomalie). Non pulisce i dati se non glielo chiedi. Servono le librerie per i dati:
se mancano te lo propone, o le installi da Impostazioni.`,
    ex: [{ p: "Analizza questo file: andamento, valori strani e un grafico.", on: ["tools-toggle"] }] },

  { id: "office", icon: "📝", title: "Documenti Word, Excel e PowerPoint", text: `
Chiedi un documento e il modello lo crea con Python: **Word** con titoli e tabelle vere, **Excel** con formule (=SOMMA…)
e la prima riga bloccata, **PowerPoint** in 16:9 con un tema e poche righe per diapositiva. Con 🎨 Immagini acceso le immagini generate
finiscono dentro le slide. Sotto il passo compaiono **Apri** (con il programma predefinito) e **Salva…**; con 📋 Piano i file
creati nei passi sono raccolti in fondo alla risposta. Puoi anche allegare un Word o un PowerPoint: il modello ne legge il testo e può
salvarne una versione modificata.`,
    ex: [{ p: "Preparami un foglio Excel per il budget mensile con entrate, spese per categoria, totali e risparmio.", on: ["tools-toggle"] },
      { p: "Fammi una presentazione PowerPoint di 5 diapositive sui pannelli solari.", on: ["tools-toggle"] }] },

  { id: "translate", icon: "🌐", title: "Tradurre documenti", text: `
Allega un **Word, PowerPoint, Excel, PDF o Markdown** e chiedi la traduzione: il modello traduce tutto il documento a pezzi,
mantenendo titoli, tabelle, grassetti e diapositive, e ti dà il file tradotto con **Apri** e **Salva…**. Un PDF
diventa un documento Word (l'impaginazione di un PDF non si può riscrivere). Serve 🐍 Python acceso.`,
    ex: [{ p: "Traduci in inglese il documento allegato.", on: ["tools-toggle"] }] },

  { id: "screen", icon: "🖥", title: "Leggere lo schermo", text: `
**＋ → 🖥** sotto la casella: scegli cosa mostrare (una finestra, un'area o tutto lo schermo; su Linux lo chiede il
sistema) e la cattura diventa un'immagine allegata. Scrivi la domanda o invia così: il modello descrive cosa vede e cosa
conta (un errore, un grafico, cosa cliccare). Niente viene catturato finché non premi 🖥.`, ex: [] },

  { id: "tidypapers", icon: "🗂", title: "Riordinare una cartella di paper", text: `
Con **🤖 Agente** su una cartella di PDF chiedi di riordinarli: il modello legge titolo, anno, DOI e doppioni, propone i
nomi (*Cognome Anno - Titolo.pdf*) e i doppioni in **Doppioni/** in un solo elenco da confermare. Niente si cancella,
niente si sovrascrive, e **↺ Annulla** rimette tutto com'era. Può anche scrivere la bibliografia in un file .bib.`,
    ex: [{ p: "Riordina gli articoli di questa cartella: nomi chiari, doppioni da parte e bibliografia BibTeX.", on: ["agent-toggle"] }] },

  { id: "mcp", icon: "🔌", title: "Strumenti esterni (MCP)", text: `
MCP è un modo standard per dare a un assistente nuovi strumenti: calendario, database, GitHub, un programma tuo.
In **Impostazioni → Strumenti → Avanzate → Strumenti esterni** incolla la configurazione nello stesso formato degli altri assistenti
(\`{"mcpServers": {"nome": {"command": "…", "args": […]}}}\`, oppure \`"url"\` per un server HTTP) e premi **Prova**
per vedere gli strumenti. Il modello li usa quando servono; ogni azione chiede **Consenti / Rifiuta**, tranne quelle che
il server dichiara di sola lettura. \`"disabled": true\` spegne un server, \`"trust": true\` non chiede conferma.`, ex: [] },

  { id: "notes", icon: "📚", title: "Appunti", text: `
Con **📚 Appunti** il modello cerca nei tuoi documenti (PDF, Word, PowerPoint, Markdown, codice) nelle cartelle scelte nelle
**Impostazioni**, e cita file e **pagina**. La ricerca è doppia: per **parole** e per **significato** (embeddinggemma),
quindi trova un brano anche se usa parole diverse dalla domanda ("smorzamento" ↔ "attrito viscoso").
L'agente *Studio dagli appunti* cerca sempre lì prima di rispondere.`,
    ex: [{ p: "Cosa dicono i miei appunti sulla trasformata di Laplace?", on: ["notes-toggle"] },
      { p: "Dove nei miei appunti si parla di come un sistema perde energia nel tempo?", on: ["notes-toggle"] }] },

  { id: "pdfstudy", icon: "📄", title: "Studiare un PDF", text: `
**＋ → 📄** accanto alla casella apre un PDF **a sinistra della chat**. Scorri le pagine: la domanda che scrivi riguarda la
pagina che stai guardando (testo + immagine della pagina, così il modello vede anche formule e figure). Nella barra sopra
la casella scegli se allegare la pagina; il chip 📄 sul tuo messaggio riporta a quella pagina.`,
    ex: [{ p: "Spiegami questa pagina passo per passo, come a lezione." },
      { p: "Fammi 3 domande d'esame su questa pagina, senza soluzioni." }] },

  { id: "research", icon: "🔬", title: "Ricerca approfondita", text: `
Premi **＋ → 🔬** e scrivi la domanda: il modello fa un piano di 4-6 ricerche, legge fino a 10 pagine, prende appunti, cerca
quello che manca e scrive un **rapporto con fonti numerate** [1], [2]… In 2-4 minuti. Vedi i passi mentre lavora.`,
    ex: [{ p: "Stato dell'arte 2026 dei solutori numerici per equazioni differenziali stiff: metodi, librerie, confronto." }] },

  { id: "panel", icon: "⧉", title: "App e simulazioni nel pannello", text: `
Chiedi un'app, un gioco, una simulazione o un grafico interattivo: il modello scrive un file HTML e l'app lo apre
**in un pannello accanto alla chat**, pronto da usare. **Codice** mostra il sorgente; se lo modifichi con ✎ il pannello
si aggiorna; **Salva** lo salva come .html (si apre in qualsiasi browser). Ogni blocco HTML o SVG ha **⧉ Pannello**.`,
    ex: [{ p: "Fammi una simulazione interattiva di un pendolo smorzato con cursori per lunghezza, smorzamento e angolo iniziale." },
      { p: "Crea un quiz cliccabile di 5 domande sulle derivate, con punteggio finale." }] },

  { id: "images", icon: "🎨", title: "Immagini", text: `
Con **🎨 Immagini** il modello genera immagini sulla scheda video (circa 20 secondi). Puoi chiedere formato orizzontale o
verticale; sotto l'immagine ci sono Salva e Apri. Le immagini allegate con 📎 invece il modello le **guarda** e le descrive.`,
    ex: [{ p: "Genera un'immagine di un laboratorio di robotica futuristico, stile illustrazione, formato orizzontale.", on: ["images-toggle"] }] },

  { id: "web", icon: "🌐", title: "Internet", text: `
Con **🌐 Internet** il modello cerca sul web (Tavily, poi SearXNG sul PC, poi DuckDuckGo) e legge le pagine, citando le fonti.
Spento, nulla esce dal PC.`,
    ex: [{ p: "Qual è l'ultima versione di Fedora uscita e cosa porta di nuovo?", on: ["web-toggle"] }] },

  { id: "ask", icon: "❓", title: "Domande con opzioni", text: `
Con **❓ Domande** il modello può farti domande con opzioni cliccabili sopra la casella (tasti 1–5 per scegliere, o scrivi
una risposta tua). Lo fa quando la risposta cambia il risultato, o quando le chiedi di interrogarti.`,
    ex: [{ p: "Interrogami con 3 domande a scelta multipla sulle derivate, una alla volta.", on: ["ask-toggle"] }] },

  { id: "agents", icon: "🎭", title: "Agenti (ruoli)", text: `
Il menu accanto al modello sceglie l'**agente**: un ruolo con istruzioni sue (Tutor, Programmatore, Traduttore…) che
può anche accendere da solo gli strumenti giusti. **⚙ Gestisci agenti…** (ultima voce) crea agenti tuoi o modifica
quelli esistenti. Ogni chat ricorda il suo agente.`,
    ex: [{ p: "Spiegami il teorema di Gauss per il campo elettrico.", agent: "tutor" }] },

  { id: "agentmode", icon: "🤖", title: "Modalità agente sui file", text: `
Con **🤖 Agente** il modello lavora su una **cartella** che scegli (📂 sopra la casella): esplora il progetto, modifica i
file, compila e prova finché funziona. Leggere è libero; **prima di modificare un file o lanciare un comando ti chiede
conferma** mostrando la modifica in verde/rosso. "Consenti sempre in questa chat" evita di chiedere ogni volta,
**↺ Annulla** rimette un file com'era. Fuori dalla cartella non può toccare nulla.
Nei comandi, \`python\`, \`python3\` e \`pip\` sono quelli dell'**Interprete Python** scelto in Impostazioni → Strumenti (per esempio un ambiente micromamba).`,
    ex: [{ p: "Guarda il progetto in questa cartella e dimmi in 5 righe cosa fa e come si avvia.", on: ["agent-toggle"] },
      { p: "Crea un file prova.cpp che stampa i numeri primi fino a 100, compilalo ed eseguilo.", on: ["agent-toggle"] }] },

  { id: "memory", icon: "🧠", title: "Memoria", text: `
Il modello ricorda fatti stabili su di te in tutte le chat (corso di studi, preferenze, progetti). Puoi dirgli "ricorda
che…", oppure gestirli in **Impostazioni → Memoria**.`,
    ex: [{ p: "Ricorda che studio Ingegneria e preferisco spiegazioni con esempi numerici." }] },

  { id: "msg", icon: "⇄", title: "Sotto ogni messaggio", text: `
- **Copia**, **Rigenera** (nuova risposta), **⇄ Confronta** (la stessa domanda a un altro modello, affiancata).
- **🔊 Leggi** legge la risposta ad alta voce (Piper, voce naturale, oppure espeak): voce e velocità in Impostazioni → Voce → *Voce che legge*.
- Sui tuoi messaggi: **Modifica** e rimanda.`, ex: [] },

  { id: "voice", icon: "🎤", title: "Dettatura", text: `
🎤 accanto alla casella (o **Ctrl+M**): parli, clic di nuovo, e il testo viene scritto, in italiano o inglese
(Whisper large-v3-turbo, sul PC, circa 2 s). Esc annulla.`, ex: [] },

  { id: "conv", icon: "🎙", title: "Conversazione a voce", text: `
**＋ → 🎙** (o **Ctrl+Maiusc+M**) e parli senza toccare nulla: l'app capisce da sola quando hai finito, il modello risponde
**a voce** (Piper, voce naturale) mentre scrive, poi ti riascolta. Puoi **interromperla parlando**. In questa
modalità il modello risponde breve e parlato; la chat resta scritta come sempre. **■ Termina** nella barra blu.
Consiglio: con le casse alte usa le cuffie, così la sua voce non viene scambiata per la tua.
La voce si sceglie in Impostazioni → Voce → *Voce che legge* (Paola, Riccardo, voci inglesi; si scaricano lì).`,
    ex: [{ p: "Facciamo un ripasso a voce di termodinamica: fammi una domanda alla volta e correggimi." }] },

  { id: "models", icon: "⬇", title: "Modelli e motore", text: `
Nel menu dei modelli, **⚙ Gestisci modelli…**: vedi i modelli installati (spazio, quale è in memoria video),
li elimini, liberi la memoria video, e con **Rinomina** gli dai un nome tuo (è quello che vedi nella barra della chat;
il nome vero resta collegato, e lasciando vuoto si torna a quello). **Trova e scarica** cerca tra tutti i modelli aperti, nella libreria di Ollama
e su **Hugging Face** (GGUF): apri un risultato e vedi le versioni con peso e memoria che serve. 🟢 sta tutto nella
scheda video, 🟡 in parte sul processore (più lento), 🔴 troppo grande. La versione **consigliata** è la migliore che
sta nella tua scheda; **Scarica** con un clic, con barra di avanzamento. Anche i modelli di Hugging Face divisi in più file
(che Ollama da solo non sa scaricare) vengono scaricati pezzo per pezzo e importati in automatico. **Rendi indipendente da Alpaca** copia il motore e sposta i modelli nella cartella dell'app:
poi Alpaca si può disinstallare. **Controlla aggiornamenti** scarica l'ultima versione di Ollama da GitHub.

**Altri motori:** se usi già **LM Studio**, **llama.cpp server**, **Jan** o **vLLM**, scegli il programma in
**Impostazioni → Modello → Motore** (l'indirizzo si compila da solo). Avvialo e caricaci un modello prima; i modelli si
gestiscono lì, e «Contesto» va messo uguale a quello del server. Tutto il resto (strumenti, documenti, immagini) funziona uguale.`, ex: [] },

  { id: "files", icon: "📎", title: "Allegati", text: `
**＋ → 📎**, trascina o incolla: **immagini** (il modello le guarda), **PDF** (testo, o pagine come immagini se è scansionato),
**dati** (CSV, Excel, ODS, JSON: restano sul PC e il modello li apre con Python), **Word e PowerPoint** (testo per il modello,
file modificabile), file di testo e codice. 🖥 allega una cattura dello schermo.`, ex: [] },

  { id: "chats", icon: "🗂", title: "Chat, categorie ed esportazione", text: `
Nella barra laterale: cerca nelle chat, **＋ Nuova categoria**, trascina una chat in una categoria o usa 📁. 🗑 manda
una chat nel cestino (e ti chiede se togliere anche gli allegati che usava solo lei). **⤓ Esporta** in alto salva la chat
in Markdown o PDF, con formule e immagini.

**⚙ Impostazioni → App e dati → 🗂 Dati…** spiega la cartella dei dati: quanto occupa ogni parte, quale chat usa ogni allegato, e
quelli che non usa più nessuna chat, da mettere nel cestino con un clic. All'apertura Studiolo controlla se c'è una versione nuova su GitHub: **Aggiorna** la scarica e riapre l'app aggiornata, ✕ chiude
l'avviso (il controllo si spegne in **⚙ Impostazioni → App e dati → Aggiornamenti**). **⚙ Impostazioni → App e dati → Disinstalla…** toglie Studiolo dal PC:
scegli tu se cancellare anche chat, modelli scaricati e motore. Nella cartella i nomi sono leggibili: le chat
sono «2026-12-12 Titolo [codice].json», gli allegati «2026-12-12 relazione.pdf/».`, ex: [] },

  { id: "keys", icon: "⌨", title: "Scorciatoie e zoom", text: `
| Tasti | Effetto |
|---|---|
| Invio / Maiusc+Invio | invia / a capo |
| Ctrl+N | nuova chat |
| Ctrl+M | dettatura |
| Ctrl+Maiusc+M | conversazione a voce |
| Esc | ferma la risposta |
| Ctrl + rotellina, Ctrl + +/− | ingrandisce solo la chat |
| Ctrl+0 | zoom al 100% |`, ex: [] },

  { id: "bigdoc", icon: "📄", title: "PDF grandi e più paper insieme", text: `
Allega pure un PDF o un file di testo più grande della memoria del modello (un libro, un manuale, una tesi): l'app se ne accorge
subito (sul chip compare «N pag. · a parti») e, quando invii la domanda, il modello lo **legge a parti**: un assistente nuovo
per ogni gruppo di pagine prende appunti su cosa contiene e su cosa serve per la tua domanda, poi il modello risponde
**citando le pagine**. Nel riquadro 📄 vedi le parti avanzare.

Gli appunti restano come **mappa del documento**: alle domande successive il modello non rilegge tutto, cerca nel documento
e rilegge solo le pagine che servono. Un manuale di 314 pagine si legge in circa 8 minuti; poi le risposte sono normali.

**Più paper insieme (📚):** allega più PDF nello stesso messaggio. Se insieme non stanno nella memoria, ogni documento lo
legge un assistente a parte e compila una **scheda** uguale per tutti (metodo, dati, risultati con i numeri, limiti, con le
pagine); poi il modello li **classifica** in categorie, fa una **tabella di confronto** e segna dove concordano o sono in
contrasto. Chiedi anche un **report**: viene scritto a sezioni con le citazioni e controllato alla fine.`,
    ex: [] },

  { id: "docask", icon: "🎯", title: "Domande sui documenti: risposte affidabili", text: `
Il modello riporta quasi sempre bene i **numeri e i fatti di un singolo documento**: vengono dalle schede e dalle pagine che
rilegge. Gli errori stanno soprattutto nelle **generalizzazioni tra più documenti** («entrambi», «tutti», «nessuno»,
«a differenza degli altri»): lì può collegare cose che i testi non dicono. Qualche abitudine li evita quasi tutti.

- **Chiedi la prova:** «cita la frase esatta e la pagina». Una frase senza pagina vale meno.
- **Documento per documento:** chiedi come lo fa *ciascuno* e fai tu il confronto, invece di «cosa hanno in comune?».
- **Una domanda per volta:** cinque richieste insieme producono un testo lungo dove gli errori si nascondono.
- **💡 Ragiona** acceso per i confronti: è più lento ma collega meglio.
- **Controlla le pagine:** aprile nel pannello 📄 accanto alla chat, bastano pochi secondi.
- **Chiedi la verifica:** dopo la risposta, il pulsante **✓ Verifica la risposta** (sopra la casella) le fa ricontrollare
  le frasi che parlano di più documenti.

Quando alleghi dei documenti, sopra la casella compaiono domande di esempio scritte così: cliccane una e cambiala.`,
    ex: [{ p: "Per ogni documento: metodo, dati e risultato principale con i numeri e la pagina. Poi una tabella di confronto." },
      { p: "Su cosa concordano e su cosa divergono? Per ogni punto cita la frase esatta di ciascun documento con la pagina; se un documento non ne parla, scrivilo." },
      { p: "Controlla la tua ultima risposta: per ogni frase che parla di più documenti (entrambi, tutti, nessuno, a differenza di) cita il passaggio esatto di ciascuno con la pagina. Correggi o togli quello che non trovi." }] },

  { id: "plan", icon: "📋", title: "Compiti impegnativi (piano)", text: `
Con **📋 Piano** acceso (nel menu ＋), quando chiedi un lavoro con più parti (uno studio, una relazione, un progetto di
codice, un'analisi in più fasi) il modello prima **scrive un piano** di 2-8 passi, poi **svolge ogni passo con un assistente
nuovo** che ha il contesto pulito, gli stessi strumenti e istruzioni dettagliate (più i risultati dei passi prima), e alla
fine ti scrive **la risposta completa**. Tutto in automatico: nel riquadro vedi i passi avanzare (○ da fare, ✱ in corso,
✓ fatto) e aprendo un passo leggi cosa ha fatto. ■ ferma tutto. Le domande semplici ricevono la solita risposta diretta.

**Testi lunghi (report, relazioni, tesine):** ogni passo scrive una sezione; poi un **revisore** legge tutto e cerca
contraddizioni, ripetizioni, termini o simboli diversi tra le sezioni, salti e richieste mancanti; le sezioni con problemi
vengono corrette e il documento viene montato e mostrato intero.`,
    ex: [{ p: "Fammi uno studio completo sul pendolo semplice smorzato: (1) equazione del moto e soluzione per piccole oscillazioni, (2) periodo e tempo di dimezzamento con Python per L=1.2 m e b=0.15 1/s, (3) confronto tra lineare e non lineare per 60 gradi, (4) conclusioni.", on: ["plan-toggle", "tools-toggle"] }] },

  { id: "compact", icon: "📝", title: "Memoria della chat e compattazione", text: `
La barretta in alto a destra mostra quanta **memoria della chat** (contesto) è usata. Quando passa l'**80%**, appena
finisce la risposta in corso (anche un lungo lavoro dell'agente: mai a metà), il modello **compatta**: i messaggi vecchi
in mezzo diventano un riassunto di lavoro (obiettivo, dati, decisioni, codice, formule, stato, tue preferenze), mentre
la tua **richiesta iniziale** e gli **ultimi messaggi** restano interi. **In chat vedi tutto come prima**: una riga "📝 Conversazione compattata qui" segna il punto, e cliccandola
leggi il riassunto o lo annulli. Clic sulla barretta = **compatta ora**. Se scrivi mentre compatta, il messaggio parte da solo
appena ha finito (10-30 secondi).

**Risposte interrotte perché troppo lunghe:** una risposta (ragionamento compreso, e ogni passo di Piano o Agente) si ferma a 12.288 token.
In Impostazioni → Strumenti → 💬 Risposte alza la **lunghezza massima**, per esempio a 30.000, e tieni il **Contesto** più grande di
risposta + domanda (per esempio 65.536). Su gemma4:26b ogni 10.000 token di contesto costano circa 0,2 GB.`, ex: [] },

  { id: "share", icon: "⤴", title: "Condividere l'app", text: `
Impostazioni → App e dati → Condividi l'app: **⧉ Copia link** copia l'indirizzo di Studiolo su GitHub, **🔗 Apri** lo apre nel browser.
Lì chi lo riceve trova le versioni pronte per Windows e macOS, \`installa.sh\` per Linux e le istruzioni. Le tue chat,
i ricordi, le impostazioni e le chiavi restano sul tuo PC.`, ex: [] },

  { id: "vscode", icon: "⌨", title: "Studiolo dentro VS Code", text: `
Studiolo può stare anche dentro **VS Code**, come un assistente di programmazione: stessa chat, stesse impostazioni.
Si installa con un clic: **⚙ Impostazioni → App e dati → Studiolo in VS Code → ＋ Aggiungi a VS Code** (trova da solo VS Code o VSCodium, anche in Flatpak); **Togli da VS Code** la rimuove.
- **Ctrl+Alt+J** (o il pulsante sopra il file, o "Studiolo" nella barra di stato) apre Studiolo in una **scheda dell'editor** accanto al file: la trascini a destra, a sinistra o in un'altra finestra, come Claude Code. *Studiolo: Apri in una scheda nuova* ne apre un'altra.
- Niente elenco di tutte le chat: **🕘** in alto mostra le chat della cartella aperta (con la spunta anche le altre), **＋** ne apre una nuova. Dopo un riavvio di VS Code le schede tornano sulla loro chat.
- **Il modello vede il file aperto**, come Claude Code: sotto la casella **⧉ file:righe** dice cosa vede (la selezione, o le righe sullo schermo). Un clic lo esclude dalla domanda. Tasto destro sul codice → *Chiedi a Studiolo della selezione* lo copia nella casella.
- Il **pallino** accanto al modello: verde = in memoria, vuoto = si carica alla prima domanda, rosso = motore spento. **Cliccalo** per avviare o fermare il motore e per caricare o togliere il modello: caricato a mano resta in memoria finché non lo togli. Guida, esporta e impostazioni sono in **⋯** in alto a destra.
- In una scheda stretta gli interruttori stanno in **🧰** in alto; schermo, PDF, ricerca e conversazione a voce in **＋** sotto la casella.
- Le chat nuove partono sulla **cartella aperta in VS Code**: accendi 🤖 Agente e il modello lavora sui file del progetto (con la tua conferma).
- I file di testo che apri da Studiolo si aprono nell'editor. Solo l'esportazione in PDF va fatta dall'app.`, ex: [] },

  { id: "settings", icon: "⚙", title: "Impostazioni", text: `
Prompt di sistema, temperatura, lunghezza del contesto, cartelle degli appunti, voce che legge, lingua della
dettatura, chiave per la ricerca web, timeout del codice, indirizzo del motore.`, ex: [] },
];
