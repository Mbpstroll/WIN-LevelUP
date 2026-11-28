"""Camada de dados em SQLite.

O XP nunca é guardado como total: cada registro de missão vira uma linha
em `xp_events` (XP do nível geral) e o XP de cada skill envolvida fica em
`xp_event_skills`. Totais e níveis são sempre calculados a partir do
histórico, então dá pra mudar a curva de XP sem perder nada.
"""

import os
import sqlite3
import sys
from datetime import datetime, timedelta, date
from pathlib import Path

import math
import random

from . import achievements as ach
from . import bosses as bossrules
from . import village_data as vdata
from . import xp as xprules

SCHEMA_VERSION = 11

# Tabelas da v1 (mantidas como base; a migração v2 acrescenta o resto)
SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS skills (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    icon        TEXT NOT NULL DEFAULT '⭐',
    color       TEXT NOT NULL DEFAULT '#8b5cf6',
    archived    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    skill_id    INTEGER NOT NULL REFERENCES skills(id),
    difficulty  TEXT NOT NULL DEFAULT 'medium',
    recurrence  TEXT NOT NULL DEFAULT 'daily',
    archived    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS xp_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER REFERENCES tasks(id),
    skill_id    INTEGER NOT NULL REFERENCES skills(id),
    xp          INTEGER NOT NULL,
    title       TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_task ON xp_events(task_id, created_at);
CREATE INDEX IF NOT EXISTS idx_events_skill ON xp_events(skill_id);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

MIGRATION_V2 = """
ALTER TABLE tasks ADD COLUMN target INTEGER NOT NULL DEFAULT 0;
ALTER TABLE tasks ADD COLUMN unit TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS task_extra_skills (
    task_id   INTEGER NOT NULL REFERENCES tasks(id),
    skill_id  INTEGER NOT NULL REFERENCES skills(id),
    PRIMARY KEY (task_id, skill_id)
);

ALTER TABLE xp_events ADD COLUMN amount INTEGER NOT NULL DEFAULT 1;
ALTER TABLE xp_events ADD COLUMN completes INTEGER NOT NULL DEFAULT 1;

CREATE TABLE IF NOT EXISTS xp_event_skills (
    event_id  INTEGER NOT NULL REFERENCES xp_events(id),
    skill_id  INTEGER NOT NULL REFERENCES skills(id),
    xp        INTEGER NOT NULL,
    PRIMARY KEY (event_id, skill_id)
);
CREATE INDEX IF NOT EXISTS idx_event_skills_skill ON xp_event_skills(skill_id);

-- histórico da v1: todo XP de cada evento ia pra skill da missão
INSERT INTO xp_event_skills(event_id, skill_id, xp)
    SELECT id, skill_id, xp FROM xp_events;
"""

MIGRATION_V3 = """
CREATE TABLE IF NOT EXISTS bosses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT NOT NULL,
    name        TEXT NOT NULL,
    icon        TEXT NOT NULL,
    category    TEXT NOT NULL,
    max_hp      INTEGER NOT NULL,
    week        TEXT NOT NULL,          -- segunda-feira da tentativa atual
    attempt     INTEGER NOT NULL DEFAULT 1,
    defeated_at TEXT
);

-- uma linha por semana de batalha encerrada (alimenta o resumo semanal)
CREATE TABLE IF NOT EXISTS boss_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    boss_id   INTEGER NOT NULL REFERENCES bosses(id),
    week      TEXT NOT NULL,
    max_hp    INTEGER NOT NULL,
    damage    INTEGER NOT NULL,
    defeated  INTEGER NOT NULL
);
"""

MIGRATION_V4 = """
ALTER TABLE xp_events ADD COLUMN gold INTEGER NOT NULL DEFAULT 0;
-- ouro retroativo: metade do XP de tudo que já foi feito
UPDATE xp_events SET gold = xp / 2;

CREATE TABLE IF NOT EXISTS village_requests (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL,          -- main | post | side
    key          TEXT NOT NULL,
    chapter      INTEGER NOT NULL DEFAULT 0,
    title        TEXT NOT NULL,
    giver        TEXT NOT NULL,
    story        TEXT NOT NULL,
    change       TEXT NOT NULL DEFAULT '',
    icon         TEXT NOT NULL,
    category     TEXT NOT NULL DEFAULT '',
    size         TEXT NOT NULL DEFAULT '',
    cost         INTEGER NOT NULL,
    created_at   TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS gold_deliveries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id  INTEGER NOT NULL REFERENCES village_requests(id),
    amount      INTEGER NOT NULL,
    created_at  TEXT NOT NULL
);
"""

MIGRATION_V5 = """
CREATE TABLE IF NOT EXISTS achievements (
    key         TEXT PRIMARY KEY,
    tier        INTEGER NOT NULL,
    updated_at  TEXT NOT NULL,
    retro       INTEGER NOT NULL DEFAULT 0   -- 1 = desbloqueada pelo histórico, na instalação
);
"""

def _migration_v6(conn):
    # v6: cores das skills trocadas por tons que combinam com o tema da vila
    for old, new in SKILL_COLOR_MAP.items():
        conn.execute("UPDATE skills SET color = ? WHERE lower(color) = ?", (new, old))


def _migration_v7(conn):
    """v7: guarda quando uma skill ou missão foi excluída.

    Sem essa data o app recalculava o passado como se a coisa excluída nunca tivesse
    existido (resumos antigos e conquistas mudavam). Pra quem já foi excluída antes
    desta versão, a data aproximada é o último registro dela (ou a criação, se nunca
    teve registro).
    """
    for table in ("skills", "tasks"):
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        if "archived_at" not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN archived_at TEXT")
    conn.execute(
        "UPDATE tasks SET archived_at = COALESCE("
        "(SELECT MAX(e.created_at) FROM xp_events e WHERE e.task_id = tasks.id), created_at) "
        "WHERE archived = 1 AND archived_at IS NULL")
    conn.execute(
        "UPDATE skills SET archived_at = COALESCE("
        "(SELECT MAX(e.created_at) FROM xp_event_skills es JOIN xp_events e ON e.id = es.event_id "
        "WHERE es.skill_id = skills.id), created_at) "
        "WHERE archived = 1 AND archived_at IS NULL")


def _migration_v8(conn):
    """v8: diárias podem valer só em alguns dias da semana.

    tasks.weekdays guarda os dias de hoje (bit 0 = segunda ... bit 6 = domingo;
    127 = todos). task_schedule guarda desde quando cada combinação vale, pra que
    mudar os dias não recalcule o passado. Missões que já existem ficam com os 7 dias.
    """
    cols = [r[1] for r in conn.execute("PRAGMA table_info(tasks)")]
    if "weekdays" not in cols:
        conn.execute("ALTER TABLE tasks ADD COLUMN weekdays INTEGER NOT NULL DEFAULT 127")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS task_schedule ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " task_id INTEGER NOT NULL REFERENCES tasks(id),"
        " valid_from TEXT NOT NULL,"
        " weekdays INTEGER NOT NULL)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_task_schedule ON task_schedule(task_id, valid_from)")
    conn.execute(
        "INSERT INTO task_schedule(task_id, valid_from, weekdays) "
        "SELECT id, substr(created_at, 1, 10), weekdays FROM tasks "
        "WHERE id NOT IN (SELECT task_id FROM task_schedule)")


def _migration_v9(conn):
    """v9: capangas, os inimigos diários (segunda a sexta).

    Uma linha por dia útil. defeated_at = derrotado (rende o ouro); fled_at = fugiu
    à meia-noite, e heal guarda quanto da vida que sobrou curou o chefe da semana.
    minions_since marca o dia em que eles começaram, pra não aparecer capanga
    retroativo nos dias de antes desta versão.
    """
    conn.execute(
        "CREATE TABLE IF NOT EXISTS minions ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " day TEXT NOT NULL UNIQUE,"
        " boss_id INTEGER REFERENCES bosses(id),"
        " key TEXT NOT NULL,"
        " name TEXT NOT NULL,"
        " icon TEXT NOT NULL,"
        " max_hp INTEGER NOT NULL,"
        " defeated_at TEXT,"
        " fled_at TEXT,"
        " heal INTEGER NOT NULL DEFAULT 0)")
    conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES('minions_since', ?)",
                 (now().strftime("%Y-%m-%d"),))


# v10: recados do Bardo UP já aplicados (o mesmo recado nunca vira XP duas vezes)
MIGRATION_V10 = """
CREATE TABLE IF NOT EXISTS applied_recados (
    id          TEXT PRIMARY KEY,
    event_id    INTEGER,
    applied_at  TEXT NOT NULL
);
"""


def plain_name(text: str) -> str:
    """Nome sem acento, sem maiúscula e sem espaço nas pontas (pra achar skill pelo nome)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").lower())
                   if unicodedata.category(c) != "Mn").strip()


# v11: as 5 skills do Miguel (lista fechada em 26/11/2026).
# nome antigo (sem acento) -> nome novo, ícone novo. Inglês e Guitarra viram Mente e Criativo
# (o XP delas vai junto); Físico e Filosofia só mudam de nome.
SKILL_RENAMES = [
    ("fisico", "Corpo", "💪"),
    ("ingles", "Mente", "📘"),
    ("filosofia", "Alma", "🕯️"),
    ("guitarra", "Criativo", "🎨"),
]
NEW_SKILLS = [("Programação", "💻", "#4fb0b0")]


def _merge_skill(conn, src: int, dst: int, when: str):
    """Passa tudo da skill src pra dst (XP, missões, histórico) e tira src das telas."""
    # evento que já dava XP pras duas: soma na de destino
    for r in conn.execute(
            "SELECT a.event_id, a.xp FROM xp_event_skills a JOIN xp_event_skills b "
            "ON b.event_id = a.event_id AND b.skill_id = ? WHERE a.skill_id = ?",
            (dst, src)).fetchall():
        conn.execute("UPDATE xp_event_skills SET xp = xp + ? WHERE event_id = ? AND skill_id = ?",
                     (r[1], r[0], dst))
        conn.execute("DELETE FROM xp_event_skills WHERE event_id = ? AND skill_id = ?", (r[0], src))
    conn.execute("UPDATE xp_event_skills SET skill_id = ? WHERE skill_id = ?", (dst, src))
    conn.execute("UPDATE xp_events SET skill_id = ? WHERE skill_id = ?", (dst, src))
    conn.execute("UPDATE tasks SET skill_id = ? WHERE skill_id = ?", (dst, src))
    # skill extra: some se já é a principal ou se já está lá
    conn.execute("DELETE FROM task_extra_skills WHERE skill_id = ? AND (task_id IN "
                 "(SELECT id FROM tasks WHERE skill_id = ?) OR task_id IN "
                 "(SELECT task_id FROM task_extra_skills WHERE skill_id = ?))", (src, dst, dst))
    conn.execute("UPDATE task_extra_skills SET skill_id = ? WHERE skill_id = ?", (dst, src))
    conn.execute("DELETE FROM task_extra_skills WHERE task_id IN "
                 "(SELECT id FROM tasks WHERE skill_id = ?) AND skill_id = ?", (dst, dst))
    conn.execute("UPDATE skills SET archived = 1, archived_at = COALESCE(archived_at, ?) "
                 "WHERE id = ?", (when, src))


def _migration_v11(conn):
    """v11: as 5 skills (Corpo, Mente, Alma, Criativo, Programação).

    Físico vira Corpo, Inglês vira Mente, Filosofia vira Alma e Guitarra vira Criativo,
    com todo o XP, missões e histórico. Se a skill nova já existir, a antiga é somada
    nela. Banco novo (sem skills) não ganha nada aqui: o seed cuida dele.
    """
    rows = conn.execute("SELECT id, name, archived FROM skills ORDER BY id").fetchall()
    if not rows:
        return
    when = now().strftime("%Y-%m-%d %H:%M:%S")

    def active(name):
        for r in conn.execute("SELECT id, name FROM skills WHERE archived = 0 ORDER BY id"):
            if plain_name(r[1]) == plain_name(name):
                return r[0]
        return None

    for old, new, icon in SKILL_RENAMES:
        src = active(old)
        if src is None:
            continue
        dst = active(new)
        if dst is None:
            conn.execute("UPDATE skills SET name = ?, icon = ? WHERE id = ?", (new, icon, src))
        elif dst != src:
            _merge_skill(conn, src, dst, when)
    for name, icon, color in NEW_SKILLS:
        if active(name) is None:
            conn.execute("INSERT INTO skills(name, icon, color, created_at) VALUES(?, ?, ?, ?)",
                         (name, icon, color, when))


def _statements(script: str):
    """Quebra um script SQL em comandos, pra rodar dentro de uma transação."""
    buf = ""
    for part in script.split(";"):
        buf += part + ";"
        if sqlite3.complete_statement(buf):
            code = "\n".join(l for l in buf.splitlines() if not l.strip().startswith("--"))
            if code.strip(" \n\t;"):
                yield buf
            buf = ""


# versão do esquema -> passo que leva o banco até ela
MIGRATIONS = {
    2: MIGRATION_V2,
    3: MIGRATION_V3,
    4: MIGRATION_V4,
    5: MIGRATION_V5,
    6: _migration_v6,
    7: _migration_v7,
    8: _migration_v8,
    9: _migration_v9,
    10: MIGRATION_V10,
    11: _migration_v11,
}

DEFAULT_DAILY_GOLD = 40
SIDE_ACTIVE = 3
SIDE_COOLDOWN = 60   # uma secundária só volta depois de 60 outras concluídas

WEEKDAYS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]

# Banco novo: as 5 skills e as missões iniciais
DEFAULT_SKILLS = [
    ("Corpo", "💪", "#d06a55"),
    ("Mente", "📘", "#5f9fd1"),
    ("Alma", "🕯️", "#9a86c9"),
    ("Criativo", "🎨", "#e0a93a"),
    ("Programação", "💻", "#4fb0b0"),
]

# v6: cores das skills trocadas por tons que combinam com o tema da vila.
# Só troca quem usava exatamente uma cor da paleta antiga.
SKILL_COLOR_MAP = {
    "#ef4444": "#d06a55", "#f97316": "#df8a3e", "#f59e0b": "#e0a93a",
    "#84cc16": "#8fb85a", "#10b981": "#5aa878", "#06b6d4": "#4fb0b0",
    "#3b82f6": "#5f9fd1", "#8b5cf6": "#9a86c9", "#d946ef": "#c27aa6",
    "#ec4899": "#cf7f95",
}
DEFAULT_SKILL_COLOR = "#5f9fd1"

# título, skill principal, dificuldade, frequência, meta, unidade, skills extras
# Versão Windows: missões genéricas pra quem está começando. Cada pessoa edita,
# exclui ou cria as dela pelo formulário (a primeira missão única é justamente essa).
DEFAULT_TASKS = [
    ("Beber 2L de água", "Corpo", "easy", "daily", 0, "", []),
    ("Se exercitar por 30 min", "Corpo", "medium", "daily", 0, "", []),
    ("Dormir antes da meia-noite", "Corpo", "easy", "daily", 0, "", []),
    ("Ler 10 páginas", "Mente", "medium", "daily", 10, "páginas", []),
    ("Aprender algo novo (vídeo, curso ou artigo)", "Mente", "medium", "weekly", 0, "", []),
    ("Ajustar as missões pra sua rotina", "Mente", "easy", "once", 0, "", []),
    ("1h longe de telas", "Alma", "medium", "daily", 0, "", []),
    ("Conversar com alguém querido", "Alma", "easy", "weekly", 0, "", []),
    ("Praticar um hobby criativo por 20 min", "Criativo", "medium", "daily", 0, "", []),
    ("Terminar um pequeno projeto pessoal", "Criativo", "hard", "weekly", 0, "", []),
    ("Estudar programação por 30 min", "Programação", "medium", "daily", 0, "", []),
    ("Construir algo pequeno", "Programação", "hard", "weekly", 0, "", []),
]

# O banco inicial antigo (até a v1.18.0). Os testes automáticos foram escritos em cima
# dele, então continuam usando ele (variável LEVELUP_SEED=legacy, ligada pelos testes).
LEGACY_SKILLS = [
    ("Físico", "💪", "#d06a55"),
    ("Inglês", "📘", "#5f9fd1"),
    ("Guitarra", "🎸", "#e0a93a"),
]
LEGACY_TASKS = [
    ("Treinar 45 minutos", "Físico", "hard", "daily", 0, "", []),
    ("Alongar 10 minutos", "Físico", "easy", "daily", 0, "", []),
    ("Assistir um episódio sem legenda", "Inglês", "medium", "daily", 0, "", []),
    ("Ler em inglês", "Inglês", "medium", "daily", 20, "páginas", []),
    ("Conversar 30 min em inglês", "Inglês", "hard", "weekly", 0, "", []),
    ("Praticar escalas por 20 minutos", "Guitarra", "medium", "daily", 0, "", []),
    ("Tocar e cantar uma música em inglês", "Guitarra", "hard", "weekly", 0, "", ["Inglês"]),
    ("Aprender uma música inteira", "Guitarra", "epic", "once", 0, "", []),
]


def default_db_path() -> Path:
    """Onde fica o save. No Windows: %APPDATA%\\LevelUP\\levelup.db, fora da pasta do
    programa, pra reinstalar ou atualizar nunca apagar o progresso."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.join(Path.home(), "AppData", "Roaming")
        return Path(base) / "LevelUP" / "levelup.db"
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "levelup" / "levelup.db"


