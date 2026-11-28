"""Diárias que valem só em alguns dias da semana (v1.13.0).

Regras:
- fora do dia, a missão vai pra "Fora do dia" mas ainda dá pra fazer, valendo normal
- só conta como pulada nos dias dela; feita em outro dia da semana compensa
- "Dever cumprido", maior sequência e o raio-x olham só os dias dela
- mudar os dias vale de hoje em diante: o passado continua com os dias antigos
"""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import json
import random
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup.db import Database, weekdays_label, next_day_label, clean_weekdays

SEG = datetime(2026, 11, 16, 8, 0)       # segunda
SEG_QUA_SEX = 0b0010101
TER_QUI = 0b0001010


def dia(n, hora=9):
    return SEG + timedelta(days=n, hours=hora - 8)


def j(x):
    return json.dumps(x, sort_keys=True, default=str, ensure_ascii=False)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = SEG
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.db.ensure_boss(SEG, random.Random(5))
        self.fis = self.db.add_skill("Físico", "💪", "#d06a55")
        self.academia = self.db.add_task("Academia", self.fis, "hard", "daily", weekdays=SEG_QUA_SEX)

    def em(self, quando):
        self.agora = quando

    def missao(self, ref, tid=None):
        tid = tid or self.academia
        return next(t for t in self.db.tasks(ref) if t["id"] == tid)


class TestRotulos(unittest.TestCase):
    def test_nomes_dos_dias(self):
        self.assertEqual(weekdays_label(127), "Diária")
        self.assertEqual(weekdays_label(0), "Diária")              # nenhum dia = todos
        self.assertEqual(weekdays_label(0b0011111), "Seg a Sex")
        self.assertEqual(weekdays_label(0b1100000), "Fim de semana")
        self.assertEqual(weekdays_label(SEG_QUA_SEX), "Seg, Qua, Sex")
        self.assertEqual(weekdays_label(0b0100000), "Sáb")

    def test_quando_volta(self):
        terca = dia(1).date()
        self.assertEqual(next_day_label(SEG_QUA_SEX, terca), "volta amanhã")
        self.assertEqual(next_day_label(SEG_QUA_SEX, dia(5).date()), "volta na segunda")   # sábado
        self.assertEqual(next_day_label(0b0100000, terca), "volta no sábado")
        self.assertEqual(clean_weekdays(0), 127)
        self.assertEqual(clean_weekdays(1024 | 3), 3)


class TestLista(Base):
    def test_fora_do_dia(self):
        t = self.missao(dia(1))                                     # terça
        self.assertFalse(t["scheduledToday"])
        self.assertEqual(t["backLabel"], "volta amanhã")
        self.assertEqual(t["recurrenceLabel"], "Seg, Qua, Sex")
        self.assertEqual(t["weekdays"], SEG_QUA_SEX)
        t = self.missao(dia(2))                                     # quarta
        self.assertTrue(t["scheduledToday"])
        self.assertEqual(t["backLabel"], "")

    def test_diaria_comum_e_outras_continuam_iguais(self):
        todo = self.db.add_task("Alongar", self.fis, "easy", "daily")
        sem = self.db.add_task("Simulado", self.fis, "epic", "weekly")
        for tid in (todo, sem):
            t = self.missao(dia(1), tid)
            self.assertTrue(t["scheduledToday"])
            self.assertEqual(t["backLabel"], "")
        self.assertEqual(self.missao(dia(1), todo)["recurrenceLabel"], "Diária")
        self.assertEqual(self.missao(dia(1), sem)["recurrenceLabel"], "Semanal")

    def test_fazer_fora_do_dia_vale_normal(self):
        r = self.db.complete_task(self.academia, dia(1))             # terça
        self.assertIsNotNone(r)
        self.assertEqual(self.db.total_xp(), 50)
        self.assertEqual(self.db.gold_earned(), 25)
        self.assertTrue(self.missao(dia(1))["done"])
        self.assertFalse(self.missao(dia(2))["done"])                # na quarta reseta como sempre


class TestResumo(Base):
    def pulada(self, semana, visto):
        res = self.db.weekly_summary(visto, start=semana)
        return next(((s["done"], s["possible"]) for s in res["skipped"] if s["title"] == "Academia"), None)

    def test_so_conta_os_dias_dela(self):
        self.db.complete_task(self.academia, dia(0))
        self.db.complete_task(self.academia, dia(2))                 # faltou sexta
        self.assertEqual(self.pulada(SEG, dia(7)), (2, 3))

    def test_trocar_o_dia_compensa(self):
        self.db.complete_task(self.academia, dia(1))                 # terça no lugar de segunda
        self.db.complete_task(self.academia, dia(2))
        self.db.complete_task(self.academia, dia(4))
        self.assertIsNone(self.pulada(SEG, dia(7)))

    def test_nao_passa_de_100(self):
        for d in range(7):
            self.db.complete_task(self.academia, dia(d))
        self.assertIsNone(self.pulada(SEG, dia(7)))


class TestConquistas(Base):
    def test_dever_cumprido_olha_so_os_dias_de_cada_diaria(self):
        self.em(SEG - timedelta(hours=1))
        alongar = self.db.add_task("Alongar", self.fis, "easy", "daily")
        for d in range(7):
            self.db.complete_task(alongar, dia(d))
            if d in (0, 2, 4):
                self.db.complete_task(self.academia, dia(d, 10))
        m = self.db.achievement_metrics(dia(7))
        self.assertEqual(m["all_dailies_days"], 7)                   # antes da 1.13 seriam 3

    def test_sequencia_conta_os_dias_dela(self):
        for semana in range(2):
            for d in (0, 2, 4):
                self.db.complete_task(self.academia, dia(semana * 7 + d))
        self.assertEqual(self.db.achievement_metrics(dia(14))["best_task_streak"], 6)

    def test_falta_no_dia_dela_quebra_a_sequencia(self):
        for d in (0, 2, 7, 9, 11):                                    # faltou a sexta da 1ª semana
            self.db.complete_task(self.academia, dia(d))
        self.assertEqual(self.db.achievement_metrics(dia(14))["best_task_streak"], 3)


