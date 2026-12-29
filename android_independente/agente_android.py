import os
import sqlite3
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "memorias_android.db"
LLM_ANDROID_URL = os.getenv("LLM_ANDROID_URL", "http://127.0.0.1:8081/v1/chat/completions")
WINDOWS_SYNC_URL = os.getenv("WINDOWS_SYNC_URL", "http://127.0.0.1:8000/api/importar_memorias")
SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "Você é uma IA local independente rodando no celular Android. Responda em português do Brasil.",
)

app = FastAPI(title="Agente Android Independente", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                papel TEXT NOT NULL,
                conteudo TEXT NOT NULL,
                criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
                sincronizado INTEGER DEFAULT 0
            )
            """
        )
        conn.commit()


init_db()


class ChatReq(BaseModel):
    mensagem: str


@app.get("/api/status")
async def status():
    with _conn() as conn:
        pendentes = conn.execute(
            "SELECT COUNT(*) AS total FROM memorias WHERE sincronizado = 0"
        ).fetchone()["total"]
    return {
        "online": True,
        "modo": "android-independente",
        "memorias_pendentes": pendentes,
    }


@app.get("/api/historico")
async def historico():
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, papel, conteudo, criado_em, sincronizado FROM memorias ORDER BY id DESC LIMIT 40"
        ).fetchall()
    return {"mensagens": [dict(r) for r in reversed(rows)]}


@app.post("/api/chat")
async def chat(req: ChatReq):
    msg = req.mensagem.strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Mensagem vazia.")

    with _conn() as conn:
        conn.execute("INSERT INTO memorias (papel, conteudo, sincronizado) VALUES (?, ?, 0)", ("user", msg))
        conn.commit()
        rows = conn.execute(
            "SELECT papel, conteudo FROM memorias ORDER BY id DESC LIMIT 16"
        ).fetchall()

    mensagens_llm = [{"role": "system", "content": SYSTEM_PROMPT}]
    for r in reversed(rows):
        mensagens_llm.append({"role": r["papel"], "content": r["conteudo"]})

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            r = await client.post(
                LLM_ANDROID_URL,
                json={"model": "local-android", "messages": mensagens_llm, "temperature": 0.7},
            )
            r.raise_for_status()
            resp = r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Cérebro local do celular (porta 8081) indisponível: {e}",
        )

    with _conn() as conn:
        conn.execute("INSERT INTO memorias (papel, conteudo, sincronizado) VALUES (?, ?, 0)", ("assistant", resp))
        conn.commit()

    return {"resposta": resp}


@app.post("/api/sincronizar_usb")
async def sincronizar_usb():
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, papel, conteudo, criado_em FROM memorias WHERE sincronizado = 0 ORDER BY id ASC"
        ).fetchall()

    if not rows:
        return {"ok": True, "enviadas": 0, "mensagem": "Nenhuma memória nova para enviar."}

    pacote = [dict(r) for r in rows]
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(WINDOWS_SYNC_URL, json={"memorias": pacote})
            r.raise_for_status()
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"PC não encontrado via USB. Conecte o cabo e rode sincronizar_usb.bat no Windows. ({e})",
        )

    ids = [m["id"] for m in pacote]
    with _conn() as conn:
        conn.executemany("UPDATE memorias SET sincronizado = 1 WHERE id = ?", [(i,) for i in ids])
        conn.commit()

    return {"ok": True, "enviadas": len(ids), "mensagem": f"{len(ids)} memórias enviadas para o Windows!"}


@app.get("/")
async def home():
    html = BASE_DIR / "agente_android.html"
    if html.exists():
        return FileResponse(str(html))
    return {"status": "Agente Android Independente ativo"}
