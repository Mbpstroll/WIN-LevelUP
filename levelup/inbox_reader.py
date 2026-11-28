"""Leitor de recados do Bardo UP.

O Bardo UP deixa um arquivo .json numa pasta de recados a cada texto finalizado.
O Level UP lê essa pasta ao abrir e a cada minuto: cada recado vira XP na skill
Mente (ou Inglês, nos bancos antigos) (uma vez só, mesmo se o Level UP cair no meio) e o arquivo é apagado.
Recado estragado não é aplicado nem apagado: vai pra subpasta erros/.

Versão Windows: o Bardo UP é um app pessoal do autor e não existe aqui, então a
leitura fica desligada. Ela só liga se a variável LEVELUP_INBOX apontar pra uma
pasta (é o que os testes fazem).
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

VERSION = 1


def inbox_dir() -> Path | None:
    """Pasta de recados. Sem LEVELUP_INBOX, a leitura fica desligada (None)."""
    custom = os.environ.get("LEVELUP_INBOX")
    if custom:
        return Path(custom).expanduser()
    return None


def _valid(data) -> bool:
    if not isinstance(data, dict) or data.get("version") != VERSION:
        return False
    try:
        checks = [
            isinstance(data["id"], str) and data["id"].strip() != "",
            isinstance(data["title"], str),
            isinstance(data["level"], str),
            data["mode"] in ("visivel", "escondido"),
            isinstance(data["minutes"], (int, float)) and not isinstance(data["minutes"], bool),
            isinstance(data["times_finished"], int) and not isinstance(data["times_finished"], bool),
        ]
        datetime.fromisoformat(data["created_at"])
    except (KeyError, TypeError, ValueError):
        return False
    return all(checks)


def _set_aside(path: Path) -> None:
    errors = path.parent / "erros"
    errors.mkdir(exist_ok=True)
    target = errors / path.name
    n = 1
    while target.exists():
        target = errors / f"{path.stem}-{n}{path.suffix}"
        n += 1
    shutil.move(str(path), str(target))


def process_inbox(db, inbox: Path | None = None) -> list[dict]:
    """Aplica os recados da pasta. Devolve o que foi aplicado agora (um item por recado)."""
    folder = Path(inbox) if inbox else inbox_dir()
    if folder is None or not folder.is_dir():
        return []
    files = sorted(folder.glob("*.json"))  # .tmp = o Bardo UP ainda está escrevendo
    if not files or db.english_skill_id() is None:
        return []  # sem a skill Mente (ou Inglês), os recados esperam

    good = []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            _set_aside(path)
            continue
        if not _valid(data):
            _set_aside(path)
            continue
        good.append((data["created_at"], path, data))

    applied = []
    for _when, path, data in sorted(good, key=lambda item: item[0]):
        event = db.apply_listening(data)  # mesma transação: XP, ouro e "já aplicado"
        if event is not None:
            applied.append(event)
        path.unlink(missing_ok=True)  # só depois de gravado
    return applied
