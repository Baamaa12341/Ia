#!/data/data/com.termux/files/usr/bin/bash
set -e
echo "====================================================="
echo " INSTALANDO IA INDEPENDENTE NO ANDROID (TERMUX)"
echo "====================================================="

pkg update -y
pkg install -y python git cmake clang make wget

echo "[1/3] Instalando bibliotecas Python..."
pip install --upgrade pip
pip install fastapi uvicorn httpx pydantic

echo "[2/3] Compilando llama.cpp nativo para o celular..."
if [ ! -d "$HOME/llama.cpp" ]; then
    git clone --depth 1 https://github.com/ggml-org/llama.cpp "$HOME/llama.cpp"
fi
cd "$HOME/llama.cpp"
cmake -B build -DLLAMA_CURL=OFF
cmake --build build --config Release --target llama-server -j$(nproc)

echo "[3/3] Criando pasta de modelos..."
mkdir -p "$HOME/modelos_android"
echo ""
echo "====================================================="
echo " INSTALACAO CONCLUIDA!"
echo " Coloque um modelo .gguf leve (ex: 1.5B a 3B Q4_K_M)"
echo " em $HOME/modelos_android/modelo.gguf"
echo " e rode: bash 2_iniciar_ia_android.sh"
echo "====================================================="
