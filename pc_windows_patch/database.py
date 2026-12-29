import sqlite3
from pathlib import Path
import sys

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
DB_PATH = BASE_DIR / "agente.db"


def _conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_banco() -> None:
    with _conectar() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mensagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                papel TEXT NOT NULL,
                conteudo TEXT NOT NULL,
                origem TEXT DEFAULT 'windows',
                id_externo TEXT UNIQUE,
                criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Garante compatibilidade com bancos ja existentes
        colunas = {r["name"] for r in conn.execute("PRAGMA table_info(mensagens)").fetchall()}
        if "origem" not in colunas:
            conn.execute("ALTER TABLE mensagens ADD COLUMN origem TEXT DEFAULT 'windows'")
        if "id_externo" not in colunas:
            conn.execute("ALTER TABLE mensagens ADD COLUMN id_externo TEXT")
        conn.commit()


def salvar_mensagem(papel: str, conteudo: str, origem: str = "windows") -> None:
    with _conectar() as conn:
        conn.execute(
            "INSERT INTO mensagens (papel, conteudo, origem) VALUES (?, ?, ?)",
            (papel, conteudo, origem),
        )
        conn.commit()


def importar_memorias_android(memorias: list[dict]) -> int:
    inseridas = 0
    with _conectar() as conn:
        for m in memorias:
            ext_id = f"android:{m.get('id')}:{m.get('criado_em', '')}"
            existe = conn.execute(
                "SELECT 1 FROM mensagens WHERE id_externo = ?", (ext_id,)
            ).fetchone()
            if existe:
                continue
            conn.execute(
                "INSERT INTO mensagens (papel, conteudo, origem, id_externo, criado_em) VALUES (?, ?, 'android', ?, ?)",
                (
                    str(m.get("papel", "user")),
                    str(m.get("conteudo", "")),
                    ext_id,
                    m.get("criado_em"),
                ),
            )
            inseridas += 1
        conn.commit()
    return inseridas


def listar_mensagens(limite: int = 30) -> list[dict]:
    with _conectar() as conn:
        rows = conn.execute(
            "SELECT papel, conteudo, origem, criado_em FROM mensagens ORDER BY id DESC LIMIT ?",
            (limite,),
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


def limpar_historico() -> None:
    with _conectar() as conn:
        conn.execute("DELETE FROM mensagens")
        conn.commit()