class TestRaioX(Base):
    def test_chances_so_nos_dias_dela(self):
        for d in (0, 2, 4):
            self.db.complete_task(self.academia, dia(d))
        x = self.db.skill_xray(self.fis, 7, dia(6, 20))              # segunda a domingo
        it = next(i for i in x["items"] if i["title"] == "Academia")
        self.assertEqual((it["doneDays"], it["possible"]), (3, 3))
        self.assertEqual(it["recurrenceLabel"], "Seg, Qua, Sex")

    def test_feita_a_mais_nao_passa_do_total(self):
        for d in range(7):
            self.db.complete_task(self.academia, dia(d))
        x = self.db.skill_xray(self.fis, 7, dia(6, 20))
        it = next(i for i in x["items"] if i["title"] == "Academia")
        self.assertEqual((it["doneDays"], it["possible"]), (3, 3))


class TestMudarOsDias(Base):
    def test_passado_nao_muda(self):
        self.db.complete_task(self.academia, dia(0))
        self.db.complete_task(self.academia, dia(2))                 # semana 1: 2 de 3
        self.em(dia(8))                                              # terça da semana 2
        antes = j(self.db.weekly_summary(self.agora, start=SEG))
        metricas = self.db.achievement_metrics(self.agora)
        t = self.missao(self.agora)
        self.db.update_task(self.academia, t["title"], self.fis, "hard", "daily", weekdays=TER_QUI)
        self.assertEqual(j(self.db.weekly_summary(self.agora, start=SEG)), antes)
        self.assertEqual(self.db.achievement_metrics(self.agora), metricas)
        # na semana 2: segunda ainda era dia dela; terça e quinta agora são
        res = self.db.weekly_summary(dia(14), start=SEG + timedelta(weeks=1))
        pul = next(s for s in res["skipped"] if s["title"] == "Academia")
        self.assertEqual(pul["possible"], 3)                         # seg (antigo) + ter + qui (novo)
        self.assertTrue(self.missao(self.agora)["scheduledToday"])
        self.assertEqual(self.missao(self.agora)["recurrenceLabel"], "Ter, Qui")

    def test_mudar_duas_vezes_no_mesmo_dia(self):
        self.em(dia(3))
        for mask in (TER_QUI, 0b1000000, TER_QUI):
            self.db.update_task(self.academia, "Academia", self.fis, "hard", "daily", weekdays=mask)
        rows = self.db.conn.execute(
            "SELECT valid_from, weekdays FROM task_schedule WHERE task_id = ? ORDER BY id",
            (self.academia,)).fetchall()
        self.assertEqual([tuple(r) for r in rows], [(SEG.date().isoformat(), SEG_QUA_SEX),
                                                    (dia(3).date().isoformat(), TER_QUI)])

    def test_editar_sem_mandar_os_dias_mantem(self):
        self.db.update_task(self.academia, "Academia pesada", self.fis, "epic", "daily")
        self.assertEqual(self.missao(dia(1))["weekdays"], SEG_QUA_SEX)


class TestMigracaoV8(unittest.TestCase):
    def test_missoes_antigas_ficam_com_todos_os_dias(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            conn = sqlite3.connect(path)
            conn.executescript(dbmod.SCHEMA_V1)
            conn.execute("INSERT INTO skills(name, icon, color, created_at) "
                         "VALUES('Físico', '💪', '#ef4444', '2026-01-01 10:00:00')")
            conn.execute("INSERT INTO tasks(title, skill_id, difficulty, recurrence, created_at) "
                         "VALUES('Treinar', 1, 'hard', 'daily', '2026-01-02 10:00:00')")
            conn.execute("INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) "
                         "VALUES(1, 1, 50, 'Treinar', '2026-01-05 08:00:00')")
            conn.execute("PRAGMA user_version = 1")
            conn.commit()
            conn.close()
            db = Database(path, seed=False)
            try:
                self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], dbmod.SCHEMA_VERSION)
                self.assertTrue((Path(tmp) / "levelup.backup-v1.db").exists())
                self.assertEqual(db.total_xp(), 50)
                row = db.conn.execute("SELECT weekdays FROM tasks").fetchone()
                self.assertEqual(row[0], 127)
                sched = [tuple(r) for r in db.conn.execute(
                    "SELECT task_id, valid_from, weekdays FROM task_schedule")]
                self.assertEqual(sched, [(1, "2026-01-02", 127)])
                self.assertTrue(db.tasks()[0]["scheduledToday"])
            finally:
                db.conn.close()

    def test_banco_novo_ja_nasce_com_os_dias(self):
        db = Database(":memory:")
        try:
            n_tasks = db.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            n_sched = db.conn.execute("SELECT COUNT(*) FROM task_schedule").fetchone()[0]
            self.assertGreater(n_tasks, 0)
            self.assertEqual(n_tasks, n_sched)
        finally:
            db.conn.close()

    def test_migracao_repetida_nao_duplica(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            db = Database(path)
            n = db.conn.execute("SELECT COUNT(*) FROM task_schedule").fetchone()[0]
            db.conn.execute("PRAGMA user_version = 7")
            db.conn.commit()
            db.conn.close()
            db = Database(path)
            try:
                self.assertEqual(db.conn.execute("SELECT COUNT(*) FROM task_schedule").fetchone()[0], n)
            finally:
                db.conn.close()


if __name__ == "__main__":
    unittest.main()
