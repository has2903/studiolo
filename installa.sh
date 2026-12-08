#!/usr/bin/env bash
# Installa Studiolo su questo PC (Linux x86_64: Fedora, oppure Ubuntu/Debian recenti).
# Uso: dalla cartella estratta, ./installa.sh
# Fa tutto da solo e chiede conferma solo per i passi lunghi. Si può rilanciare: salta quello che c'è già.
set -euo pipefail

APP="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME_APP="$HOME/.local/share/studiolo"
if [[ -d "$HOME/.local/share/chat-locale" && ! -d "$HOME_APP" ]]; then HOME_APP="$HOME/.local/share/chat-locale"; fi   # nome vecchio dell'app
ENGINE="$HOME_APP/ollama"
MODELS="$HOME_APP/models"
MAMBA_ROOT="$HOME/micromamba"
VOICE_ENV="$MAMBA_ROOT/envs/studiolo-voice"
if [[ -x "$MAMBA_ROOT/envs/chatlocale-voice/bin/python" && ! -d "$VOICE_ENV" ]]; then VOICE_ENV="$MAMBA_ROOT/envs/chatlocale-voice"; fi
PORT=11435

b() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
ok() { printf '   \033[32m✓\033[0m %s\n' "$*"; }
ask() { local r; read -r -p "   $1 [S/n] " r; [[ -z "$r" || "$r" =~ ^[sSyY] ]]; }

[[ "$(uname -m)" == "x86_64" ]] || { echo "Serve un PC x86_64 (Intel/AMD)."; exit 1; }

b "1. Pacchetti di sistema (finestra, PDF, voce, isolamento del codice)"
if command -v dnf >/dev/null; then
  sudo dnf install -y python3-gobject gtk4 libadwaita webkitgtk6.0 poppler-utils bubblewrap espeak-ng \
    tesseract tesseract-langpack-ita pipewire-utils curl tar zstd bzip2 gcc-c++ python3-numpy python3-matplotlib
elif command -v apt-get >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-webkit-6.0 poppler-utils bubblewrap \
    espeak-ng tesseract-ocr tesseract-ocr-ita pipewire-bin curl tar zstd bzip2 g++ python3-numpy python3-matplotlib
else
  echo "   Distribuzione non riconosciuta: installa a mano i pacchetti elencati in README.it.md (parte 5)."
fi
ok "pacchetti"

b "2. Motore dei modelli (Ollama) in $ENGINE"
if [[ -x "$ENGINE/bin/ollama" ]]; then
  ok "c'è già ($("$ENGINE/bin/ollama" --version 2>/dev/null | tail -1))"
else
  echo "   Scarico l'ultima versione ufficiale da GitHub (circa 2 GB, con il supporto per le schede NVIDIA)…"
  mkdir -p "$ENGINE"
  curl -fL --progress-bar https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tar.zst \
    | tar --zstd -x -C "$ENGINE"
  ok "motore installato"
fi
mkdir -p "$MODELS"

b "3. Voce: trascrizione (Whisper) e voce naturale (Piper)"
if [[ -x "$VOICE_ENV/bin/python" ]]; then
  ok "c'è già"
elif ask "Installo la voce? (circa 650 MB; senza, la lettura usa espeak e la dettatura non c'è)"; then
  MM="$(command -v micromamba || true)"
  if [[ -z "$MM" ]]; then
    mkdir -p "$HOME/.local/bin"
    curl -fLs https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C "$HOME/.local" bin/micromamba
    MM="$HOME/.local/bin/micromamba"
  fi
  "$MM" create -y -r "$MAMBA_ROOT" -n studiolo-voice -c conda-forge python=3.12
  "$VOICE_ENV/bin/pip" install --no-cache-dir faster-whisper piper-tts
  ok "voce installata (il modello Whisper, 1,6 GB, si scarica al primo uso; le voci da Impostazioni)"
fi

b "4. Modello di chat adatto a questa scheda video"
VRAM=0
if command -v nvidia-smi >/dev/null; then
  VRAM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ' || echo 0)
