#!/data/data/com.termux/files/usr/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
MODELO="${1:-$HOME/modelos_android/modelo.gguf}"
LLAMA_BIN="$HOME/llama.cpp/build/bin/llama-server"

if [ ! -f "$MODELO" ]; then
    echo "[ERRO] Modelo nao encontrado em: $MODELO"
    echo "Coloque seu arquivo .gguf em $HOME/modelos_android/modelo.gguf"
    exit 1
fi

echo "Iniciando cerebro local do celular (porta 8081)..."
"$LLAMA_BIN" -m "$MODELO" --host 127.0.0.1 --port 8081 -c 2048 -t $(nproc) > "$DIR/llama_android.log" 2>&1 &
LLAMA_PID=$!
trap "kill $LLAMA_PID 2>/dev/null || true" EXIT

sleep 3
echo "Iniciando Agente Android independente (porta 8001)..."
cd "$DIR"
uvicorn agente_android:app --host 127.0.0.1 --port 8001