def now() -> datetime:
    return datetime.now()


def fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def midnight(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def monday_of(dt: datetime) -> datetime:
    d = midnight(dt)
    return d - timedelta(days=d.weekday())


def period_start(recurrence: str, ref: datetime | None = None) -> datetime | None:
    """Início do período atual da task. None = task única (sem reset)."""
    today = midnight(ref or now())
    if recurrence == "daily":
        return today
    if recurrence == "weekly":
        return today - timedelta(days=today.weekday())  # segunda-feira
    return None


ALL_DAYS = 0b1111111            # bit 0 = segunda ... bit 6 = domingo
WEEKDAY_SHORT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
WEEKDAY_BACK = ["na segunda", "na terça", "na quarta", "na quinta", "na sexta",
                "no sábado", "no domingo"]


def clean_weekdays(mask) -> int:
    """Nenhum dia marcado vira todos (uma diária sem dia nenhum não faz sentido)."""
    mask = int(mask or 0) & ALL_DAYS
    return mask or ALL_DAYS


def on_weekday(mask: int, day: date) -> bool:
    return bool(mask >> day.weekday() & 1)


def weekdays_label(mask: int) -> str:
    """Como os dias aparecem na lista: "Diária", "Seg a Sex", "Seg, Qua, Sex"..."""
    mask = clean_weekdays(mask)
    if mask == ALL_DAYS:
        return "Diária"
    if mask == 0b0011111:
        return "Seg a Sex"
    if mask == 0b1100000:
        return "Fim de semana"
    return ", ".join(WEEKDAY_SHORT[i] for i in range(7) if mask >> i & 1)


def next_day_label(mask: int, day: date) -> str:
    """Quando a missão volta, contando a partir do dia seguinte."""
    mask = clean_weekdays(mask)
    for k in range(1, 8):
        wd = (day.weekday() + k) % 7
        if mask >> wd & 1:
            return "volta amanhã" if k == 1 else "volta " + WEEKDAY_BACK[wd]
    return ""


class Database:
    def __init__(self, path: Path | str | None = None, seed: bool = True):
        self.path = Path(path) if path else default_db_path()
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._minion_news = []       # capangas que fugiram, pro aviso na tela
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA_V1)

        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        fresh = version == 0
        if version < SCHEMA_VERSION:
            self._backup_before_migration(version)
        # cada passo roda inteiro ou não roda nada, e a versão é salva junto.
        # Se um passo falhar, o banco fica exatamente na versão anterior.
        try:
            for target in range(max(version, 1) + 1, SCHEMA_VERSION + 1):
                self._apply_migration(target, MIGRATIONS[target])
        except Exception:
            self.conn.close()
            raise
        if fresh and seed:
            self._seed()
            self.conn.commit()

    def _apply_migration(self, target: int, step):
        try:
            self.conn.execute("BEGIN")
            if callable(step):
                step(self.conn)
            else:
                for sql in _statements(step):
                    self.conn.execute(sql)
            self.conn.execute(f"PRAGMA user_version = {int(target)}")
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise

    def _backup_before_migration(self, version: int):
        """Copia de segurança do banco antes de atualizar a estrutura."""
        if version == 0 or str(self.path) == ":memory:":
            return
        backup = self.path.with_name(f"levelup.backup-v{version}.db")
        if not backup.exists():
            dest = sqlite3.connect(str(backup))
            self.conn.backup(dest)
            dest.close()

    # ---------- reset do progresso ----------
    # preferências que sobrevivem ao reset (o resto das configurações volta ao padrão)
    RESET_KEEP_SETTINGS = (
        "player_name", "sound", "collapsed_sections",
        "telegram_token", "telegram_bot", "telegram_chat_id", "telegram_offset",
    )

    def _reset_backup_path(self, ref: datetime) -> Path:
        base = self.path.with_name(f"levelup.backup-antes-reset-{ref:%Y-%m-%d}.db")
        if not base.exists():
            return base
        return self.path.with_name(f"levelup.backup-antes-reset-{ref:%Y-%m-%d-%H%M%S}.db")

    def reset_progress(self, ref: datetime | None = None) -> str:
        """Volta o app pro estado da instalação: as 5 skills e as 15 missões padrão.

        Antes de apagar, salva uma cópia completa do banco ao lado dele e devolve
        o caminho dessa cópia. Ficam só as preferências (nome, som, seções
        minimizadas) e a conexão com o bot do Telegram. Tudo roda numa transação:
        se algo falhar, o banco continua exatamente como estava.
        """
        ref = ref or now()
        backup = ""
        if str(self.path) != ":memory:":
            dest_path = self._reset_backup_path(ref)
            dest = sqlite3.connect(str(dest_path))
            self.conn.backup(dest)
            dest.close()
            backup = str(dest_path)

        tables = [r["name"] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT IN ('settings', 'sqlite_sequence')").fetchall()]
        keep = ",".join("?" * len(self.RESET_KEEP_SETTINGS))
        try:
            self.conn.execute("BEGIN")
            self.conn.execute("PRAGMA defer_foreign_keys = ON")
            for t in tables:
                self.conn.execute(f'DELETE FROM "{t}"')
            if self.conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE name = 'sqlite_sequence'").fetchone():
                self.conn.execute("DELETE FROM sqlite_sequence")
            self.conn.execute(f"DELETE FROM settings WHERE key NOT IN ({keep})",
                              self.RESET_KEEP_SETTINGS)
            # igual a uma instalação nova: capangas a partir de hoje
            self.conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('minions_since', ?)",
                              (ref.strftime("%Y-%m-%d"),))
            name = self.get_setting("player_name", "")
            self._seed()
            if name:
                self.set_setting("player_name", name, commit=False)
            self.conn.commit()
        except Exception:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        self._minion_news = []
        self._last_metrics = None
        return backup

    # ---------- seed ----------
    def _seed(self):
        ids = {}
        legacy = os.environ.get("LEVELUP_SEED") == "legacy"
        skills, tasks = (LEGACY_SKILLS, LEGACY_TASKS) if legacy else (DEFAULT_SKILLS, DEFAULT_TASKS)
        for name, icon, color in skills:
            ids[name] = self.add_skill(name, icon, color, commit=False)
        for title, skill, diff, rec, target, unit, extras in tasks:
            self.add_task(title, ids[skill], diff, rec, target, unit,
                          [ids[e] for e in extras], commit=False)
        self.set_setting("player_name", "Aventureiro", commit=False)

    # ---------- settings ----------
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str, commit: bool = True):
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        if commit:
            self.conn.commit()

    # ---------- skills ----------
    def add_skill(self, name: str, icon: str, color: str, commit: bool = True) -> int:
        cur = self.conn.execute(
            "INSERT INTO skills(name, icon, color, created_at) VALUES(?, ?, ?, ?)",
            (name.strip(), icon or "⭐", color or DEFAULT_SKILL_COLOR, fmt(now())),
        )
        if commit:
            self.conn.commit()
        return cur.lastrowid

    def update_skill(self, skill_id: int, name: str, icon: str, color: str):
        self.conn.execute(
            "UPDATE skills SET name = ?, icon = ?, color = ? WHERE id = ?",
            (name.strip(), icon or "⭐", color, skill_id),
        )
        self.conn.commit()

    def archive_skill(self, skill_id: int):
        """Tira a skill das telas. Nada do histórico é apagado: o XP, os resumos antigos e
        o progresso das conquistas continuam contando com ela."""
        when = fmt(now())
        self.conn.execute(
            "UPDATE skills SET archived = 1, archived_at = COALESCE(archived_at, ?) WHERE id = ?",
            (when, skill_id))
        # missões em que ela é a principal saem; onde ela é extra, só perde o vínculo
        self.conn.execute(
            "UPDATE tasks SET archived = 1, archived_at = COALESCE(archived_at, ?) WHERE skill_id = ?",
            (when, skill_id))
        self.conn.execute("DELETE FROM task_extra_skills WHERE skill_id = ?", (skill_id,))
        self.conn.commit()

    def skills(self) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT s.id, s.name, s.icon, s.color,
                   COALESCE(SUM(es.xp), 0) AS total_xp,
                   COALESCE(SUM(e.completes), 0) AS done_count
            FROM skills s
            LEFT JOIN xp_event_skills es ON es.skill_id = s.id
            LEFT JOIN xp_events e ON e.id = es.event_id
            WHERE s.archived = 0
            GROUP BY s.id
            ORDER BY s.id
            """
        ).fetchall()
        result = []
        for r in rows:
            info = xprules.level_info(r["total_xp"], xprules.SKILL_BASE)
            result.append({
                "id": r["id"],
                "name": r["name"],
                "icon": r["icon"],
                "color": r["color"],
                "doneCount": r["done_count"],
                **info,
            })
        return result

    def skill_total_xp(self, skill_id: int) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_event_skills WHERE skill_id = ?",
            (skill_id,),
        ).fetchone()
        return row["t"]

    # ---------- raio-x da skill ----------
    def skill_xray(self, skill_id: int, days: int = 30, ref: datetime | None = None) -> dict:
        """Quanto cada missão da skill foi feita nos últimos `days` dias.

        Serve pra usar uma skill ampla (ex: Bem-estar) como categoria e ainda
        enxergar o que está ficando pra trás dentro dela. Só lê o histórico.
        """
        ref = ref or now()
        today = midnight(ref)
        since = today - timedelta(days=days - 1)       # hoje conta como 1 dos dias
        skill = next((s for s in self.skills() if s["id"] == skill_id), None)
        if skill is None:
            return {}

        rows = self.conn.execute(
            """
            SELECT e.task_id, e.title, e.created_at, e.completes, e.skill_id AS main_skill,
                   es.xp AS xp
            FROM xp_event_skills es
            JOIN xp_events e ON e.id = es.event_id
            WHERE es.skill_id = ? AND e.created_at >= ? AND e.created_at <= ?
            ORDER BY e.created_at
            """,
            (skill_id, fmt(since), fmt(ref)),
        ).fetchall()

        # missões ativas ligadas à skill (principal ou extra), mesmo sem registro
        active = self.conn.execute(
            """
            SELECT t.id, t.title, t.recurrence, t.target, t.unit, t.created_at, t.weekdays,
                   (t.skill_id = ?) AS is_main
            FROM tasks t
            WHERE t.archived = 0 AND (t.skill_id = ? OR t.id IN
                  (SELECT task_id FROM task_extra_skills WHERE skill_id = ?))
            """,
            (skill_id, skill_id, skill_id),
        ).fetchall()
        tasks = {t["id"]: t for t in active}

        items = {}
        for r in rows:
            key = r["task_id"] if r["task_id"] is not None else "t:" + r["title"]
            it = items.setdefault(key, {"taskId": r["task_id"], "title": r["title"],
                                        "times": 0, "xp": 0, "days": set(), "doneDays": set(),
                                        "last": None, "extra": r["main_skill"] != skill_id})
            it["times"] += r["completes"]
            it["xp"] += r["xp"]
            it["days"].add(r["created_at"][:10])
            if r["completes"]:            # missão com progresso: só conta o dia em que fechou a meta
                it["doneDays"].add(r["created_at"][:10])
            it["last"] = r["created_at"]
        for t in active:
            if t["id"] not in items:
                items[t["id"]] = {"taskId": t["id"], "title": t["title"], "times": 0, "xp": 0,
                                  "days": set(), "doneDays": set(), "last": None,
                                  "extra": not t["is_main"]}

        # missões com histórico aqui que hoje não estão mais ligadas à skill
        others = {}
        for it in items.values():
            tid = it["taskId"]
            if tid is not None and tid not in tasks:
                row = self.conn.execute(
                    "SELECT id, title, recurrence, target, unit, created_at, archived, weekdays "
                    "FROM tasks WHERE id = ?", (tid,)).fetchone()
                if row is not None:
                    others[tid] = row

        total_xp = sum(it["xp"] for it in items.values())
        sched = self._schedules()
        out = []
        for it in items.values():
            t = tasks.get(it["taskId"])
            other = others.get(it["taskId"])
            moved = other is not None and not other["archived"]
            if t is None and moved:
                t = other                                  # ainda existe, só mudou de skill
            if t is not None:
                it["title"] = t["title"]                  # nome atual da missão
            rec = t["recurrence"] if t is not None else ""
            # quantas chances teve no período (diária: dias; semanal: semanas)
            start = since
            if t is not None:
                created = midnight(datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S"))
                if it["days"]:   # registro mais antigo que a missão (importado, etc.)
                    created = min(created, datetime.strptime(min(it["days"]), "%Y-%m-%d"))
                start = max(since, created)
            span = (today - start).days + 1
            if rec == "daily":
                hist = sched.get(it["taskId"])
                possible = sum(1 for i in range(span)
                               if on_weekday(self._mask_on(hist, (start + timedelta(days=i)).date()),
                                             (start + timedelta(days=i)).date()))
            elif rec == "weekly":
                possible = (monday_of(today) - monday_of(start)).days // 7 + 1
            else:
                possible = 0
            if it["last"]:
                ago = (today - midnight(datetime.strptime(it["last"], "%Y-%m-%d %H:%M:%S"))).days
                last_label = "hoje" if ago == 0 else "ontem" if ago == 1 else f"há {ago} dias"
            else:
                ago = None
                last_label = f"nada nos últimos {days} dias"
            out.append({
                "taskId": it["taskId"] if it["taskId"] is not None else -1,
                "title": it["title"],
                "recurrence": rec,
                "recurrenceLabel": (weekdays_label(t["weekdays"]) if rec == "daily"
                                    else xprules.RECURRENCES.get(rec, "Removida")),
                "progressTask": bool(t is not None and t["target"] > 0),
                "moved": moved,
                "times": it["times"],
                "activeDays": len(it["days"]),
                # dias/semanas em que a missão foi concluída (com progresso: meta batida)
                "doneDays": min(len(it["doneDays"]), possible) if rec == "daily" else len(it["doneDays"]),
                "doneWeeks": len({monday_of(datetime.strptime(d, "%Y-%m-%d")) for d in it["doneDays"]}),
                # dias com só parte da meta (missões com progresso)
                "partialDays": len(it["days"] - it["doneDays"]),
                "possible": possible,
                "xp": it["xp"],
                "share": (it["xp"] / total_xp) if total_xp else 0.0,
                "lastLabel": last_label,
                "daysAgo": ago if ago is not None else -1,
                "idle": it["xp"] == 0,
                "extra": it["extra"],
                "archived": t is None,
            })
        out.sort(key=lambda x: (x["idle"], -x["xp"], x["title"]))
        return {
            "skill": skill,
            "days": days,
            "totalXp": total_xp,
            "records": len(rows),
            "activeDays": len({r["created_at"][:10] for r in rows}),
            "items": out,
            "idleCount": sum(1 for x in out if x["idle"]),
        }

    # ---------- review das skills (v1.20.0) ----------
    REVIEW_WINDOW = 14        # tendência: últimos 14 dias contra os 14 anteriores
    REVIEW_NEW_DAYS = 21      # antes disso a skill está "começando" (pouca coisa pra comparar)
    REVIEW_FLAT = 0.20        # até 20% pra cima ou pra baixo é "estável"
    REVIEW_DROP = 0.40        # queda que acende o selo...
    REVIEW_DROP_MIN_XP = 25   # ...se a diferença for de pelo menos uma missão Média
    REVIEW_DAILY_DAYS = 3     # parada: 3 dias de missão sem XP (diárias)
    REVIEW_ONCE_DAYS = 14     # parada: 14 dias sem XP (só únicas)

    def skill_review(self, ref: datetime | None = None) -> dict:
        """Como cada skill anda: último XP, tendência e se merece o selo "Enferrujando".

        Devolve {skill_id: {...}}. Só lê o histórico.
        - tendência: XP por dia dos últimos 14 dias contra os 14 anteriores
        - parada (o limite se adapta às missões da skill):
          diárias: 3 dias de missão sem XP (dia fora da diária não conta)
          semanais: uma semana inteira (seg a dom) sem XP
          únicas pendentes: 14 dias sem XP
        - selo: parada, ou queda de mais de 40% (e de pelo menos 25 XP)
        """
        ref = ref or now()
        today = midnight(ref)
        win = self.REVIEW_WINDOW
        cur_from = today - timedelta(days=win - 1)          # hoje conta como 1 dos 14
        prev_from = cur_from - timedelta(days=win)
        last_monday = monday_of(today) - timedelta(days=7)
        sched = self._schedules()

        skills = self.conn.execute(
            "SELECT id, name, created_at FROM skills WHERE archived = 0 ORDER BY id").fetchall()
        tasks = self.conn.execute(
            "SELECT * FROM tasks WHERE archived = 0").fetchall()
        extras = {}
        for r in self.conn.execute("SELECT task_id, skill_id FROM task_extra_skills"):
            extras.setdefault(r["task_id"], set()).add(r["skill_id"])

        out = {}
        for s in skills:
            sid = s["id"]
            agg = self.conn.execute(
                """
                SELECT MIN(e.created_at) AS first, MAX(e.created_at) AS last,
                       COALESCE(SUM(CASE WHEN e.created_at >= ? THEN es.xp END), 0) AS cur,
                       COALESCE(SUM(CASE WHEN e.created_at >= ? AND e.created_at < ? THEN es.xp END), 0) AS prev
                FROM xp_event_skills es JOIN xp_events e ON e.id = es.event_id
                WHERE es.skill_id = ? AND es.xp > 0 AND e.created_at <= ?
                """,
                (fmt(cur_from), fmt(prev_from), fmt(cur_from), sid, fmt(ref)),
            ).fetchone()
            created = midnight(datetime.strptime(s["created_at"], "%Y-%m-%d %H:%M:%S"))
            if agg["first"]:   # XP mais antigo que a skill (skill que absorveu outra, etc.)
                created = min(created, midnight(datetime.strptime(agg["first"], "%Y-%m-%d %H:%M:%S")))
            age = (today - created).days

            # último XP
            if agg["last"]:
                last_day = midnight(datetime.strptime(agg["last"], "%Y-%m-%d %H:%M:%S"))
                ago = (today - last_day).days
                last_label = "hoje" if ago == 0 else "ontem" if ago == 1 else f"há {ago} dias"
            else:
                last_day, ago, last_label = None, -1, ""

            # tendência (XP por dia, pra janela anterior parcial não pesar)
            cur, prev = agg["cur"], agg["prev"]
            prev_days = min(win, (cur_from - max(prev_from, created)).days)
            rate_cur = cur / win
            rate_prev = prev / prev_days if prev_days > 0 else 0
            change = 0.0
            if age < self.REVIEW_NEW_DAYS:
                trend = "new"
            elif cur == 0 and prev == 0:
                trend = "none"
            elif rate_prev == 0:
                trend = "up"          # voltou a ganhar XP depois de 2 semanas paradas
            else:
                change = rate_cur / rate_prev - 1
                trend = ("up" if change >= self.REVIEW_FLAT
                         else "down" if change <= -self.REVIEW_FLAT else "flat")
            # queda forte: mais de 40% e de pelo menos 25 XP (em 14 dias)
            dropping = (trend == "down" and change <= -self.REVIEW_DROP
                        and (rate_prev - rate_cur) * win >= self.REVIEW_DROP_MIN_XP)

            # missões ligadas (principal ou extra) que ainda dá pra fazer
            mine = [t for t in tasks if t["skill_id"] == sid or sid in extras.get(t["id"], ())]
            dailies = [t for t in mine if t["recurrence"] == "daily"]
            weeklies = [t for t in mine if t["recurrence"] == "weekly"]
            onces = [t for t in mine if t["recurrence"] not in ("daily", "weekly")
                     and not self._status(t, ref)["done"]]
            has_missions = bool(dailies or weeklies or onces)

            stale, reason, missed = False, "", 0
            if last_day is not None and has_missions:
                # diárias: dias inteiros desde o último XP em que alguma diária valia
                if dailies:
                    d = last_day + timedelta(days=1)
                    while d < today:
                        day = d.date()
                        if any(midnight(datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S")) <= d
                               and on_weekday(self._mask_on(sched.get(t["id"]), day), day)
                               for t in dailies):
                            missed += 1
                        d += timedelta(days=1)
                    if missed >= self.REVIEW_DAILY_DAYS:
                        stale, reason = True, f"Sem XP em {missed} dias de missão"
                # semanais: a semana passada inteira e esta sem XP
                if not stale and weeklies and last_day < last_monday and any(
                        midnight(datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S")) <= last_monday
                        for t in weeklies):
                    stale, reason = True, "Uma semana inteira sem XP"
                # únicas pendentes: 14 dias inteiros sem XP (contando da mais antiga)
                if not stale and onces:
                    since = max(last_day, min(midnight(datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S"))
                                              for t in onces))
                    idle_days = (today - since).days - 1
                    if idle_days >= self.REVIEW_ONCE_DAYS:
                        stale, reason = True, f"{idle_days} dias sem XP"
            if not stale and dropping and has_missions:
                reason = f"O XP caiu {round(-change * 100)}% nas últimas 2 semanas"

            out[sid] = {
                "lastLabel": last_label,
                "daysAgo": ago,
                "trend": trend,
                "change": round(change, 3),
                "trendLabel": self._trend_label(trend, change),
                "cur": cur,
                "prev": prev,
                "hasMissions": has_missions,
                "stale": stale,
                "missedDays": missed,
                "dropping": dropping and has_missions,
                "badge": has_missions and (stale or dropping),
                "reason": reason,
            }
        return out

    @staticmethod
    def _trend_label(trend: str, change: float) -> str:
        if trend == "new":
            return "🌱 começando"
        if trend == "flat":
            return "→ estável"
        if trend == "down":
            return f"↘ caindo {round(-change * 100)}%"
        if trend == "up":
            if change <= 0:
                return "↗ subindo"
            if change >= 1:
                ratio = change + 1
                txt = f"{ratio:.0f}" if abs(ratio - round(ratio)) < 0.05 else f"{ratio:.1f}".replace(".", ",")
                return f"↗ subindo {txt}x"
            return f"↗ subindo {round(change * 100)}%"
        return ""

    # ---------- tasks ----------
    def _set_extras(self, task_id: int, skill_id: int, extras):
        self.conn.execute("DELETE FROM task_extra_skills WHERE task_id = ?", (task_id,))
        for sid in dict.fromkeys(int(x) for x in (extras or [])):
            if sid and sid != skill_id:
                self.conn.execute(
                    "INSERT INTO task_extra_skills(task_id, skill_id) VALUES(?, ?)",
                    (task_id, sid),
                )

    def add_task(self, title: str, skill_id: int, difficulty: str, recurrence: str,
                 target: int = 0, unit: str = "", extras=None, commit: bool = True,
                 weekdays: int = ALL_DAYS) -> int:
        created = now()
        mask = clean_weekdays(weekdays)
        cur = self.conn.execute(
            "INSERT INTO tasks(title, skill_id, difficulty, recurrence, target, unit, created_at, weekdays) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (title.strip(), skill_id, difficulty, recurrence, max(0, int(target)),
             unit.strip(), fmt(created), mask),
        )
        self.conn.execute(
            "INSERT INTO task_schedule(task_id, valid_from, weekdays) VALUES(?, ?, ?)",
            (cur.lastrowid, created.date().isoformat(), mask))
        self._set_extras(cur.lastrowid, skill_id, extras)
        if commit:
            self.conn.commit()
        return cur.lastrowid

    def update_task(self, task_id: int, title: str, skill_id: int, difficulty: str,
                    recurrence: str, target: int = 0, unit: str = "", extras=None,
                    weekdays: int | None = None):
        self.conn.execute(
            "UPDATE tasks SET title = ?, skill_id = ?, difficulty = ?, recurrence = ?, "
            "target = ?, unit = ? WHERE id = ?",
            (title.strip(), skill_id, difficulty, recurrence, max(0, int(target)),
             unit.strip(), task_id),
        )
        if weekdays is not None:
            self._set_weekdays(task_id, weekdays)
        self._set_extras(task_id, skill_id, extras)
        self.conn.commit()

    def _set_weekdays(self, task_id: int, weekdays: int):
        """Muda os dias da missão a partir de hoje. Os dias antigos continuam valendo
        pro passado (resumos, diárias puladas, conquistas e raio-x não mudam)."""
        mask = clean_weekdays(weekdays)
        row = self.conn.execute("SELECT weekdays, created_at FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None or row["weekdays"] == mask:
            return
        today = now().date().isoformat()
        if not self.conn.execute("SELECT 1 FROM task_schedule WHERE task_id = ?", (task_id,)).fetchone():
            self.conn.execute(
                "INSERT INTO task_schedule(task_id, valid_from, weekdays) VALUES(?, ?, ?)",
                (task_id, row["created_at"][:10], row["weekdays"]))
        same_day = self.conn.execute(
            "SELECT id FROM task_schedule WHERE task_id = ? AND valid_from = ?", (task_id, today)).fetchone()
        if same_day:
            self.conn.execute("UPDATE task_schedule SET weekdays = ? WHERE id = ?", (mask, same_day["id"]))
        else:
            self.conn.execute(
                "INSERT INTO task_schedule(task_id, valid_from, weekdays) VALUES(?, ?, ?)",
                (task_id, today, mask))
        self.conn.execute("UPDATE tasks SET weekdays = ? WHERE id = ?", (mask, task_id))

    def _schedules(self) -> dict:
        """Histórico dos dias de cada missão: {task_id: [(desde, dias), ...]} em ordem."""
        out = {}
        for r in self.conn.execute(
                "SELECT task_id, valid_from, weekdays FROM task_schedule ORDER BY task_id, valid_from, id"):
            out.setdefault(r["task_id"], []).append((r["valid_from"], r["weekdays"]))
        return out

    @staticmethod
    def _mask_on(history, day: date) -> int:
        """Os dias que valiam pra missão naquele dia."""
        if not history:
            return ALL_DAYS
        iso = day.isoformat()
        mask = history[0][1]
        for since, m in history:
            if since <= iso:
                mask = m
            else:
                break
        return mask

    def archive_task(self, task_id: int):
        """Tira a missão da lista. O XP, o ouro e o histórico dela continuam."""
        self.conn.execute(
            "UPDATE tasks SET archived = 1, archived_at = COALESCE(archived_at, ?) WHERE id = ?",
            (fmt(now()), task_id))
        self.conn.commit()

    # ---------- o que existia em cada momento (pra o passado não mudar) ----------
    @staticmethod
    def _active_until(row) -> str | None:
        """None = continua ativa. Senão, o momento em que foi excluída."""
        if not row["archived"]:
            return None
        return row["archived_at"] or row["created_at"]

    def _skills_at_week_end(self, end: datetime, with_xp=()) -> list:
        """Skills que contam num resumo: as que ainda existiam no fim da semana,
        mais as que ganharam XP nela (mesmo que tenham sido excluídas depois)."""
        out = []
        for r in self.conn.execute(
                "SELECT id, name, icon, color, archived, archived_at, created_at FROM skills ORDER BY id"):
            until = self._active_until(r)
            if until is None or until >= fmt(end) or r["id"] in with_xp:
                out.append(r)
        return out

    def _daily_required(self, t, day: date, done_days: set, history=None) -> bool:
        """A diária era obrigatória nesse dia? Conta do dia em que foi criada até o dia
        em que foi excluída (nesse último, só se foi feita antes de excluir), e só nos
        dias da semana que valiam pra ela naquela época."""
        if date.fromisoformat(t["created_at"][:10]) > day:
            return False
        if not on_weekday(self._mask_on(history, day), day):
            return False
        until = self._active_until(t)
        if until is None:
            return True
        removed = date.fromisoformat(until[:10])
        return day < removed or (day == removed and day in done_days)

    def get_task(self, task_id: int):
        return self.conn.execute(
            "SELECT t.*, s.name AS skill_name, s.icon AS skill_icon "
            "FROM tasks t JOIN skills s ON s.id = t.skill_id WHERE t.id = ?",
            (task_id,),
        ).fetchone()

    def extra_skills(self, task_id: int) -> list[dict]:
        rows = self.conn.execute(
            "SELECT s.id, s.name, s.icon, s.color FROM task_extra_skills x "
            "JOIN skills s ON s.id = x.skill_id "
            "WHERE x.task_id = ? AND s.archived = 0 ORDER BY s.id",
            (task_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def _period_events(self, task_id: int, recurrence: str, ref: datetime | None = None):
        """Registros da task no período de `ref` (o dia da diária, a semana da semanal).

        O período tem começo e fim (v1.21.1). Antes não tinha fim, e uma mensagem antiga do
        bot (ontem, 23h) processada depois de a missão ser marcada hoje no PC enxergava o
        registro de hoje, respondia "já estava feita" e o dia de ontem ficava como pulado."""
        start = period_start(recurrence, ref)
        if start is None:
            return self.conn.execute(
                "SELECT * FROM xp_events WHERE task_id = ? ORDER BY id", (task_id,)
            ).fetchall()
        end = start + timedelta(days=7 if recurrence == "weekly" else 1)
        return self.conn.execute(
            "SELECT * FROM xp_events WHERE task_id = ? AND created_at >= ? AND created_at < ? ORDER BY id",
            (task_id, fmt(start), fmt(end)),
        ).fetchall()

    def _status(self, task, ref: datetime | None = None) -> dict:
        """Situação da task no período atual."""
        events = self._period_events(task["id"], task["recurrence"], ref)
        target = task["target"]
        if target > 0:
            progress = min(target, sum(e["amount"] for e in events))
            done = progress >= target
        else:
            progress = 1 if events else 0
            done = bool(events)
        done_at = next((e["created_at"] for e in events if e["completes"]), None)
        if done_at is not None:
            done = True     # já fechou nesse período: editar a meta depois não reabre a missão
        return {"events": events, "progress": progress, "done": done, "doneAt": done_at}

    def tasks(self, ref: datetime | None = None) -> list[dict]:
        ref = ref or now()
        today = fmt(midnight(ref))
        rows = self.conn.execute(
            """
            SELECT t.*, s.name AS skill_name, s.icon AS skill_icon, s.color AS skill_color
            FROM tasks t JOIN skills s ON s.id = t.skill_id
            WHERE t.archived = 0 AND s.archived = 0
            ORDER BY t.id
            """
        ).fetchall()
        today_d = midnight(ref).date()
        result = []
        for r in rows:
            st = self._status(r, ref)
            # task única concluída some da lista no dia seguinte
            if r["recurrence"] == "once" and st["done"] and (st["doneAt"] or "") < today:
                continue
            label, xp_value = xprules.DIFFICULTIES.get(
                r["difficulty"], xprules.DIFFICULTIES["medium"])
            extras = self.extra_skills(r["id"])
            result.append({
                "id": r["id"],
                "title": r["title"],
                "difficulty": r["difficulty"],
                "difficultyLabel": label,
                "xp": xp_value,
                "extraXp": xprules.secondary_xp(xp_value),
                "recurrence": r["recurrence"],
                "recurrenceLabel": (weekdays_label(r["weekdays"]) if r["recurrence"] == "daily"
                                    else xprules.RECURRENCES.get(r["recurrence"], "")),
                "weekdays": clean_weekdays(r["weekdays"]),
                # diária fora do dia dela: vai pra seção "Fora do dia" (ainda dá pra fazer)
                "scheduledToday": r["recurrence"] != "daily" or on_weekday(r["weekdays"], today_d),
                "backLabel": (next_day_label(r["weekdays"], today_d) if r["recurrence"] == "daily"
                              and not on_weekday(r["weekdays"], today_d) else ""),
                "skillId": r["skill_id"],
                "skillName": r["skill_name"],
                "skillIcon": r["skill_icon"],
                "skillColor": r["skill_color"],
                "extraSkills": extras,
                "extraSkillIds": [e["id"] for e in extras],
                "target": r["target"],
                "unit": r["unit"],
                "progress": st["progress"],
                "done": st["done"],
            })
        return result

    def complete_task(self, task_id: int, ref: datetime | None = None,
                      amount: int | None = None) -> dict | None:
        """Registra a conclusão (ou um avanço, em missões com progresso).

        Retorna um resumo do registro ou None se não havia nada a registrar.
        """
        task = self.get_task(task_id)
        if task is None or task["archived"]:
            return None
        st = self._status(task, ref)
        if st["done"]:
            return None

        target = task["target"]
        full = xprules.xp_for_difficulty(task["difficulty"])
        extra_full = xprules.secondary_xp(full)
        if target > 0:
            remaining = target - st["progress"]
            step = remaining if amount is None else max(1, min(int(amount), remaining))
            old, new = st["progress"], st["progress"] + step
            general = xprules.proportional(full, old, new, target)
            gold = xprules.proportional(xprules.gold_for(full), old, new, target)
            main_xp = general
            extra_xp = xprules.proportional(extra_full, old, new, target)
            completes = 1 if new >= target else 0
        else:
            step, new = 1, 1
            general = main_xp = full
            gold = xprules.gold_for(full)
            extra_xp = extra_full
            completes = 1

        # o período nunca rende mais que uma missão cheia, mesmo se a meta mudar no meio
        # do caminho; e quem fecha a meta recebe exatamente o que falta pro XP cheio
        if st["events"]:
            ids = [e["id"] for e in st["events"]]
            marks = ",".join("?" * len(ids))
            got = {r["skill_id"]: r["xp"] for r in self.conn.execute(
                f"SELECT skill_id, SUM(xp) AS xp FROM xp_event_skills "
                f"WHERE event_id IN ({marks}) GROUP BY skill_id", ids)}
        else:
            got = {}
        got_general = sum(e["xp"] for e in st["events"])
        got_gold = sum(e["gold"] for e in st["events"])
        left_general = max(0, full - got_general)
        left_gold = max(0, xprules.gold_for(full) - got_gold)
        if completes:
            general, gold = left_general, left_gold
        else:
            general, gold = min(general, left_general), min(gold, left_gold)
        main_xp = general

        def extra_for(skill_id):
            left = max(0, extra_full - got.get(skill_id, 0))
            return left if completes else min(extra_xp, left)

        when = ref or now()
        cur = self.conn.execute(
            "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at, amount, completes, gold) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (task_id, task["skill_id"], general, task["title"], fmt(when), step, completes, gold),
        )
        event_id = cur.lastrowid
        skills = [{"id": task["skill_id"], "name": task["skill_name"],
                   "icon": task["skill_icon"], "xp": main_xp}]
        for e in self.extra_skills(task_id):
            skills.append({"id": e["id"], "name": e["name"], "icon": e["icon"],
                           "xp": extra_for(e["id"])})
        for s in skills:
            self.conn.execute(
                "INSERT INTO xp_event_skills(event_id, skill_id, xp) VALUES(?, ?, ?)",
                (event_id, s["id"], s["xp"]),
            )
        self.conn.commit()
        return {
            "eventId": event_id,
            "when": fmt(when),
            "title": task["title"],
            "xp": general,
            "gold": gold,
            "skills": skills,
            "skillName": task["skill_name"],
            "skillIcon": task["skill_icon"],
            "completes": bool(completes),
            "amount": step,
            "progress": min(new, target) if target else 1,
            "target": target,
            "unit": task["unit"],
        }

    def undo_task(self, task_id: int, ref: datetime | None = None) -> dict:
        """Desfaz o último registro da task no período atual.

        Retorna {"ok": True} ou {"ok": False, "reason": texto pro aviso (pode ser vazio)}.
        """
        task = self.get_task(task_id)
        if task is None:
            return {"ok": False, "reason": ""}
        events = self._period_events(task_id, task["recurrence"], ref)
        if not events:
            return {"ok": False, "reason": ""}
        last = events[-1]
        # o ouro dessa missão já foi entregue na vila: desfazer deixaria o cofre negativo.
        # Se o desfazer também revive o capanga do dia, os 3 de ouro dele saem junto.
        need = last["gold"] + (bossrules.MINION_GOLD if self._undo_revives_minion(last, ref) else 0)
        if need > self.gold_balance():
            return {"ok": False,
                    "reason": f"Não dá pra desfazer \"{task['title']}\": "
                              "o ouro dela já foi entregue na vila."}
        self.conn.execute("DELETE FROM xp_event_skills WHERE event_id = ?", (last["id"],))
        self.conn.execute("DELETE FROM xp_events WHERE id = ?", (last["id"],))
        self._revive_boss_if_needed(ref)
        self._revive_minion_if_needed(ref)
        self.conn.commit()
        return {"ok": True, "reason": ""}

    def _revive_boss_if_needed(self, ref: datetime | None = None):
        """Se o desfazer tirou o dano que derrubou o chefe desta semana, ele volta a lutar."""
        cur = self.current_boss_row()
        if cur is None or not cur["defeated_at"]:
            return
        week = datetime.strptime(cur["week"], "%Y-%m-%d %H:%M:%S")
        if week != monday_of(ref or now()):
            return
        if self._boss_hp(cur) > 0:
            self.conn.execute("UPDATE bosses SET defeated_at = NULL WHERE id = ?", (cur["id"],))

    # ---------- escuta (Bardo UP) ----------
    def english_skill_id(self) -> int | None:
        """A skill que recebe a escuta do Bardo UP: Mente (desde a v1.17.0) ou, se não
        existir, Inglês (pelo nome, sem ligar pra acento ou maiúscula)."""
        rows = self.conn.execute("SELECT id, name FROM skills WHERE archived = 0 ORDER BY id").fetchall()
        for wanted in (("mente",), ("ingles", "english")):
            for r in rows:
                if plain_name(r["name"]) in wanted:
                    return r["id"]
        return None

    def apply_listening(self, data: dict) -> dict | None:
        """Registra um texto ouvido no Bardo UP como missão concluída da skill Inglês.

        Usa o mesmo caminho de uma missão (xp_events + xp_event_skills, com ouro), então
        o XP entra no nível, no dano do chefe, no histórico e no resumo semanal sem nada
        a mais. Devolve None se esse recado já foi aplicado antes.
        """
        if self.conn.execute("SELECT 1 FROM applied_recados WHERE id = ?", (data["id"],)).fetchone():
            return None
        skill_id = self.english_skill_id()
        if skill_id is None:
            raise LookupError("skill Mente (ou Inglês) não encontrada")
        when = datetime.fromisoformat(data["created_at"])
        if when.tzinfo is not None:  # o Bardo UP manda com fuso; o Level UP guarda a hora local
            when = when.astimezone().replace(tzinfo=None)
        xp = xprules.listening_xp(data["minutes"], data["level"], data["mode"],
                                  data["times_finished"], xprules.xp_for_difficulty("medium"))
        gold = xprules.gold_for(xp)
        title = f"🎧 {data['title']}"
        try:
            cur = self.conn.execute(
                "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at, amount, completes, gold) "
                "VALUES(NULL, ?, ?, ?, ?, 1, 1, ?)",
                (skill_id, xp, title, fmt(when), gold),
            )
            self.conn.execute("INSERT INTO xp_event_skills(event_id, skill_id, xp) VALUES(?, ?, ?)",
                              (cur.lastrowid, skill_id, xp))
            self.conn.execute("INSERT INTO applied_recados(id, event_id, applied_at) VALUES(?, ?, ?)",
                              (data["id"], cur.lastrowid, fmt(now())))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        skill = self.conn.execute("SELECT name, icon FROM skills WHERE id = ?", (skill_id,)).fetchone()
        return {"xp": xp, "gold": gold, "title": data["title"], "skillId": skill_id,
                "skillName": skill["name"], "skillIcon": skill["icon"], "mode": data["mode"]}

    # ---------- perfil / histórico ----------
    def total_xp(self) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_events").fetchone()["t"]

    def profile(self) -> dict:
        total = self.total_xp()
        info = xprules.level_info(total, xprules.GENERAL_BASE)
        done = self.conn.execute(
            "SELECT COALESCE(SUM(completes), 0) AS c FROM xp_events").fetchone()["c"]
        today = fmt(midnight(now()))
        today_xp = self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_events WHERE created_at >= ?",
            (today,),
        ).fetchone()["t"]
        title, diamond = self.equipped_title(info["level"])
        return {
            "name": self.get_setting("player_name", "Jogador"),
            "title": title,
            "titleDiamond": diamond,
            "titleKey": self.get_setting("equipped_title", ""),
            "levelTitle": xprules.title_for_level(info["level"]),
            "questsDone": done,
            "todayXp": today_xp,
            **info,
        }

    def history(self, limit: int = 200) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT e.id, e.xp, e.title, e.created_at, e.amount, e.completes,
                   COALESCE(t.target, 0) AS target, COALESCE(t.unit, '') AS unit,
                   s.name AS skill_name, s.icon AS skill_icon, s.color AS skill_color
            FROM xp_events e
            JOIN skills s ON s.id = e.skill_id
            LEFT JOIN tasks t ON t.id = e.task_id
            ORDER BY e.created_at DESC, e.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        extras = {}
        if rows:
            ids = [r["id"] for r in rows]
            marks = ",".join("?" * len(ids))
            for x in self.conn.execute(
                f"SELECT es.event_id, s.name FROM xp_event_skills es "
                f"JOIN skills s ON s.id = es.skill_id JOIN xp_events e ON e.id = es.event_id "
                f"WHERE es.event_id IN ({marks}) AND es.skill_id != e.skill_id",
                ids,
            ):
                extras.setdefault(x["event_id"], []).append(x["name"])
        result = []
        for r in rows:
            dt = datetime.strptime(r["created_at"], "%Y-%m-%d %H:%M:%S")
            skills_label = " + ".join([r["skill_name"]] + extras.get(r["id"], []))
            detail = ""
            if r["target"] > 0:
                detail = f"+{r['amount']} {r['unit']}".strip()
            result.append({
                "id": r["id"],
                "xp": r["xp"],
                "title": r["title"],
                "date": dt.strftime("%d/%m/%Y"),
                "time": dt.strftime("%H:%M"),
                "skillName": skills_label,
                "skillIcon": r["skill_icon"],
                "skillColor": r["skill_color"],
                "detail": detail,
            })
        return result

    # ---------- estatísticas ----------
    def daily_xp(self, since: date) -> dict:
        rows = self.conn.execute(
            "SELECT substr(created_at, 1, 10) AS d, SUM(xp) AS t FROM xp_events "
            "WHERE created_at >= ? GROUP BY d",
            (since.strftime("%Y-%m-%d"),),
        ).fetchall()
        return {r["d"]: r["t"] for r in rows}

    def stats(self, weeks_heatmap: int = 26, weeks_bars: int = 12) -> dict:
        today = now().date()
        this_monday = today - timedelta(days=today.weekday())
        start = this_monday - timedelta(weeks=weeks_heatmap - 1)
        daily = self.daily_xp(min(start, this_monday - timedelta(weeks=weeks_bars - 1)))

        meses = ["jan", "fev", "mar", "abr", "mai", "jun",
                 "jul", "ago", "set", "out", "nov", "dez"]

        # mapa de calor: semanas (colunas) x dias seg..dom (linhas)
        heat_weeks = []
        max_day = 0
        for w in range(weeks_heatmap):
            monday = start + timedelta(weeks=w)
            days = []
            for d in range(7):
                day = monday + timedelta(days=d)
                xp = daily.get(day.strftime("%Y-%m-%d"), 0)
                future = day > today
                if not future:
                    max_day = max(max_day, xp)
                days.append({"date": day.strftime("%d/%m"), "xp": xp, "future": future})
            month = meses[monday.month - 1] if monday.day <= 7 or w == 0 else ""
            heat_weeks.append({"days": days, "month": month})

        # barras semanais
        bars = []
        for w in range(weeks_bars):
            monday = this_monday - timedelta(weeks=weeks_bars - 1 - w)
            total = sum(daily.get((monday + timedelta(days=d)).strftime("%Y-%m-%d"), 0)
                        for d in range(7))
            bars.append({"label": monday.strftime("%d/%m"), "xp": total,
                         "current": monday == this_monday})

        # números de resumo
        active_days = sum(1 for k, v in daily.items()
                          if v > 0 and k >= (today - timedelta(days=29)).strftime("%Y-%m-%d"))
        streak = 0
        day = today
        if daily.get(day.strftime("%Y-%m-%d"), 0) == 0:
            day -= timedelta(days=1)  # hoje ainda pode ser feito
        while daily.get(day.strftime("%Y-%m-%d"), 0) > 0:
            streak += 1
            day -= timedelta(days=1)

        return {
            "heatmap": heat_weeks,
            "maxDay": max_day,
            "weeks": bars,
            "maxWeek": max((b["xp"] for b in bars), default=0),
            "bestWeek": max((b["xp"] for b in bars), default=0),
            "thisWeek": bars[-1]["xp"] if bars else 0,
            "activeDays30": active_days,
            "streak": streak,
        }

    # ---------- chefe semanal ----------
    def _week_xp(self, monday: datetime) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_events WHERE created_at >= ? AND created_at < ?",
            (fmt(monday), fmt(monday + timedelta(days=7))),
        ).fetchone()["t"]

    def _avg_weekly_xp(self, monday: datetime, weeks: int = 4) -> float:
        """Média de XP das últimas semanas com atividade (antes de `monday`)."""
        totals = [self._week_xp(monday - timedelta(weeks=i)) for i in range(1, weeks + 1)]
        active = [t for t in totals if t > 0]
        return sum(active) / len(active) if active else 0

    def _xp_between(self, start: datetime, end: datetime) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_events WHERE created_at >= ? AND created_at < ?",
            (fmt(start), fmt(end)),
        ).fetchone()["t"]

    def _boss_heals(self, boss_id: int, week: datetime, before: date | None = None) -> int:
        """Quanto os capangas que fugiram curaram este chefe nesta semana (até `before`)."""
        last = (before or (week + timedelta(days=7)).date())
        return self.conn.execute(
            "SELECT COALESCE(SUM(heal), 0) AS t FROM minions WHERE boss_id = ? AND day >= ? AND day < ?",
            (boss_id, week.strftime("%Y-%m-%d"), last.strftime("%Y-%m-%d")),
        ).fetchone()["t"]

    def _boss_net_damage(self, cur, until: datetime | None = None) -> int:
        """Dano que ficou no chefe: o XP da semana menos o que os capangas curaram.

        Com `until`, olha só até aquele momento (usado quando um capanga foge à meia-noite).
        """
        week = datetime.strptime(cur["week"], "%Y-%m-%d %H:%M:%S")
        end = week + timedelta(days=7)
        if until is not None:
            end = min(end, until)
        xp = self._xp_between(week, end)
        heals = self._boss_heals(cur["id"], week, (until.date() - timedelta(days=1))
                                 if until is not None else None)
        return max(0, xp - heals)

    def _boss_hp(self, cur, until: datetime | None = None) -> int:
        return max(0, cur["max_hp"] - self._boss_net_damage(cur, until))

    def current_boss_row(self):
        return self.conn.execute("SELECT * FROM bosses ORDER BY id DESC LIMIT 1").fetchone()

    def captains_defeated(self) -> int:
        keys = list(vdata.CAPTAIN_KEYS)
        return self.conn.execute(
            f"SELECT COUNT(*) AS c FROM bosses WHERE defeated_at IS NOT NULL "
            f"AND key IN ({','.join('?' * len(keys))})", keys,
        ).fetchone()["c"]

    def lord_defeated(self) -> bool:
        return self.conn.execute(
            "SELECT COUNT(*) AS c FROM bosses WHERE key = ? AND defeated_at IS NOT NULL",
            (vdata.LORD["key"],),
        ).fetchone()["c"] > 0

    def lord_due(self) -> bool:
        """O Lorde aparece quando a campanha chega no capítulo do cerco."""
        return (self.main_chapters_done() >= vdata.LORD_CHAPTER - 1
                and not self.lord_defeated())

    def _lord_hp(self, monday: datetime) -> int:
        base = self._avg_weekly_xp(monday) or bossrules.DEFAULT_WEEKLY_XP
        weaken = min(vdata.LORD_WEAKEN_MAX,
                     self.captains_defeated() * vdata.LORD_WEAKEN_PER_CAPTAIN)
        hp = base * vdata.LORD_HP_MULT * (1 - weaken)
        return max(bossrules.MIN_HP, int(math.ceil(hp / 10.0)) * 10)

    def _spawn_boss(self, monday: datetime, rng=None, avoid_key=None) -> None:
        if self.lord_due():
            b = dict(vdata.LORD)
            self.conn.execute(
                "INSERT INTO bosses(key, name, icon, category, max_hp, week) VALUES(?, ?, ?, ?, ?, ?)",
                (b["key"], b["name"], b["icon"], b["category"], self._lord_hp(monday), fmt(monday)),
            )
            return
        b = bossrules.roll(rng, avoid_key)
        hp = bossrules.hp_for(b["category"], self._avg_weekly_xp(monday))
        self.conn.execute(
            "INSERT INTO bosses(key, name, icon, category, max_hp, week) VALUES(?, ?, ?, ?, ?, ?)",
            (b["key"], b["name"], b["icon"], b["category"], hp, fmt(monday)),
        )

    def ensure_boss(self, ref: datetime | None = None, rng=None) -> None:
        """Garante um chefe pra semana atual, fechando a(s) semana(s) anterior(es).

        Antes de fechar a semana, resolve os capangas dos dias que passaram (quem fugiu
        cura o chefe daquela semana); depois garante o capanga de hoje.
        """
        ref = ref or now()
        self._resolve_minions(ref)
        self._ensure_boss_week(ref, rng)
        self._ensure_minions(ref)

    def _ensure_boss_week(self, ref: datetime, rng=None) -> None:
        monday = monday_of(ref)
        cur = self.current_boss_row()
        if cur is None:
            self._spawn_boss(monday, rng)
            self.conn.commit()
            return
        week = datetime.strptime(cur["week"], "%Y-%m-%d %H:%M:%S")
        if week >= monday:
            return

        # fecha a semana da tentativa que acabou (dano que ficou, já descontada a cura)
        damage = self._boss_net_damage(cur)
        self.conn.execute(
            "INSERT INTO boss_log(boss_id, week, max_hp, damage, defeated) VALUES(?, ?, ?, ?, ?)",
            (cur["id"], cur["week"], cur["max_hp"], damage, 1 if cur["defeated_at"] else 0),
        )
        if cur["defeated_at"] or (self.lord_due() and cur["key"] != vdata.LORD["key"]):
            # derrotado, ou abre caminho pro Lorde Cinzento chegar
            self._spawn_boss(monday, rng, avoid_key=cur["key"])
        elif cur["key"] == vdata.LORD["key"]:
            weeks_passed = (monday - week).days // 7
            self.conn.execute(
                "UPDATE bosses SET week = ?, attempt = attempt + ?, max_hp = ? WHERE id = ?",
                (fmt(monday), weeks_passed, self._lord_hp(monday), cur["id"]),
            )
        else:
            # sobreviveu: volta com vida cheia (recalculada pro seu ritmo atual)
            weeks_passed = (monday - week).days // 7
            hp = bossrules.hp_for(cur["category"], self._avg_weekly_xp(monday))
            self.conn.execute(
                "UPDATE bosses SET week = ?, attempt = attempt + ?, max_hp = ? WHERE id = ?",
                (fmt(monday), weeks_passed, hp, cur["id"]),
            )
        self.conn.commit()

    def boss(self, ref: datetime | None = None) -> dict:
        cur = self.current_boss_row()
        if cur is None:
            return {}
        damage = self._boss_net_damage(cur)
        is_lord = cur["key"] == vdata.LORD["key"]
        label = "Senhor da guerra" if is_lord else bossrules.CATEGORIES[cur["category"]][0]
        hp_left = max(0, cur["max_hp"] - damage)
        return {
            "id": cur["id"],
            "key": cur["key"],
            "name": cur["name"],
            "icon": cur["icon"],
            "category": cur["category"],
            "categoryLabel": label,
            "maxHp": cur["max_hp"],
            "damage": min(damage, cur["max_hp"]),
            "hp": hp_left,
            "attempt": cur["attempt"],
            "defeated": bool(cur["defeated_at"]),
            "captain": cur["key"] in vdata.CAPTAIN_KEYS,
            "isLord": is_lord,
            "defeatedTotal": self.conn.execute(
                "SELECT COUNT(*) AS c FROM bosses WHERE defeated_at IS NOT NULL").fetchone()["c"],
        }

    def check_boss_defeat(self, ref: datetime | None = None) -> bool:
        """Marca o chefe como derrotado se a vida zerou. Retorna True só na hora da vitória."""
        b = self.boss(ref)
        if b and not b["defeated"] and b["hp"] <= 0:
            self.conn.execute("UPDATE bosses SET defeated_at = ? WHERE id = ?",
                              (fmt(ref or now()), b["id"]))
            self.conn.commit()
            return True
        return False

    # ---------- capangas (inimigos diários) ----------
    def _minions_since(self) -> date | None:
        raw = self.get_setting("minions_since", "")
        return date.fromisoformat(raw) if raw else None

    def _minion_row(self, day: date):
        return self.conn.execute("SELECT * FROM minions WHERE day = ?",
                                 (day.strftime("%Y-%m-%d"),)).fetchone()

    @staticmethod
    def _day_bounds(day: date) -> tuple:
        start = datetime(day.year, day.month, day.day)
        return start, start + timedelta(days=1)

    def _day_xp(self, day: date) -> int:
        return self._xp_between(*self._day_bounds(day))

    def _avg_weekday_xp(self, day: date, days: int = 28) -> float:
        """XP médio dos dias úteis com atividade nos últimos `days` dias (antes de `day`)."""
        start = day - timedelta(days=days)
        rows = self.conn.execute(
            "SELECT substr(created_at, 1, 10) AS d, SUM(xp) AS t FROM xp_events "
            "WHERE created_at >= ? AND created_at < ? GROUP BY d",
            (start.strftime("%Y-%m-%d"), day.strftime("%Y-%m-%d")),
        ).fetchall()
        vals = [r["t"] for r in rows
                if r["t"] > 0 and date.fromisoformat(r["d"]).weekday() < 5]
        return sum(vals) / len(vals) if vals else 0

    def _spawn_minion(self, day: date, cur) -> None:
        key, name, icon = bossrules.minion_for(cur["key"], day.weekday())
        hp = bossrules.minion_hp(self._avg_weekday_xp(day))
        self.conn.execute(
            "INSERT OR IGNORE INTO minions(day, boss_id, key, name, icon, max_hp) VALUES(?, ?, ?, ?, ?, ?)",
            (day.strftime("%Y-%m-%d"), cur["id"], key, name, icon, hp))

    def _ensure_minions(self, ref: datetime) -> None:
        """Garante o capanga de cada dia útil da semana atual, de quando eles começaram até hoje.

        Dia útil em que o app nem abriu também tem capanga: ele foge sem levar dano
        (é a consequência de passar o dia sem fazer nada). Fim de semana não tem.
        """
        since = self._minions_since()
        cur = self.current_boss_row()
        if since is None or cur is None:
            return
        today = ref.date()
        day = max(since, monday_of(ref).date())
        created = False
        while day <= today:
            if day.weekday() < 5 and self._minion_row(day) is None:
                self._spawn_minion(day, cur)
                created = True
            day += timedelta(days=1)
        if created:
            self.conn.commit()
            # os de dias que já passaram fogem na hora
            self._resolve_minions(ref)

    def _resolve_minions(self, ref: datetime) -> None:
        """Fecha os capangas dos dias que já acabaram: derrotado ou fugiu (e cura o chefe)."""
        today = ref.date().strftime("%Y-%m-%d")
        rows = self.conn.execute(
            "SELECT * FROM minions WHERE defeated_at IS NULL AND fled_at IS NULL AND day < ? "
            "ORDER BY day", (today,)).fetchall()
        for row in rows:
            day = date.fromisoformat(row["day"])
            start, end = self._day_bounds(day)
            xp = self._xp_between(start, end)
            if xp >= row["max_hp"]:
                # chegou a zerar no dia (só não tinha sido marcado): conta como derrotado
                last = self.conn.execute(
                    "SELECT MAX(created_at) AS t FROM xp_events WHERE created_at >= ? AND created_at < ?",
                    (fmt(start), fmt(end))).fetchone()["t"]
                self.conn.execute("UPDATE minions SET defeated_at = ? WHERE id = ?",
                                  (last or fmt(end - timedelta(seconds=1)), row["id"]))
                continue
            left = row["max_hp"] - xp
            heal = 0
            cur = self.current_boss_row()
            if cur is not None and cur["id"] == row["boss_id"] and not cur["defeated_at"] \
                    and cur["week"] == fmt(monday_of(start)):
                # cura só o que o chefe tinha perdido até ali (nunca passa da vida máxima)
                missing = cur["max_hp"] - self._boss_hp(cur, until=end)
                heal = max(0, min(left, missing))
            self.conn.execute("UPDATE minions SET fled_at = ?, heal = ? WHERE id = ?",
                              (fmt(end), heal, row["id"]))
            self._minion_news.append({"name": row["name"], "icon": row["icon"], "heal": heal,
                                      "day": row["day"]})
        if rows:
            self.conn.commit()

    def take_minion_news(self) -> list[dict]:
        """Capangas que fugiram desde a última vez que alguém perguntou (pro aviso na tela)."""
        news, self._minion_news = self._minion_news, []
        return news

    def check_minion_defeat(self, ref: datetime | None = None) -> dict | None:
        """Marca o capanga de hoje como derrotado se a vida dele zerou. Retorna ele só na hora."""
        ref = ref or now()
        row = self._minion_row(ref.date())
        if row is None or row["defeated_at"] or row["fled_at"]:
            return None
        if self._day_xp(ref.date()) < row["max_hp"]:
            return None
        self.conn.execute("UPDATE minions SET defeated_at = ? WHERE id = ?", (fmt(ref), row["id"]))
        self.conn.commit()
        return {"name": row["name"], "icon": row["icon"], "gold": bossrules.MINION_GOLD}

    def _undo_revives_minion(self, event, ref: datetime | None = None) -> bool:
        """Desfazer esse registro deixa o capanga de hoje vivo de novo?"""
        ref = ref or now()
        row = self._minion_row(ref.date())
        if row is None or not row["defeated_at"] or row["fled_at"]:
            return False
        start, end = self._day_bounds(ref.date())
        if not (fmt(start) <= event["created_at"] < fmt(end)):
            return False
        return self._day_xp(ref.date()) - event["xp"] < row["max_hp"]

    def _revive_minion_if_needed(self, ref: datetime | None = None):
        """Se o desfazer tirou o golpe que derrubou o capanga de hoje, ele volta (e o ouro sai)."""
        ref = ref or now()
        row = self._minion_row(ref.date())
        if row is None or not row["defeated_at"] or row["fled_at"]:
            return
        if self._day_xp(ref.date()) < row["max_hp"]:
            self.conn.execute("UPDATE minions SET defeated_at = NULL WHERE id = ?", (row["id"],))

    def minion(self, ref: datetime | None = None) -> dict:
        """O capanga de hoje, pro card abaixo do chefe. Vazio no fim de semana."""
        ref = ref or now()
        row = self._minion_row(ref.date())
        if row is None:
            return {}
        xp = self._day_xp(ref.date())
        defeated = bool(row["defeated_at"])
        hp = 0 if defeated else max(0, row["max_hp"] - xp)
        cur = self.current_boss_row()
        boss_down = cur is None or bool(cur["defeated_at"]) or cur["id"] != row["boss_id"]
        # quanto curaria se fugisse agora: o que sobrou dele, até o que o chefe já perdeu
        heal = 0
        if not defeated and not boss_down:
            heal = min(hp, cur["max_hp"] - self._boss_hp(cur))
        return {
            "key": row["key"],
            "name": row["name"],
            "icon": row["icon"],
            "maxHp": row["max_hp"],
            "hp": hp,
            "damage": row["max_hp"] - hp,
            "defeated": defeated,
            "gold": bossrules.MINION_GOLD,
            "heal": heal,
            "bossDown": boss_down,
            "bossName": cur["name"] if cur is not None else "",
        }

    # ---------- bestiário ----------
    BESTIARY_GROUPS = [
        ("all", "Todos os inimigos"),
        ("easy", "Humanoides"),
        ("medium", "Monstros"),
        ("hard", "Aberrações"),
        ("epic", "Lendários"),
        ("lord", "Lorde e capitães"),
        ("minions", "Capangas"),
    ]

    def bestiary(self, ref: datetime | None = None) -> dict:
        """Todos os monstros que podem aparecer, com o que aconteceu com cada um.

        Só lê o histórico (bosses e boss_log). Os grupos vêm daqui, então um tipo novo
        de inimigo (ex: os capangas diários) entra como mais um grupo.
        """
        rows = self.conn.execute("SELECT * FROM bosses ORDER BY id").fetchall()
        logs = self.conn.execute(
            "SELECT l.boss_id, l.week, l.max_hp, l.damage, l.defeated, b.key "
            "FROM boss_log l JOIN bosses b ON b.id = l.boss_id ORDER BY l.id").fetchall()
        cur = self.current_boss_row()
        cur_damage = 0
        if cur is not None:
            cur_damage = min(self._boss_net_damage(cur), cur["max_hp"])
        logged = {(l["boss_id"], l["week"]) for l in logs}

        def short_date(stamp):
            return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y")

        def entry(key, name, icon, category, is_lord=False):
            mine = [r for r in rows if r["key"] == key]
            wins = [r for r in mine if r["defeated_at"]]
            my_logs = [l for l in logs if l["key"] == key]
            fighting = cur is not None and cur["key"] == key and not cur["defeated_at"]
            weeks = len(my_logs)
            damage = sum(min(l["damage"], l["max_hp"]) for l in my_logs)
            # semana atual ainda não foi pro registro: conta junto
            if cur is not None and cur["key"] == key and (cur["id"], cur["week"]) not in logged:
                weeks += 1
                damage += cur_damage
            if wins:
                status, status_label = "defeated", "Derrotado"
            elif fighting:
                status, status_label = "fighting", "Em combate"
            elif mine:
                status, status_label = "escaped", "Recuou"          # saiu sem ser derrotado
            else:
                status, status_label = "unknown", "Ainda não enfrentado"
            win_dates = sorted(r["defeated_at"] for r in wins)
            return {
                "key": key,
                "name": name,
                "icon": icon,
                "category": category,
                "categoryLabel": "Senhor da guerra" if is_lord else bossrules.CATEGORIES[category][0],
                "captain": key in vdata.CAPTAIN_KEYS,
                "isLord": is_lord,
                "known": bool(mine),
                # o Lorde a vila já conhece pela história; os outros só depois do primeiro encontro
                "revealed": bool(mine) or is_lord,
                "status": status,
                "statusLabel": status_label,
                "fightingNow": cur is not None and cur["key"] == key and not cur["defeated_at"],
                "timesDefeated": len(wins),
                "encounters": len(mine),
                "firstDefeated": short_date(win_dates[0]) if win_dates else "",
                "lastDefeated": short_date(win_dates[-1]) if win_dates else "",
                "fastestWeeks": min((r["attempt"] for r in wins), default=0),
                "weeks": weeks,
                "damage": damage,
            }

        catalog = {cat: [entry(k, n, i, cat) for k, n, i in bossrules.BESTIARY[cat]]
                   for cat in bossrules.BESTIARY}
        minions = self._bestiary_minions(ref, catalog)
        lord = entry(vdata.LORD["key"], vdata.LORD["name"], vdata.LORD["icon"],
                     vdata.LORD["category"], is_lord=True)
        captains = [e for cat in catalog.values() for e in cat if e["captain"]]
        everyone = [e for cat in catalog.values() for e in cat] + [lord]
        groups = []
        for key, label in self.BESTIARY_GROUPS:
            if key == "all":
                items = everyone + minions          # chefes primeiro, depois os capangas
            elif key == "lord":
                items = [lord] + captains
            elif key == "minions":
                items = minions
            else:
                items = catalog[key]
            groups.append({
                "key": key,
                "label": label,
                "items": items,
                "defeated": sum(1 for e in items if e["status"] == "defeated"),
                "total": len(items),
            })
        return {
            "groups": groups,
            "defeated": sum(1 for e in everyone if e["status"] == "defeated"),
            "total": len(everyone),
            "captainsDefeated": sum(1 for e in captains if e["status"] == "defeated"),
            "captainsTotal": len(captains),
            "minionsDefeated": sum(1 for e in minions if e["status"] == "defeated"),
            "minionsTotal": len(minions),
            "currentKey": cur["key"] if cur is not None and not cur["defeated_at"] else "",
        }

    def _bestiary_minions(self, ref, catalog) -> list[dict]:
        """Os capangas no Bestiário: quantas vezes apareceram, caíram ou fugiram (sem a cura)."""
        today = (ref or now()).date().strftime("%Y-%m-%d")
        rows = self.conn.execute("SELECT * FROM minions ORDER BY day").fetchall()
        boss_names = {e["key"]: e["name"] for cat in catalog.values() for e in cat}
        boss_names[vdata.LORD["key"]] = vdata.LORD["name"]

        def short(day):
            return date.fromisoformat(day).strftime("%d/%m/%Y")

        items = []
        for boss_key, options in bossrules.MINIONS.items():
            master = boss_names.get(boss_key, "")
            for key, name, icon in options:
                mine = [r for r in rows if r["key"] == key]
                wins = [r for r in mine if r["defeated_at"]]
                fled = [r for r in mine if r["fled_at"]]
                now_row = next((r for r in mine if r["day"] == today), None)
                fighting = now_row is not None and not now_row["defeated_at"] and not now_row["fled_at"]
                # igual aos chefes: quem já caiu uma vez conta como derrotado (o card mostra
                # "Em combate" pelo fightingNow quando ele volta)
                if wins:
                    status, label = "defeated", "Derrotado"
                elif fighting:
                    status, label = "fighting", "Em combate"
                elif mine:
                    status, label = "escaped", "Fugiu"
                else:
                    status, label = "unknown", "Ainda não enfrentado"
                if mine:
                    lines = []
                    if wins:
                        lines.append(("Derrotado 1 vez" if len(wins) == 1 else f"Derrotado {len(wins)} vezes")
                                     + f"  ·  primeira vitória em {short(wins[0]['day'])}")
                    if fled:
                        lines.append("Fugiu 1 vez" if len(fled) == 1 else f"Fugiu {len(fled)} vezes")
                    if fighting:
                        lines.append("Em combate hoje" + (", de novo" if wins else ""))
                    lines.append("Apareceu em 1 dia" if len(mine) == 1 else f"Apareceu em {len(mine)} dias")
                    lines.append(f"Cada vitória rende {bossrules.MINION_GOLD} de ouro pro cofre.")
                else:
                    lines = ["Você ainda não enfrentou essa criatura. Ela aparece nos dias úteis "
                             "em que o chefe dela é o chefe da semana."]
                items.append({
                    "key": key,
                    "name": name,
                    "icon": icon,
                    "category": "minion",
                    "categoryLabel": f"Capanga de {master}" if mine else "Capanga",
                    "captain": False,
                    "isLord": False,
                    "isMinion": True,
                    "known": bool(mine),
                    "revealed": bool(mine),
                    "status": status,
                    "statusLabel": label,
                    "fightingNow": fighting,
                    "timesDefeated": len(wins),
                    "timesFled": len(fled),
                    "encounters": len(mine),
                    "lines": lines,
                })
        return items

    # ---------- resumo semanal ----------
    def _total_xp_before(self, when: datetime) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(xp), 0) AS t FROM xp_events WHERE created_at < ?", (fmt(when),)
        ).fetchone()["t"]

    def _skill_xp_before(self, when: datetime) -> dict:
        rows = self.conn.execute(
            "SELECT es.skill_id, SUM(es.xp) AS t FROM xp_event_skills es "
            "JOIN xp_events e ON e.id = es.event_id WHERE e.created_at < ? GROUP BY es.skill_id",
            (fmt(when),),
        ).fetchall()
        return {r["skill_id"]: r["t"] for r in rows}

    def weekly_summary(self, ref: datetime | None = None, start: datetime | None = None) -> dict:
        """Resumo de uma semana (segunda a domingo).

        Sem `start`, é a semana que acabou antes de `ref`; com `start`, qualquer semana do arquivo.
        """
        ref = ref or now()
        if start is None:
            start = monday_of(ref) - timedelta(weeks=1)
        else:
            start = monday_of(start)
        this_monday = start + timedelta(weeks=1)
        end = this_monday

        xp_total = self._week_xp(start)
        prev_total = self._week_xp(start - timedelta(weeks=1))
        quests = self.conn.execute(
            "SELECT COALESCE(SUM(completes), 0) AS c FROM xp_events "
            "WHERE created_at >= ? AND created_at < ?", (fmt(start), fmt(end)),
        ).fetchone()["c"]
        days = self.conn.execute(
            "SELECT substr(created_at, 1, 10) AS d, SUM(xp) AS t FROM xp_events "
            "WHERE created_at >= ? AND created_at < ? GROUP BY d ORDER BY t DESC",
            (fmt(start), fmt(end)),
        ).fetchall()
        best_day = None
        if days and days[0]["t"] > 0:
            d = datetime.strptime(days[0]["d"], "%Y-%m-%d")
            best_day = {"label": WEEKDAYS[d.weekday()], "xp": days[0]["t"]}

        week_skill = {r["skill_id"]: r["t"] for r in self.conn.execute(
            "SELECT es.skill_id, SUM(es.xp) AS t FROM xp_event_skills es "
            "JOIN xp_events e ON e.id = es.event_id "
            "WHERE e.created_at >= ? AND e.created_at < ? GROUP BY es.skill_id",
            (fmt(start), fmt(end)),
        )}
        skill_rows = self._skills_at_week_end(end, {k for k, v in week_skill.items() if v > 0})
        before = self._skill_xp_before(start)
        after = self._skill_xp_before(end)
        skills = []
        for r in skill_rows:
            gained = week_skill.get(r["id"], 0)
            lv_before = xprules.level_info(before.get(r["id"], 0), xprules.SKILL_BASE)["level"]
            lv_after = xprules.level_info(after.get(r["id"], 0), xprules.SKILL_BASE)["level"]
            skills.append({"name": r["name"], "icon": r["icon"], "color": r["color"],
                           "xp": gained, "levelsGained": lv_after - lv_before, "level": lv_after})
        skills.sort(key=lambda x: -x["xp"])

        g_before = xprules.level_info(self._total_xp_before(start), xprules.GENERAL_BASE)["level"]
        g_after = xprules.level_info(self._total_xp_before(end), xprules.GENERAL_BASE)["level"]

        log = self.conn.execute(
            "SELECT l.*, b.name, b.icon, b.category, b.attempt, b.key FROM boss_log l "
            "JOIN bosses b ON b.id = l.boss_id WHERE l.week = ? ORDER BY l.id DESC LIMIT 1",
            (fmt(start),),
        ).fetchone()
        battle = None
        if log:
            battle = {
                "name": log["name"], "icon": log["icon"], "category": log["category"],
                "categoryLabel": ("Senhor da guerra" if log["key"] == vdata.LORD["key"]
                                  else bossrules.CATEGORIES[log["category"]][0]),
                "maxHp": log["max_hp"], "damage": min(log["damage"], log["max_hp"]),
                "defeated": bool(log["defeated"]),
            }

        change = None
        if prev_total > 0:
            change = round((xp_total - prev_total) * 100 / prev_total)

        base = {
            "weekLabel": f"{start.strftime('%d/%m')} a {(end - timedelta(days=1)).strftime('%d/%m')}",
            "weekKey": fmt(start),
            "xp": xp_total,
            "prevXp": prev_total,
            "change": change if change is not None else 0,
            "hasChange": change is not None,
            "quests": quests,
            "activeDays": sum(1 for d in days if d["t"] > 0),
            "bestDay": best_day or {},
            "skills": skills,
            "topSkill": skills[0] if skills and skills[0]["xp"] > 0 else {},
            "generalLevelsGained": g_after - g_before,
            "generalLevel": g_after,
            "battle": battle or {},
            "hasBattle": battle is not None,
            "empty": xp_total == 0 and battle is None,
            "achievements": self.achievements_in_week(start, end),
        }
        base.update(self._summary_details(start, end, base))
        return base

    def summary_pending(self, ref: datetime | None = None) -> bool:
        ref = ref or now()
        start = monday_of(ref) - timedelta(weeks=1)
        if self.get_setting("summary_seen", "") >= fmt(start):
            return False
        s = self.weekly_summary(ref)
        return not s["empty"]

    def mark_summary_seen(self, ref: datetime | None = None):
        start = monday_of(ref or now()) - timedelta(weeks=1)
        self.set_setting("summary_seen", fmt(start))

    # ---------- vilarejo: ouro e pedidos ----------
    def gold_earned(self) -> int:
        missions = self.conn.execute("SELECT COALESCE(SUM(gold), 0) AS t FROM xp_events").fetchone()["t"]
        beaten = self.conn.execute(
            "SELECT COUNT(*) AS c FROM minions WHERE defeated_at IS NOT NULL").fetchone()["c"]
        return missions + beaten * bossrules.MINION_GOLD

    def gold_delivered(self) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS t FROM gold_deliveries").fetchone()["t"]

    def gold_balance(self) -> int:
        return self.gold_earned() - self.gold_delivered()

    def _avg_daily_gold(self, ref: datetime | None = None) -> float:
        since = midnight(ref or now()) - timedelta(days=14)
        rows = self.conn.execute(
            "SELECT substr(created_at, 1, 10) AS d, SUM(gold) AS t FROM xp_events "
            "WHERE created_at >= ? GROUP BY d HAVING t > 0", (fmt(since),),
        ).fetchall()
        if not rows:
            return DEFAULT_DAILY_GOLD
        return max(10.0, sum(r["t"] for r in rows) / len(rows))

    def _cost(self, days: float, ref=None) -> int:
        return max(15, int(math.ceil(days * self._avg_daily_gold(ref) / 5.0)) * 5)

    def main_chapters_done(self) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) AS c FROM village_requests WHERE kind = 'main' AND completed_at IS NOT NULL"
        ).fetchone()["c"]

    def _active(self, kinds) -> list:
        marks = ",".join("?" * len(kinds))
        return self.conn.execute(
            f"SELECT * FROM village_requests WHERE completed_at IS NULL AND kind IN ({marks}) ORDER BY id",
            list(kinds),
        ).fetchall()

    def _create_request(self, kind, key, chapter, title, giver, story, change, icon,
                        category, size, cost, ref=None):
        self.conn.execute(
            "INSERT INTO village_requests(kind, key, chapter, title, giver, story, change, icon, "
            "category, size, cost, created_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (kind, key, chapter, title, giver, story, change, icon, category, size, cost,
             fmt(ref or now())),
        )

    def main_locked(self) -> bool:
        """O festival (último capítulo) só abre depois de derrotar o Lorde."""
        return (self.main_chapters_done() == len(vdata.MAIN_CHAPTERS) - 1
                and not self.lord_defeated())

    def ensure_village(self, ref: datetime | None = None, rng=None) -> None:
        rng = rng or random
        changed = False
        # missão principal
        if not self._active(("main", "post")):
            done = self.main_chapters_done()
            if done < len(vdata.MAIN_CHAPTERS):
                if not self.main_locked():
                    ch, act, title, giver, story, days, change, icon = vdata.MAIN_CHAPTERS[done]
                    self._create_request("main", f"cap-{ch}", ch, title, giver, story, change,
                                         icon, vdata.ACTS[act], "", self._cost(days, ref), ref)
                    changed = True
            else:
                post_done = self.conn.execute(
                    "SELECT COUNT(*) AS c FROM village_requests WHERE kind = 'post' "
                    "AND completed_at IS NOT NULL").fetchone()["c"]
                if post_done < len(vdata.POST_CAMPAIGN):
                    title, giver, story, days, change, icon = vdata.POST_CAMPAIGN[post_done]
                    self._create_request("post", f"post-{post_done + 1}", 0, title, giver, story,
                                         change, icon, "Depois da campanha", "",
                                         self._cost(days, ref), ref)
                    changed = True
        # secundárias
        active = self._active(("side",))
        missing = SIDE_ACTIVE - len(active)
        if missing > 0:
            recent = {r["key"] for r in self.conn.execute(
                "SELECT key FROM village_requests WHERE kind = 'side' "
                "ORDER BY id DESC LIMIT ?", (SIDE_COOLDOWN,))}
            pool = [q for q in vdata.SIDE_QUESTS if q[0] not in recent]
            if len(pool) < missing:
                taken = {r["key"] for r in active}
                pool = [q for q in vdata.SIDE_QUESTS if q[0] not in taken]
            for q in rng.sample(pool, min(missing, len(pool))):
                key, cat, title, giver, story, size = q
                label, icon = vdata.SIDE_CATEGORIES[cat]
                self._create_request("side", key, 0, title, giver, story, "", icon, label, size,
                                     self._cost(vdata.SIZE_DAYS[size], ref), ref)
                changed = True
        if changed:
            self.conn.commit()

    def _delivered(self, request_id: int) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS t FROM gold_deliveries WHERE request_id = ?",
            (request_id,),
        ).fetchone()["t"]

    def _request_dict(self, r, balance: int) -> dict:
        delivered = self._delivered(r["id"])
        remaining = max(0, r["cost"] - delivered)
        return {
            "id": r["id"],
            "kind": r["kind"],
            "chapter": r["chapter"],
            "title": r["title"],
            "giver": r["giver"],
            "story": r["story"],
            "change": r["change"],
            "icon": r["icon"],
            "category": r["category"],
            "size": r["size"],
            "sizeLabel": {"P": "1 dia", "M": "2 dias"}.get(r["size"], ""),
            "cost": r["cost"],
            "delivered": delivered,
            "remaining": remaining,
            "progress": delivered / r["cost"] if r["cost"] else 0,
            "canComplete": 0 < remaining <= balance,
            "completedAt": (datetime.strptime(r["completed_at"], "%Y-%m-%d %H:%M:%S")
                            .strftime("%d/%m/%Y") if r["completed_at"] else ""),
        }

    def deliver(self, request_id: int, amount: int, ref: datetime | None = None) -> dict | None:
        """Entrega ouro do cofre num pedido. Retorna o resumo ou None se nada foi entregue."""
        r = self.conn.execute(
            "SELECT * FROM village_requests WHERE id = ? AND completed_at IS NULL", (request_id,)
        ).fetchone()
        if r is None:
            return None
        remaining = r["cost"] - self._delivered(request_id)
        give = min(int(amount), remaining, self.gold_balance())
        if give <= 0:
            return None
        when = fmt(ref or now())
        self.conn.execute(
            "INSERT INTO gold_deliveries(request_id, amount, created_at) VALUES(?, ?, ?)",
            (request_id, give, when),
        )
        completed = give >= remaining
        if completed:
            self.conn.execute("UPDATE village_requests SET completed_at = ? WHERE id = ?",
                              (when, request_id))
        self.conn.commit()
        return {"amount": give, "completed": completed, "kind": r["kind"], "title": r["title"],
                "icon": r["icon"], "change": r["change"], "chapter": r["chapter"]}

    def village(self, ref: datetime | None = None) -> dict:
        balance = self.gold_balance()
        main_rows = self._active(("main", "post"))
        main = self._request_dict(main_rows[0], balance) if main_rows else {}
        sides = [self._request_dict(r, balance) for r in self._active(("side",))]
        chron = [self._request_dict(r, balance) for r in self.conn.execute(
            "SELECT * FROM village_requests WHERE completed_at IS NOT NULL "
            "ORDER BY completed_at DESC, id DESC LIMIT 100")]
        done_main = self.main_chapters_done()
        side_done = self.conn.execute(
            "SELECT COUNT(*) AS c FROM village_requests WHERE kind = 'side' AND completed_at IS NOT NULL"
        ).fetchone()["c"]
        ready = [x for x in ([main] if main else []) + sides if x["canComplete"]]
        return {
            "balance": balance,
            "earned": self.gold_earned(),
            "main": main,
            "hasMain": bool(main),
            "mainLocked": self.main_locked(),
            "chaptersDone": done_main,
            "chaptersTotal": len(vdata.MAIN_CHAPTERS),
            "campaignDone": done_main >= len(vdata.MAIN_CHAPTERS),
            "sides": sides,
            "sidesDone": side_done,
            "chronicles": chron,
            "readyCount": len(ready),
            "readyTitle": ready[0]["title"] if ready else "",
            "captainsDefeated": self.captains_defeated(),
            "lordDefeated": self.lord_defeated(),
        }

    # ---------- conquistas ----------
    def achievement_metrics(self, ref: datetime | None = None) -> dict:
        """Todas as métricas que as conquistas usam, calculadas do histórico."""
        m = {}
        ev = self.conn.execute(
            """
            SELECT e.id, e.xp, e.created_at, e.completes, e.task_id,
                   COALESCE(t.difficulty, '') AS difficulty, COALESCE(t.recurrence, '') AS recurrence,
                   COALESCE(t.target, 0) AS target
            FROM xp_events e LEFT JOIN tasks t ON t.id = e.task_id
            ORDER BY e.created_at, e.id
            """
        ).fetchall()
        done = [e for e in ev if e["completes"]]
        m["missions"] = len(done)
        total = sum(e["xp"] for e in ev)
        m["total_xp"] = total
        m["general_level"] = xprules.level_info(total, xprules.GENERAL_BASE)["level"]
        m["epic_missions"] = sum(1 for e in done if e["difficulty"] == "epic")
        m["hard_missions"] = sum(1 for e in done if e["difficulty"] == "hard")
        m["progress_missions"] = sum(1 for e in done if e["target"] > 0)
        m["weekly_missions"] = sum(1 for e in done if e["recurrence"] == "weekly")
        m["once_missions"] = sum(1 for e in done if e["recurrence"] == "once")

        daily = {}
        for e in ev:
            d = e["created_at"][:10]
            daily[d] = daily.get(d, 0) + e["xp"]
        m["best_day_xp"] = max(daily.values(), default=0)
        days = sorted(date.fromisoformat(d) for d, x in daily.items() if x > 0)
        dayset = set(days)
        m["active_days"] = len(days)

        def longest_run(sorted_dates, step):
            best = cur = 0
            prev = None
            for d in sorted_dates:
                cur = cur + 1 if prev is not None and (d - prev).days == step else 1
                best = max(best, cur)
                prev = d
            return best

        m["best_streak"] = longest_run(days, 1)
        mondays = sorted({d - timedelta(days=d.weekday()) for d in days})
        m["best_week_streak"] = longest_run(mondays, 7)
        m["perfect_weeks"] = sum(
            1 for mo in mondays if all(mo + timedelta(days=i) in dayset for i in range(7)))
        months = {}
        for d in days:
            months.setdefault((d.year, d.month), set()).add(d.day)
        import calendar
        m["perfect_months"] = sum(
            1 for (y, mo), ds in months.items() if len(ds) == calendar.monthrange(y, mo)[1])

        # diárias
        dailies = self.conn.execute(
            "SELECT id, created_at, archived, archived_at FROM tasks WHERE recurrence = 'daily'").fetchall()
        by_day = {}
        task_days = {}
        for e in done:
            if e["recurrence"] == "daily":
                d = date.fromisoformat(e["created_at"][:10])
                by_day.setdefault(d, set()).add(e["task_id"])
                task_days.setdefault(e["task_id"], set()).add(d)
        sched = self._schedules()
        count = 0
        for d in days:
            required = [t["id"] for t in dailies
                        if self._daily_required(t, d, task_days.get(t["id"], set()), sched.get(t["id"]))]
            if required and all(t in by_day.get(d, set()) for t in required):
                count += 1
        m["all_dailies_days"] = count
        def task_streak(task_id, ds):
            """Sequência contando só os dias em que a missão valia: academia seg/qua/sex
            feita nos três dias é sequência de 3. Feita num dia que não é dela não conta
            nem quebra."""
            hist = sched.get(task_id)
            best = cur = 0
            d, last = min(ds), max(ds)
            while d <= last:
                if on_weekday(self._mask_on(hist, d), d):
                    cur = cur + 1 if d in ds else 0
                    best = max(best, cur)
                d += timedelta(days=1)
            return best
        m["best_task_streak"] = max((task_streak(k, ds) for k, ds in task_days.items()), default=0)
        m["early_missions"] = sum(1 for e in done if int(e["created_at"][11:13]) < 8)

        # skills. Nível mais alto, skills no 5 e level ups contam também as skills
        # excluídas (o que foi conquistado não volta). "Todas as skills nesse nível"
        # olha só as skills atuais.
        skills = self.skills()
        all_levels = [xprules.level_info(r["t"], xprules.SKILL_BASE)["level"] for r in self.conn.execute(
            "SELECT s.id, COALESCE(SUM(es.xp), 0) AS t FROM skills s "
            "LEFT JOIN xp_event_skills es ON es.skill_id = s.id GROUP BY s.id")]
        m["max_skill_level"] = max(all_levels, default=0)
        m["skills_lv5"] = sum(1 for l in all_levels if l >= 5)
        m["min_skill_level"] = min((s["level"] for s in skills), default=0)
        m["skill_levelups"] = sum(l - 1 for l in all_levels)
        es = self.conn.execute(
            "SELECT es.event_id, es.skill_id, es.xp, e.created_at, e.completes FROM xp_event_skills es "
            "JOIN xp_events e ON e.id = es.event_id").fetchall()
        per_event = {}
        week_skill = {}
        week_skills_set = {}
        for r in es:
            per_event[r["event_id"]] = per_event.get(r["event_id"], 0) + 1
            d = date.fromisoformat(r["created_at"][:10])
            mo = d - timedelta(days=d.weekday())
            week_skill[(r["skill_id"], mo)] = week_skill.get((r["skill_id"], mo), 0) + r["xp"]
            if r["xp"] > 0:
                week_skills_set.setdefault(mo, set()).add(r["skill_id"])
        m["multi_missions"] = sum(1 for e in done if per_event.get(e["id"], 0) > 1)
        m["best_skill_week"] = max(week_skill.values(), default=0)
        # semana com XP em todas as skills que existiam no fim daquela semana
        skill_rows = self.conn.execute("SELECT id, archived, archived_at, created_at FROM skills").fetchall()
        def required_skills(mo):
            end_s = fmt(datetime.combine(mo + timedelta(days=7), datetime.min.time()))
            return {r["id"] for r in skill_rows
                    if self._active_until(r) is None or self._active_until(r) >= end_s}
        m["all_skills_weeks"] = sum(
            1 for mo, st in week_skills_set.items() if (req := required_skills(mo)) and req <= st)
        m["created_skill"] = 1 if self.conn.execute(
            "SELECT COUNT(*) AS c FROM skills").fetchone()["c"] > len(DEFAULT_SKILLS) else 0

        # chefes
        beaten = self.conn.execute(
            "SELECT * FROM bosses WHERE defeated_at IS NOT NULL").fetchall()
        lord = vdata.LORD["key"]
        m["bosses_defeated"] = len(beaten)
        m["captains_defeated"] = sum(1 for b in beaten if b["key"] in vdata.CAPTAIN_KEYS)
        m["legendaries_defeated"] = sum(1 for b in beaten if b["category"] == "epic")
        m["distinct_bosses"] = len({b["key"] for b in beaten if b["key"] != lord})
        m["persistent_wins"] = sum(1 for b in beaten if b["attempt"] > 1)

        def dt(x):
            return datetime.strptime(x, "%Y-%m-%d %H:%M:%S")

        m["quick_win"] = 1 if any((dt(b["defeated_at"]) - dt(b["week"])).days < 3 for b in beaten) else 0
        m["all_categories"] = 1 if {"easy", "medium", "hard", "epic"} <= {
            b["category"] for b in beaten if b["key"] != lord} else 0
        m["lord_defeated"] = 1 if any(b["key"] == lord for b in beaten) else 0
        results = {r["week"]: bool(r["defeated"]) for r in self.conn.execute(
            "SELECT week, defeated FROM boss_log")}
        for b in beaten:
            results[b["week"]] = True
        won_weeks = sorted(dt(w).date() for w, ok in results.items() if ok)
        m["best_boss_streak"] = longest_run(won_weeks, 7)
        m["last_minute"] = 1 if any(
            dt(b["defeated_at"]).weekday() == 6 and dt(b["defeated_at"]).hour >= 22 for b in beaten) else 0
        m["epic_finisher"] = 1 if self.get_setting("epic_finisher", "0") == "1" else 0

        # Pedravale
        sides = self.conn.execute(
            "SELECT category, COUNT(*) AS c FROM village_requests "
            "WHERE kind = 'side' AND completed_at IS NOT NULL GROUP BY category").fetchall()
        per_cat = {r["category"]: r["c"] for r in sides}
        m["sides_done"] = sum(per_cat.values())
        m["min_side_category"] = min(
            (per_cat.get(label, 0) for label, _ in vdata.SIDE_CATEGORIES.values()), default=0)
        m["gold_earned"] = self.gold_earned()
        best_balance = max(int(self.get_setting("max_balance", "0")), self.gold_balance())
        if str(best_balance) != self.get_setting("max_balance", "0"):
            self.set_setting("max_balance", str(best_balance))
        m["max_balance"] = best_balance
        ch = self.main_chapters_done()
        m["act1"] = 1 if ch >= 4 else 0
        m["act2"] = 1 if ch >= 8 else 0
        m["act3"] = 1 if ch >= 12 else 0
        m["campaign_done"] = 1 if ch >= len(vdata.MAIN_CHAPTERS) else 0
        m["post_done"] = 1 if self.conn.execute(
            "SELECT COUNT(*) AS c FROM village_requests WHERE kind = 'post' AND completed_at IS NOT NULL"
        ).fetchone()["c"] >= len(vdata.POST_CAMPAIGN) else 0

        # secretas
        m["night_owl"] = 1 if any(int(e["created_at"][11:13]) < 4 for e in done) else 0
        m["comeback"] = 1 if any((b - a).days >= 8 for a, b in zip(days, days[1:])) else 0
        m["legendary_day"] = 1 if m["best_day_xp"] >= 1000 else 0
        return m

    def _stored_tiers(self) -> dict:
        return {r["key"]: r for r in self.conn.execute("SELECT * FROM achievements")}

    def sync_achievements(self, ref: datetime | None = None) -> list[dict]:
        """Atualiza os níveis das conquistas e devolve o que acabou de ser desbloqueado.

        Na primeira vez, desbloqueia tudo o que o histórico já merece sem avisar.
        """
        metrics = self.achievement_metrics(ref)
        tiers = {}
        for num, key, cat, name, desc, metric, limits, title, icon in ach.ACHIEVEMENTS:
            if metric in ("collector", "any_diamond"):
                continue
            tiers[key] = ach.tier_for(metrics.get(metric, 0), limits)
        tiers["colecionador"] = 1 if sum(1 for t in tiers.values() if t > 0) >= 25 else 0
        tiers["diamante"] = 1 if any(
            tiers[a[1]] >= 7 for a in ach.ACHIEVEMENTS if a[6] is not None) else 0

        first_run = self.get_setting("achievements_init", "") != "1"
        stored = self._stored_tiers()
        when = fmt(ref or now())
        unlocked = []
        for a in ach.ACHIEVEMENTS:
            key, limits = a[1], a[6]
            new = tiers.get(key, 0)
            old = stored[key]["tier"] if key in stored else 0
            if new <= old:
                continue
            self.conn.execute(
                "INSERT INTO achievements(key, tier, updated_at, retro) VALUES(?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET tier = excluded.tier, updated_at = excluded.updated_at, "
                "retro = excluded.retro",
                (key, new, when, 1 if first_run else 0),
            )
            if not first_run:
                unlocked.append(self._achievement_dict(a, new, metrics, when, False)
                                | {"newTitle": ach.title_unlocked(new, limits)
                                   and not ach.title_unlocked(old, limits)})
        if first_run:
            self.set_setting("achievements_init", "1", commit=False)
        self.conn.commit()
        self._last_metrics = metrics
        return unlocked

    def _achievement_dict(self, a, tier, metrics, updated_at, retro) -> dict:
        num, key, cat, name, desc, metric, limits, title, icon = a
        secret = cat == "secretas"
        value = metrics.get(metric, 0) if metric not in ("collector", "any_diamond") else tier
        if limits:
            nxt = limits[tier] if tier < 7 else None
            prev = limits[tier - 1] if tier > 0 else 0
            progress = 1.0 if nxt is None else max(0.0, min(1.0, (value - prev) / (nxt - prev)))
        else:
            nxt, progress = None, float(tier)
        return {
            "number": num, "key": key, "category": cat, "name": name, "desc": desc, "icon": icon,
            "tier": tier, "tiered": limits is not None,
            "tierName": ach.TIER_NAMES[tier - 1] if (tier and limits) else ("Desbloqueada" if tier else ""),
            "tierColor": ach.TIER_COLORS[tier - 1] if (tier and limits) else ("#fbbf24" if tier else "#3a4170"),
            "value": value, "next": nxt if nxt is not None else 0, "hasNext": nxt is not None,
            "nextTierName": ach.TIER_NAMES[tier] if (limits and tier < 7) else "",
            "progress": progress, "secret": secret, "hidden": secret and tier == 0,
            "title": title, "titleUnlocked": ach.title_unlocked(tier, limits),
            "diamond": bool(limits) and tier >= 7,
            "unlockedAt": (datetime.strptime(updated_at, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y")
                           if updated_at and tier else ""),
            "retro": bool(retro),
        }

    def achievements_view(self) -> dict:
        metrics = getattr(self, "_last_metrics", None) or self.achievement_metrics()
        stored = self._stored_tiers()
        items = []
        for a in ach.ACHIEVEMENTS:
            r = stored.get(a[1])
            items.append(self._achievement_dict(a, r["tier"] if r else 0, metrics,
                                                r["updated_at"] if r else "", r["retro"] if r else 0))
        cats = []
        for key, label, icon in ach.CATEGORIES:
            group = [i for i in items if i["category"] == key]
            cats.append({"key": key, "label": label, "icon": icon, "items": group,
                         "unlocked": sum(1 for i in group if i["tier"] > 0), "total": len(group)})
        titles = [{"key": i["key"], "title": i["title"], "from": i["name"], "diamond": i["diamond"]}
                  for i in items if i["titleUnlocked"]]
        return {
            "categories": cats,
            "unlocked": sum(1 for i in items if i["tier"] > 0),
            "total": len(items),
            "diamonds": sum(1 for i in items if i["diamond"]),
            "titles": titles,
        }

    def equipped_title(self, level: int) -> tuple[str, bool]:
        key = self.get_setting("equipped_title", "")
        if key and key in ach.BY_KEY:
            r = self.conn.execute("SELECT tier FROM achievements WHERE key = ?", (key,)).fetchone()
            a = ach.BY_KEY[key]
            if r and ach.title_unlocked(r["tier"], a[6]):
                return a[7], bool(a[6]) and r["tier"] >= 7
        return xprules.title_for_level(level), False

    def achievements_in_week(self, start: datetime, end: datetime) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) AS c FROM achievements WHERE retro = 0 AND updated_at >= ? AND updated_at < ?",
            (fmt(start), fmt(end)),
        ).fetchone()["c"]

    # ---------- resumo detalhado ----------
    PERIODS = [("Madrugada", 0, 5), ("Manhã", 5, 12), ("Tarde", 12, 18), ("Noite", 18, 24)]
    WEEKDAY_SHORT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

    def _summary_details(self, start: datetime, end: datetime, base: dict) -> dict:
        S, E = fmt(start), fmt(end)
        events = self.conn.execute(
            "SELECT e.*, COALESCE(t.recurrence, '') AS recurrence FROM xp_events e "
            "LEFT JOIN tasks t ON t.id = e.task_id WHERE e.created_at >= ? AND e.created_at < ?",
            (S, E),
        ).fetchall()

        # ritmo por dia e por horário
        by_day = [0] * 7
        by_period = [0] * len(self.PERIODS)
        for e in events:
            dt_ = datetime.strptime(e["created_at"], "%Y-%m-%d %H:%M:%S")
            by_day[dt_.weekday()] += e["xp"]
            for i, (_, a, b) in enumerate(self.PERIODS):
                if a <= dt_.hour < b:
                    by_period[i] += e["xp"]
        total = sum(by_day)
        rhythm_days = [{"label": self.WEEKDAY_SHORT[i], "xp": by_day[i]} for i in range(7)]
        rhythm_periods = [{"label": p[0], "xp": by_period[i],
                           "pct": round(by_period[i] * 100 / total) if total else 0}
                          for i, p in enumerate(self.PERIODS)]

        # missões mais feitas
        counts = {}
        for e in events:
            if e["completes"] and e["task_id"]:
                counts[(e["task_id"], e["title"])] = counts.get((e["task_id"], e["title"]), 0) + 1
        top_missions = [{"title": t, "count": c}
                        for (tid, t), c in sorted(counts.items(), key=lambda kv: -kv[1])[:3]]

        # diárias mais puladas
        skipped = []
        sched = self._schedules()
        week_days = [(start + timedelta(days=i)).date() for i in range((end - start).days)]
        for t in self.conn.execute(
                "SELECT id, title, created_at, archived, archived_at FROM tasks WHERE recurrence = 'daily'"):
            done_days = {date.fromisoformat(e["created_at"][:10]) for e in events
                         if e["task_id"] == t["id"] and e["completes"]}
            required = [d for d in week_days
                        if self._daily_required(t, d, done_days, sched.get(t["id"]))]
            possible = len(required)
            if possible == 0:
                continue
            # feita em outro dia da semana também vale (trocou a academia de segunda pra terça)
            done = min(possible, len(done_days & set(week_days)))
            if done < possible:
                skipped.append({"title": t["title"], "done": done, "possible": possible,
                                "pct": round(done * 100 / possible)})
        skipped.sort(key=lambda x: (x["pct"], -x["possible"]))
        skipped = skipped[:3]

        # skills: esta semana x semana anterior
        def skill_week(a, b):
            return {r["skill_id"]: r["t"] for r in self.conn.execute(
                "SELECT es.skill_id, SUM(es.xp) AS t FROM xp_event_skills es "
                "JOIN xp_events e ON e.id = es.event_id "
                "WHERE e.created_at >= ? AND e.created_at < ? GROUP BY es.skill_id", (fmt(a), fmt(b)))}
        cur_w = skill_week(start, end)
        prev_w = skill_week(start - timedelta(weeks=1), start)
        skills_cmp = []
        for sk in self._skills_at_week_end(end, {k for k, v in cur_w.items() if v > 0}):
            c, p = cur_w.get(sk["id"], 0), prev_w.get(sk["id"], 0)
            skills_cmp.append({"name": sk["name"], "icon": sk["icon"], "color": sk["color"],
                               "xp": c, "prev": p, "delta": c - p})
        skills_cmp.sort(key=lambda x: -x["xp"])
        idle = [x for x in skills_cmp if x["xp"] == 0]

        # vila
        gold_week = sum(e["gold"] for e in events)
        delivered = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS t FROM gold_deliveries WHERE created_at >= ? AND created_at < ?",
            (S, E)).fetchone()["t"]
        reqs = self.conn.execute(
            "SELECT kind, title, chapter FROM village_requests WHERE completed_at >= ? AND completed_at < ? "
            "ORDER BY completed_at", (S, E)).fetchall()
        mains = [r for r in reqs if r["kind"] == "main"]
        chapters = [f"Capítulo {r['chapter']}: {r['title']}" for r in mains]
        sides = sum(1 for r in reqs if r["kind"] == "side")

        # conquistas da semana
        ach_rows = self.conn.execute(
            "SELECT key, tier FROM achievements WHERE retro = 0 AND updated_at >= ? AND updated_at < ?",
            (S, E)).fetchall()
        ach_list = []
        for r in ach_rows:
            a = ach.BY_KEY.get(r["key"])
            if a:
                tier = ach.TIER_NAMES[r["tier"] - 1] if a[6] else ""
                ach_list.append({"name": a[3], "icon": a[8], "tier": tier,
                                 "color": ach.TIER_COLORS[r["tier"] - 1] if a[6] else "#fbbf24"})

        # recordes pra os destaques
        weekly_best_before = 0
        first_row = self.conn.execute("SELECT MIN(created_at) AS m FROM xp_events").fetchone()["m"]
        if first_row:
            w = monday_of(datetime.strptime(first_row, "%Y-%m-%d %H:%M:%S"))
            while w < start:
                weekly_best_before = max(weekly_best_before, self._week_xp(w))
                w += timedelta(weeks=1)
        streak_end = 0
        day = (end - timedelta(days=1)).date()
        daily = self.daily_xp(day - timedelta(days=400))
        while daily.get(day.strftime("%Y-%m-%d"), 0) > 0:
            streak_end += 1
            day -= timedelta(days=1)

        # ---------- destaques (o app escolhe os mais interessantes) ----------
        cands = []
        xp = base["xp"]
        if xp > 0 and xp > weekly_best_before and weekly_best_before > 0:
            cands.append((100, "🏆", f"{xp} XP", "Sua melhor semana até agora"))
        if base["hasChange"] and base["change"] >= 15:
            cands.append((80 + min(base["change"], 100) / 10, "📈", f"+{base['change']}%",
                          f"Mais XP que a semana anterior ({base['prevXp']} → {xp})"))
        if base["activeDays"] == 7:
            cands.append((90, "💯", "7 de 7", "Semana perfeita: XP todos os dias"))
        if base.get("hasBattle") and base["battle"].get("defeated"):
            cands.append((85, base["battle"]["icon"], "Vitória", f"{base['battle']['name']} foi derrotado"))
        top = base.get("topSkill") or {}
        if top.get("levelsGained", 0) > 0:
            n = top["levelsGained"]
            cands.append((75 + n, top["icon"], f"Nível {top['level']}",
                          f"{top['name']} subiu {n} nível" + ("" if n == 1 else "is")))
        elif top.get("xp", 0) > 0:
            cands.append((40, top["icon"], f"+{top['xp']} XP", f"{top['name']} foi a estrela da semana"))
        if base["generalLevelsGained"] > 0:
            cands.append((78, "👑", f"Nível {base['generalLevel']}", "Você subiu de nível geral"))
        if total > 0:
            pi = max(range(len(by_period)), key=lambda i: by_period[i])
            pct = round(by_period[pi] * 100 / total)
            if pct >= 45:
                emoji = ["🌙", "🌅", "☀️", "🌆"][pi]
                cands.append((55 + pct / 10, emoji, f"{pct}%",
                              f"do seu XP veio de {self.PERIODS[pi][0].lower()}"))
        if streak_end >= 5:
            cands.append((60 + min(streak_end, 30), "🔥", f"{streak_end} dias", "de sequência com XP"))
        if chapters:
            cands.append((82, "📜", f"Capítulo {mains[-1]['chapter']}",
                          "da campanha de Pedravale concluído"))
        if sides >= 2:
            cands.append((50 + sides, "🤝", f"{sides} pedidos", "dos moradores atendidos"))
        if ach_list:
            cands.append((65 + len(ach_list), "🏅", f"{len(ach_list)}",
                          "conquista nova" if len(ach_list) == 1 else "conquistas novas"))
        if gold_week > 0:
            cands.append((30, "🪙", f"+{gold_week}", "de ouro ganho"))
        # garantias, pra sempre ter pelo menos 3 cards
        cands.append((20, "✨", f"{xp} XP", "ganhos na semana"))
        cands.append((15, "📜", f"{base['quests']}", "missões concluídas"))
        cands.append((10, "📅", f"{base['activeDays']}/7", "dias ativos"))
        seen, highlights = set(), []
        for sc, icon, big, text in sorted(cands, key=lambda c: -c[0]):
            if text in seen:
                continue
            seen.add(text)
            highlights.append({"icon": icon, "big": big, "text": text})
            if len(highlights) == 4:
                break

        # ---------- sugestão de foco (convite, nunca bronca) ----------
        if idle:
            focus = {"icon": idle[0]["icon"],
                     "text": f"{idle[0]['name']} ficou quietinho essa semana. "
                             f"Que tal uma missão de {idle[0]['name']} amanhã?"}
        elif skipped and skipped[0]["pct"] <= 60:
            sk = skipped[0]
            goal = min(sk["possible"], sk["done"] + 2)
            focus = {"icon": "🎯",
                     "text": f"\"{sk['title']}\" saiu {sk['done']} de {sk['possible']} dias. "
                             f"Bora tentar {goal} essa semana?"}
        elif base["activeDays"] == 7:
            focus = {"icon": "🌟", "text": "Semana redonda! Que tal encarar uma missão Épica pra variar?"}
        elif base["activeDays"] >= 4:
            focus = {"icon": "📅", "text": f"Foram {base['activeDays']} dias ativos. "
                                         f"Que tal buscar {base['activeDays'] + 1} essa semana?"}
        else:
            focus = {"icon": "🌱", "text": "Recomeçar faz parte. Uma missão fácil por dia já mantém a chama acesa."}

        return {
            "highlights": highlights,
            "topMissions": top_missions,
            "skipped": skipped,
            "rhythmDays": rhythm_days,
            "rhythmPeriods": rhythm_periods,
            "rhythmMax": max(by_day) if by_day else 0,
            "skillsCompare": skills_cmp,
            "idleSkills": [x["name"] for x in idle],
            "village": {"goldEarned": gold_week, "goldDelivered": delivered,
                        "chapters": chapters, "sides": sides},
            "achievementList": ach_list,
            "focus": focus,
        }

    def summary_archive(self, ref: datetime | None = None) -> list[dict]:
        """Semanas passadas com atividade, da mais recente pra mais antiga."""
        this_monday = monday_of(ref or now())
        first = self.conn.execute("SELECT MIN(created_at) AS m FROM xp_events").fetchone()["m"]
        if not first:
            return []
        w = monday_of(datetime.strptime(first, "%Y-%m-%d %H:%M:%S"))
        logs = {r["week"]: r for r in self.conn.execute(
            "SELECT l.week, l.defeated, b.icon, b.name FROM boss_log l JOIN bosses b ON b.id = l.boss_id")}
        out = []
        while w < this_monday:
            xp = self._week_xp(w)
            log = logs.get(fmt(w))
            if xp > 0 or log:
                out.append({
                    "start": w.strftime("%Y-%m-%d"),
                    "label": f"{w.strftime('%d/%m')} a {(w + timedelta(days=6)).strftime('%d/%m')}",
                    "xp": xp,
                    "bossIcon": log["icon"] if log else "",
                    "bossName": log["name"] if log else "",
                    "bossDefeated": bool(log["defeated"]) if log else False,
                    "hasBoss": log is not None,
                })
            w += timedelta(weeks=1)
        return list(reversed(out))