fi
VRAM=${VRAM:-0}
if (( VRAM >= 11000 )); then MODEL="gemma4:26b"; WHY="scheda da $((VRAM/1024)) GB: il migliore"
elif (( VRAM >= 7500 )); then MODEL="gemma4:e4b"; WHY="scheda da $((VRAM/1024)) GB: sta tutto nella scheda"
else MODEL="gemma4:e2b"; WHY="scheda piccola o assente: il più leggero (sarà lento sul processore)"; fi
echo "   Consigliato: $MODEL ($WHY)"
mkdir -p "$APP/data"
if [[ ! -f "$APP/data/settings.json" ]]; then
  printf '{\n "model": "%s"\n}\n' "$MODEL" > "$APP/data/settings.json"
fi
if ask "Scarico adesso $MODEL e il modello per la ricerca negli appunti (embeddinggemma)?"; then
  started=""
  if ! curl -fs "http://127.0.0.1:$PORT/api/version" >/dev/null; then
    OLLAMA_HOST="127.0.0.1:$PORT" OLLAMA_MODELS="$MODELS" "$ENGINE/bin/ollama" serve >/dev/null 2>&1 &
    started=$!
    for _ in $(seq 40); do curl -fs "http://127.0.0.1:$PORT/api/version" >/dev/null && break; sleep 0.5; done
  fi
  OLLAMA_HOST="127.0.0.1:$PORT" "$ENGINE/bin/ollama" pull "$MODEL"
  OLLAMA_HOST="127.0.0.1:$PORT" "$ENGINE/bin/ollama" pull embeddinggemma || true
  [[ -n "$started" ]] && kill "$started" 2>/dev/null || true
  ok "modelli scaricati"
else
  echo "   Va bene: li scarichi dall'app, in ⚙ Gestisci modelli."
fi

b "5. Generazione immagini (facoltativa)"
IMG="$APP/imagegen/models"
if [[ -f "$IMG/z_image_turbo-Q4_K.gguf" && -f "$IMG/ae.safetensors" ]]; then
  ok "c'è già"
elif (( VRAM >= 7500 )) && ask "Scarico i modelli per generare immagini? (circa 6,3 GB, serve una scheda da 8 GB)"; then
  mkdir -p "$IMG"
  HF=https://huggingface.co
  curl -fL --progress-bar -o "$IMG/z_image_turbo-Q4_K.gguf" "$HF/leejet/Z-Image-Turbo-GGUF/resolve/main/z_image_turbo-Q4_K.gguf"
  curl -fL --progress-bar -o "$IMG/Qwen3-4B-Instruct-2507-Q4_K_M.gguf" "$HF/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
  curl -fL --progress-bar -o "$IMG/ae.safetensors" "$HF/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors"
  ok "modelli per le immagini scaricati"
else
  echo "   Saltata: l'interruttore Immagini resterà grigio."
fi
if [[ -f "$IMG/ae.safetensors" && ! -x "$APP/imagegen/bin/sd-cli" ]]; then
  echo "   Scarico il programma che genera le immagini (stable-diffusion.cpp per Vulkan, circa 50 MB)…"
  URL=$(curl -fsSL https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/latest \
    | python3 -c "import json,sys; print(next(a['browser_download_url'] for a in json.load(sys.stdin)['assets'] if 'Linux' in a['name'] and a['name'].endswith('-vulkan.zip')))")
  TMPZ=$(mktemp --suffix=.zip)
  curl -fL --progress-bar -o "$TMPZ" "$URL"
  mkdir -p "$APP/imagegen/bin"
  python3 -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$TMPZ" "$APP/imagegen/bin"
  rm -f "$TMPZ"
  chmod +x "$APP/imagegen/bin/sd-cli" "$APP/imagegen/bin/sd-server"
  ok "programma per le immagini installato"
fi

b "6. Lanciatore nel menu delle applicazioni"
mkdir -p "$HOME/.local/share/applications"
DESK="$APP/io.github.has2903.Studiolo.desktop"; [[ -f "$DESK" ]] || DESK="$APP/extra/io.github.has2903.Studiolo.desktop.in"
sed -e "s|^Exec=.*|Exec=/usr/bin/python3 $APP/studiolo.py|" -e "s|^Icon=.*|Icon=$APP/icon.svg|" \
  "$DESK" > "$HOME/.local/share/applications/io.github.has2903.Studiolo.desktop"
ok "\"Studiolo\" è nel menu"

b "Fatto!"
echo "   Apri Studiolo dal menu (oppure: python3 $APP/studiolo.py)."
echo "   Dentro l'app, 📖 Guida spiega ogni funzione con esempi."
