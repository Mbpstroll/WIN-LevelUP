"""Recados do Bardo UP: cada texto finalizado vira XP na skill Inglês, uma vez só."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import json
import os
import shutil
import sys
import tempfile
import unittest
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import inbox_reader
from levelup import xp as xprules
from levelup.db import Database


def recado(**extra):
    data = {
        "version": 1, "id": str(uuid.uuid4()), "created_at": "2026-11-25T19:06:00-03:00",
        "source": "bardo-up", "kind": "texto", "title": "Num café", "minutes": 6.0,
        "level": "B1", "mode": "visivel", "times_finished": 1,
    }
    data.update(extra)
    return data


class TestRegraDeXP(unittest.TestCase):
    def test_examples_from_spec(self):
        def xp(minutes, level, mode, times):
            return xprules.listening_xp(minutes, level, mode, times, medium_mission_xp=50)

        self.assertEqual(xp(6, "B1", "visivel", 1), 20)
        self.assertEqual(xp(6, "B1", "escondido", 1), 30)
        self.assertEqual(xp(45, "C1", "visivel", 1), 175)
        self.assertEqual(xp(6, "B1", "visivel", 2), 2)

    def test_minimum_one(self):
        self.assertEqual(xprules.listening_xp(0.1, "A1", "visivel", 2, medium_mission_xp=50), 1)

    def test_all_levels(self):
        got = {lv: xprules.listening_xp(15, lv, "visivel", 1, medium_mission_xp=100)
               for lv in ("A1", "A2", "B1", "B2", "C1", "C2")}
        self.assertEqual(got, {"A1": 70, "A2": 85, "B1": 100, "B2": 120, "C1": 140, "C2": 150})

    def test_unknown_level_counts_as_b1(self):
        self.assertEqual(xprules.listening_xp(6, "", "visivel", 1, medium_mission_xp=50), 20)


class TestLeitorDeRecados(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.tmp = Path(tempfile.mkdtemp())
        self.inbox = self.tmp / "levelup-inbox"
        self.inbox.mkdir()
        self.english = self.db.english_skill_id()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def put(self, data, name=None):
        path = self.inbox / (name or f"{data['id']}.json")
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def events(self):
        return self.db.conn.execute(
            "SELECT * FROM xp_events WHERE task_id IS NULL ORDER BY id").fetchall()

    def test_applies_to_english_with_medium_xp(self):
        self.put(recado())
        applied = inbox_reader.process_inbox(self.db, self.inbox)
        self.assertEqual(len(applied), 1)
        (ev,) = self.events()
        # Missão Média do Level UP vale 25 XP: 6 min de B1 visível = 6 x 25/15 = 10
        self.assertEqual(ev["xp"], 10)
        self.assertEqual(ev["skill_id"], self.english)
        self.assertEqual(ev["gold"], xprules.gold_for(10))
        self.assertEqual(ev["completes"], 1)
        self.assertIn("Num café", ev["title"])
        skills = self.db.conn.execute(
            "SELECT skill_id, xp FROM xp_event_skills WHERE event_id = ?", (ev["id"],)).fetchall()
        self.assertEqual([tuple(r) for r in skills], [(self.english, 10)])
        self.assertEqual(list(self.inbox.glob("*.json")), [])

    def test_counts_for_boss_history_and_english_level(self):
        before = self.db.skill_total_xp(self.english)
        self.put(recado(created_at=datetime.now().astimezone().isoformat(timespec="seconds")))
        inbox_reader.process_inbox(self.db, self.inbox)
        self.assertEqual(self.db.skill_total_xp(self.english), before + 10)
        self.assertIn("Num café", self.db.history()[0]["title"])
        self.db.ensure_boss()
        self.assertEqual(self.db.boss()["damage"], 10)

    def test_duplicate_recado_applied_once(self):
        data = recado()
        self.put(data)
        inbox_reader.process_inbox(self.db, self.inbox)
        # o Level UP caiu antes de apagar o arquivo: o mesmo recado aparece de novo
        self.put(data)
        applied = inbox_reader.process_inbox(self.db, self.inbox)
        self.assertEqual(applied, [])
        self.assertEqual(len(self.events()), 1)
        self.assertEqual(list(self.inbox.glob("*.json")), [])

    def test_many_recados(self):
        for _ in range(5):
            self.put(recado())
        applied = inbox_reader.process_inbox(self.db, self.inbox)
        self.assertEqual(len(applied), 5)
        self.assertEqual(len(self.events()), 5)

    def test_uses_created_at(self):
        # finalizado no domingo à noite (horário de Brasília), lido na segunda
        self.put(recado(created_at="2026-11-22T21:30:00-03:00"))
        inbox_reader.process_inbox(self.db, self.inbox)
        (ev,) = self.events()
        local = datetime.fromisoformat("2026-11-22T21:30:00-03:00").astimezone().replace(tzinfo=None)
        self.assertEqual(ev["created_at"], local.strftime("%Y-%m-%d %H:%M:%S"))

    def test_bad_recado_kept(self):
        bad_json = self.inbox / "quebrado.json"
        bad_json.write_text("{ isso não é json", encoding="utf-8")
        future = self.put(recado(version=2))
        missing = self.put(recado(minutes="seis"))
        applied = inbox_reader.process_inbox(self.db, self.inbox)
        self.assertEqual(applied, [])
        self.assertEqual(self.events(), [])
        kept = sorted(p.name for p in (self.inbox / "erros").iterdir())
        self.assertEqual(kept, sorted([bad_json.name, future.name, missing.name]))

    def test_tmp_files_are_ignored(self):
        data = recado()
        self.put(data, name=f"{data['id']}.tmp")  # o Bardo UP ainda está escrevendo
        self.assertEqual(inbox_reader.process_inbox(self.db, self.inbox), [])
        self.assertTrue((self.inbox / f"{data['id']}.tmp").exists())

    def test_missing_inbox_is_fine(self):
        self.assertEqual(inbox_reader.process_inbox(self.db, self.tmp / "nao-existe"), [])

    def test_without_english_skill_recados_wait(self):
        self.db.conn.execute("UPDATE skills SET archived = 1 WHERE id = ?", (self.english,))
        self.db.conn.commit()
        path = self.put(recado())
        self.assertEqual(inbox_reader.process_inbox(self.db, self.inbox), [])
        self.assertTrue(path.exists())

    def test_repeated_text_gets_ten_percent(self):
        self.put(recado(times_finished=2))
        inbox_reader.process_inbox(self.db, self.inbox)
        (ev,) = self.events()
        self.assertEqual(ev["xp"], 1)  # 10 x 10% = 1

    def test_default_inbox_follows_env(self):
        os.environ["LEVELUP_INBOX"] = str(self.inbox)
        try:
            self.assertEqual(inbox_reader.inbox_dir(), self.inbox)
        finally:
            del os.environ["LEVELUP_INBOX"]
        # versão Windows: sem a variável, a leitura dos recados fica desligada
        self.assertIsNone(inbox_reader.inbox_dir())
        self.assertEqual(inbox_reader.process_inbox(self.db), [])


class TestBackendLeRecados(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QCoreApplication
        from levelup.backend import Backend

        self.app = QCoreApplication.instance() or QCoreApplication([])
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["LEVELUP_INBOX"] = str(self.tmp)
        self.be = Backend(Database(":memory:"))
        self.toasts = []
        self.be.xpGained.connect(lambda *args: self.toasts.append(args))

    def tearDown(self):
        os.environ.pop("LEVELUP_INBOX", None)
        shutil.rmtree(self.tmp)

    def put(self, **extra):
        data = recado(created_at=datetime.now().astimezone().isoformat(timespec="seconds"), **extra)
        (self.tmp / f"{data['id']}.json").write_text(json.dumps(data), encoding="utf-8")

    def test_backend_shows_xp_toast(self):
        self.put()
        self.be.flushNotices()  # a tela carregou: os recados entram na hora
        self.assertEqual(len(self.toasts), 1)
        xp, label, icon, detail, gold, _hit = self.toasts[0]
        self.assertEqual((xp, gold), (10, 5))
        self.assertIn("Num café", detail)
        self.be.checkInbox()  # nada novo: nenhum aviso a mais
        self.assertEqual(len(self.toasts), 1)

    def test_waits_for_the_screen(self):
        # antes da tela carregar, o aviso se perderia: o recado espera
        self.put()
        self.be.checkInbox()
        self.assertEqual(self.toasts, [])
        self.assertEqual(len(list(self.tmp.glob("*.json"))), 1)

    def test_many_recados_one_toast(self):
        for _ in range(3):
            self.put()
        self.be.flushNotices()
        self.assertEqual(len(self.toasts), 1)
        self.assertEqual(self.toasts[0][0], 30)
        self.assertIn("3 textos", self.toasts[0][3])

    def test_daily_minion_takes_damage(self):
        if not self.be.minion:
            self.skipTest("capangas só aparecem de segunda a sexta")
        hits, beaten = [], []
        self.be.minionHit.connect(hits.append)
        self.be.minionDefeated.connect(lambda *a: beaten.append(a))
        self.put()
        self.be.flushNotices()
        self.assertTrue(hits or beaten)


if __name__ == "__main__":
    unittest.main()
