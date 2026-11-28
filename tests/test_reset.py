"""Resetar o progresso: volta pra instalação, guarda as preferências e o Telegram, faz backup antes."""

import os
import random
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup.db import Database, DEFAULT_SKILLS, DEFAULT_TASKS

SEGUNDA = datetime(2026, 11, 23, 9, 0)


def tabelas(db):
    return [r["name"] for r in db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT IN ('settings', 'sqlite_sequence')")]


class TestReset(unittest.TestCase):
    def setUp(self):
        # o reset usa as skills e missões padrão de hoje (não o banco antigo dos outros testes)
        self._seed_env = os.environ.pop("LEVELUP_SEED", None)
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "levelup.db"
        self.db = Database(self.path)
        rng = random.Random(3)
        self.db.ensure_boss(SEGUNDA, rng)
        self.db.ensure_village(SEGUNDA, rng)
        # bastante progresso: missões, skill nova, ouro entregue, preferências
        sid = self.db.add_skill("Teste", "⭐", "#d06a55")
        self.db.add_task("Missão de teste", sid, "epic", "once", 1, "", [])
        for t in self.db.tasks(SEGUNDA):
            self.db.complete_task(t["id"], SEGUNDA)
        self.db.sync_achievements(SEGUNDA)
        req = self.db.village(SEGUNDA)
        pedido = (req.get("main") or {}).get("id") if isinstance(req.get("main"), dict) else None
        if pedido:
            self.db.deliver(pedido, 10, SEGUNDA)
        for k, v in [("player_name", "Miguelito"), ("sound", "0"), ("collapsed_sections", "weekly"),
                     ("telegram_token", "123:abc"), ("telegram_bot", "levelup_bot"),
                     ("telegram_chat_id", "999"), ("telegram_offset", "42"),
                     ("telegram_undo", "[1,2]"), ("telegram_buttons", "{}"),
                     ("equipped_title", "x"), ("summary_seen", "2026-11-16")]:
            self.db.set_setting(k, v)
        self.antes_xp = self.db.conn.execute("SELECT COUNT(*) FROM xp_events").fetchone()[0]

    def tearDown(self):
        if self._seed_env is not None:
            os.environ["LEVELUP_SEED"] = self._seed_env
        self.db.conn.close()
        self.tmp.cleanup()

    def test_volta_pro_estado_da_instalacao(self):
        self.assertGreater(self.antes_xp, 0)
        self.db.reset_progress(SEGUNDA)
        novo = Database(Path(self.tmp.name) / "novo.db")
        try:
            for t in tabelas(novo):
                n_reset = self.db.conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                n_novo = novo.conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                self.assertEqual(n_reset, n_novo, t)
            self.assertEqual([s["name"] for s in self.db.skills()], [s["name"] for s in novo.skills()])
            self.assertEqual(sorted(t["title"] for t in self.db.tasks(SEGUNDA)),
                             sorted(t["title"] for t in novo.tasks(SEGUNDA)))
        finally:
            novo.conn.close()
        self.assertEqual(len(self.db.skills()), len(DEFAULT_SKILLS))
        self.assertEqual(len(self.db.tasks(SEGUNDA)), len(DEFAULT_TASKS))
        # numeração recomeça (ids iguais aos de uma instalação nova)
        self.assertEqual(min(s["id"] for s in self.db.skills()), 1)
        p = self.db.profile()
        self.assertEqual(p["level"], 1)
        self.assertEqual(self.db.gold_balance(), 0)

    def test_guarda_preferencias_e_telegram(self):
        self.db.reset_progress(SEGUNDA)
        g = self.db.get_setting
        self.assertEqual(g("player_name"), "Miguelito")
        self.assertEqual(g("sound"), "0")
        self.assertEqual(g("collapsed_sections"), "weekly")
        self.assertEqual(g("telegram_token"), "123:abc")
        self.assertEqual(g("telegram_bot"), "levelup_bot")
        self.assertEqual(g("telegram_chat_id"), "999")
        self.assertEqual(g("telegram_offset"), "42")   # mensagens antigas não voltam
        for k in ("telegram_undo", "telegram_buttons", "equipped_title", "summary_seen",
                  "achievements_init", "max_balance"):
            self.assertEqual(g(k, "VAZIO"), "VAZIO", k)
        self.assertEqual(g("minions_since"), "2026-11-23")

    def test_backup_tem_tudo_de_antes(self):
        backup = self.db.reset_progress(SEGUNDA)
        self.assertTrue(backup.endswith("levelup.backup-antes-reset-2026-11-23.db"))
        c = sqlite3.connect(backup)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM xp_events").fetchone()[0], self.antes_xp)
        self.assertEqual(c.execute("SELECT value FROM settings WHERE key='equipped_title'").fetchone()[0], "x")
        c.close()
        # segundo reset no mesmo dia não sobrescreve o primeiro backup
        outro = self.db.reset_progress(SEGUNDA)
        self.assertNotEqual(outro, backup)
        self.assertTrue(Path(backup).exists() and Path(outro).exists())

    def test_app_continua_funcionando_depois(self):
        self.db.reset_progress(SEGUNDA)
        rng = random.Random(1)
        self.db.ensure_boss(SEGUNDA, rng)
        self.db.ensure_village(SEGUNDA, rng)
        self.assertEqual(self.db.sync_achievements(SEGUNDA), [])   # nada de conquista "nova" falsa
        t = self.db.tasks(SEGUNDA)[0]
        r = self.db.complete_task(t["id"], SEGUNDA)
        self.assertIsNotNone(r)
        self.assertGreater(self.db.profile()["xp"] if "xp" in self.db.profile() else 1, 0)
        self.assertGreater(self.db.gold_balance(), 0)
        # e o banco reabre normal
        self.db.conn.close()
        self.db = Database(self.path)
        self.assertEqual(len(self.db.skills()), len(DEFAULT_SKILLS))

    def test_se_falhar_nada_e_apagado(self):
        with mock.patch.object(Database, "_seed", side_effect=RuntimeError("falhou")):
            with self.assertRaises(RuntimeError):
                self.db.reset_progress(SEGUNDA)
        n = self.db.conn.execute("SELECT COUNT(*) FROM xp_events").fetchone()[0]
        self.assertEqual(n, self.antes_xp)
        self.assertEqual(self.db.get_setting("equipped_title"), "x")
        self.assertIn("Teste", [s["name"] for s in self.db.skills()])


if __name__ == "__main__":
    unittest.main()
