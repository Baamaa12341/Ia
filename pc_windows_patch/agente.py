import logging
import os
import sys
from pathlib import Path

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import database
import ouvir_local
import voz_local

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
UI_DIR = BASE_DIR / "ui"
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "agente.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("agente")

LLM_API_URL = os.getenv("LLM_API_URL", "http://127.0.0.1:8080/v1/chat/completions")
LLM_MODEL = os.getenv("LLM_MODEL", "local-model")
SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "Você é um assistente local rápido, direto e útil que responde em português do Brasil.",
)

database.inicializar_banco()

app = FastAPI(title="Agente Local", version="2.1")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    mensagem: str
    falar_no_pc: bool = False
    velocidade: float = 1.0
    mistura: dict[str, float] | None = None


class TTSRequest(BaseModel):
    texto: str
    velocidade: float = 1.0
    mistura: dict[str, float] | None = None


class ImportarMemoriasRequest(BaseModel):
    memorias: list[dict]


@app.get("/api/status")
async def status():
    return {
        "online": True,
        "python": sys.version.split()[0],
        "voz_disponivel": voz_local.modelos_voz_disponiveis(),
        "llm_url": LLM_API_URL,
    }


@app.get("/api/historico")
async def historico():
    return {"mensagens": database.listar_mensagens(40)}


@app.delete("/api/historico")
async def apagar_historico():
    database.limpar_historico()
    return {"ok": True}


@app.post("/api/importar_memorias")
async def importar_memorias(req: ImportarMemoriasRequest):
    inseridas = database.importar_memorias_android(req.memorias)
    log.info("Sincronizacao USB: %d memorias importadas do Android.", inseridas)
    return {"ok": True, "importadas": inseridas}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    texto_usuario = req.mensagem.strip()
    if not texto_usuario:
        raise HTTPException(status_code=400, detail="Mensagem vazia.")

    database.salvar_mensagem("user", texto_usuario, origem="windows")
    hist = database.listar_mensagens(20)

    mensagens_llm = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in hist:
        mensagens_llm.append({"role": item["papel"], "content": item["conteudo"]})

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                LLM_API_URL,
                json={
                    "model": LLM_MODEL,
                    "messages": mensagens_llm,
                    "temperature": 0.7,
                },
            )
            resp.raise_for_status()
            dados = resp.json()
            resposta = dados["choices"][0]["message"]["content"].strip()
    except Exception as e:
        log.error("Erro ao consultar llama-server em %s: %s", LLM_API_URL, e)
        raise HTTPException(
            status_code=502,
            detail=f"Não foi possível conectar ao llama-server ({LLM_API_URL}). Verifique se ele está aberto.",
        )

    database.salvar_mensagem("assistant", resposta, origem="windows")

    if req.falar_no_pc and voz_local.modelos_voz_disponiveis():
        voz_local.reprodutor_nativo.falar_async(
            resposta,
            {"velocidade": req.velocidade, "mistura": req.mistura or {"pf_dora": 1.0}},
        )

    return {"resposta": resposta}


@app.post("/api/tts")
async def tts(req: TTSRequest):
    if not voz_local.modelos_voz_disponiveis():
        raise HTTPException(status_code=404, detail="Arquivos do Kokoro ausentes em modelos_voz.")
    wav_bytes = voz_local.sintetizar_wav(
        req.texto,
        {"velocidade": req.velocidade, "mistura": req.mistura or {"pf_dora": 1.0}},
    )
    return Response(content=wav_bytes, media_type="audio/wav")


@app.post("/api/stt")
async def stt(audio: UploadFile = File(...)):
    dados = await audio.read()
    sufixo = Path(audio.filename or "audio.webm").suffix or ".webm"
    texto = ouvir_local.transcrever_audio(dados, sufixo=sufixo)
    return {"texto": texto}


if UI_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(UI_DIR)), name="static")


@app.get("/")
async def index():
    index_file = UI_DIR / "index.html"
    if not index_file.exists():
        return {"mensagem": "Interface não encontrada na pasta ui/."}
    return FileResponse(str(index_file))
