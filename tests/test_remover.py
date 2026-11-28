"""Excluir missão ou skill não pode mudar o passado.

O XP, o ouro, o histórico, os resumos das semanas que já acabaram e o progresso
das conquistas continuam exatamente como estavam antes da exclusão.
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
from levelup.db import Database

SEM1 = datetime(2026, 11, 16, 8, 0)    # segunda
SEM2 = SEM1 + timedelta(weeks=1)        # segunda seguinte


def j(x):
    return json.dumps(x, sort_keys=True, default=str, ensure_ascii=False)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = SEM1
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.db.ensure_boss(SEM1, random.Random(7))
        self.db.ensure_village(SEM1, random.Random(7))

    def em(self, quando):
        self.agora = quando

    def resumo(self, semana, visto_em):
        return self.db.weekly_summary(visto_em, start=semana)


class TestExcluirMissao(Base):
    def montar(self):
        ing = self.db.add_skill("Inglês", "📘", "#5f9fd1")
        self.pulada = self.db.add_task("Revisar vocabulário", ing, "easy", "daily")
        self.feita = self.db.add_task("Estudar inglês", ing, "medium", "daily")
        for d in range(7):
            dia = SEM1 + timedelta(days=d, hours=2)
            self.db.complete_task(self.feita, dia)
            if d in (0, 2, 4):                       # 3 de 7
                self.db.complete_task(self.pulada, dia)

    def test_diaria_pulada_continua_nos_resumos_e_conquistas_antigos(self):
        self.montar()
        self.em(SEM2 + timedelta(days=1))
        antes = self.resumo(SEM1, self.agora)
        pulada = [s for s in antes["skipped"] if s["title"] == "Revisar vocabulário"]
        self.assertEqual(pulada and (pulada[0]["done"], pulada[0]["possible"]), (3, 7))
        metricas = self.db.achievement_metrics(self.agora)
        self.assertEqual(metricas["all_dailies_days"], 3)

        self.db.archive_task(self.pulada)
        self.assertEqual(j(self.resumo(SEM1, self.agora)), j(antes))
        self.assertEqual(self.db.achievement_metrics(self.agora), metricas)

    def test_depois_de_excluir_ela_nao_conta_mais_como_pulada(self):
        self.montar()
        self.em(SEM2 + timedelta(days=2, hours=10))            # quarta da semana 2
        self.db.archive_task(self.pulada)
        self.db.complete_task(self.feita, SEM2 + timedelta(hours=2))
        res = self.resumo(SEM2, SEM2 + timedelta(weeks=1, hours=1))
        pulada = [s for s in res["skipped"] if s["title"] == "Revisar vocabulário"]
        # obrigatória só na segunda e na terça (excluída na quarta)
        self.assertEqual(pulada and (pulada[0]["done"], pulada[0]["possible"]), (0, 2))

    def test_excluir_no_mesmo_dia_depois_de_fazer(self):
        self.montar()
        self.em(SEM2 + timedelta(hours=9))
        self.db.complete_task(self.pulada, self.agora)
        self.db.archive_task(self.pulada)
        res = self.resumo(SEM2, SEM2 + timedelta(weeks=1, hours=1))
        pulada = [s for s in res["skipped"] if s["title"] == "Revisar vocabulário"]
        self.assertEqual(pulada, [])                            # 1 de 1: não foi pulada
        self.assertNotIn("Revisar vocabulário",
                         [t["title"] for t in self.db.tasks(self.agora)])


class TestExcluirSkill(Base):
    def montar(self):
        self.ing = self.db.add_skill("Inglês", "📘", "#5f9fd1")
        self.fis = self.db.add_skill("Físico", "💪", "#d06a55")
        ingles = self.db.add_task("Simulado de inglês", self.ing, "epic", "daily")
        treino = self.db.add_task("Treinar", self.fis, "easy", "daily")
        for d in range(7):
            dia = SEM1 + timedelta(days=d, hours=3)
            self.db.complete_task(ingles, dia)
            self.db.complete_task(treino, dia)
        self.em(SEM2 + timedelta(days=1))
        self.db.sync_achievements(self.agora)

    def test_resumo_antigo_nao_muda(self):
        self.montar()
        antes = self.resumo(SEM1, self.agora)
        self.assertEqual(antes["topSkill"]["name"], "Inglês")
        self.db.archive_skill(self.ing)
        depois = self.resumo(SEM1, self.agora)
        self.assertEqual(j(depois), j(antes))

    def test_progresso_das_conquistas_nao_volta(self):
        self.montar()
        metricas = self.db.achievement_metrics(self.agora)
        tela = self.db.achievements_view()
        self.assertGreaterEqual(metricas["max_skill_level"], 3)
        self.db.archive_skill(self.ing)
        self.db.sync_achievements(self.agora)
        depois = self.db.achievement_metrics(self.agora)
        for chave in ("max_skill_level", "skills_lv5", "skill_levelups", "all_skills_weeks",
                      "all_dailies_days", "total_xp", "missions"):
            self.assertEqual(depois[chave], metricas[chave], chave)
        self.assertEqual(j(self.db.achievements_view()), j(tela))

    def test_skill_excluida_sem_xp_na_semana_nao_vira_sugestao_de_foco(self):
        self.montar()
        self.db.archive_skill(self.ing)                         # excluída na terça da semana 2
        res = self.resumo(SEM2, SEM2 + timedelta(weeks=1, hours=1))
        nomes = [s["name"] for s in res["skills"]]
        self.assertNotIn("Inglês", nomes)
        self.assertNotIn("Inglês", res.get("idleSkills", []))
        self.assertNotIn("Inglês", j(res.get("focus")))

    def test_skill_excluida_com_xp_na_semana_aparece_no_resumo_dela(self):
        self.montar()
        t = self.db.add_task("Ler em inglês", self.ing, "easy", "daily")
        self.db.complete_task(t, SEM2 + timedelta(hours=10))   # segunda da semana 2
        self.db.archive_skill(self.ing)
        res = self.resumo(SEM2, SEM2 + timedelta(weeks=1, hours=1))
        self.assertIn("Inglês", [s["name"] for s in res["skills"]])


class TestTudoIgualDepoisDeExcluir(Base):
    """Comparação ampla: tudo que o app mostra do passado, antes e depois."""

    def foto(self, ref):
        v = self.db.village(ref)
        return {
            "xp": self.db.total_xp(), "perfil": self.db.profile(),
            "ouro": (self.db.gold_balance(), self.db.gold_earned(), self.db.gold_delivered()),
            "vila": (v["chaptersDone"], v["sidesDone"], len(v["chronicles"])),
            "chefes": [tuple(r) for r in self.db.conn.execute(
                "SELECT week, max_hp, damage, defeated FROM boss_log")],
            "histórico": self.db.history(),
            "evolução": self.db.stats(),
            "conquistas": self.db.achievements_view(),
            "resumos": [self.resumo(SEM1 + timedelta(weeks=i), ref) for i in range(3)],
            "arquivo": self.db.summary_archive(ref),
        }

    def test_excluir_missoes_e_skill(self):
        ing = self.db.add_skill("Inglês", "📘", "#5f9fd1")
        fis = self.db.add_skill("Físico", "💪", "#d06a55")
        fil = self.db.add_skill("Filosofia", "🦉", "#9a86c9")
        diaria = self.db.add_task("Estudar inglês", ing, "medium", "daily")
        progresso = self.db.add_task("Ler em inglês", ing, "hard", "daily", 30, "páginas", [fil])
        semanal = self.db.add_task("Simulado", ing, "epic", "weekly")
        treino = self.db.add_task("Treinar", fis, "hard", "daily")
        rng = random.Random(11)
        for d in range(21):
            dia = SEM1 + timedelta(days=d)
            self.em(dia)
            self.db.ensure_boss(dia, rng)
            self.db.ensure_village(dia, rng)
            if d % 3:
                self.db.complete_task(diaria, dia + timedelta(hours=1))
            self.db.complete_task(progresso, dia + timedelta(hours=2), 10)
            if d % 7 == 3:
                self.db.complete_task(semanal, dia + timedelta(hours=3))
            if d % 2 == 0:
                self.db.complete_task(treino, dia + timedelta(hours=4))
            self.db.check_boss_defeat(dia + timedelta(hours=5))
            v = self.db.village(dia)
            if v["hasMain"] and not v["mainLocked"] and self.db.gold_balance() > 0:
                self.db.deliver(v["main"]["id"], self.db.gold_balance(), dia + timedelta(hours=6))
        hoje = SEM1 + timedelta(weeks=3, hours=9)
        self.em(hoje)
        self.db.ensure_boss(hoje, rng)
        self.db.sync_achievements(hoje)

        antes = self.foto(hoje)
        self.db.archive_task(diaria)
        self.db.archive_task(progresso)
        self.db.sync_achievements(hoje)
        meio = self.foto(hoje)
        for k in antes:
            self.assertEqual(j(meio[k]), j(antes[k]), f"excluir missões mudou: {k}")

        self.db.archive_skill(ing)
        self.db.sync_achievements(hoje)
        depois = self.foto(hoje)
        for k in antes:
            self.assertEqual(j(depois[k]), j(antes[k]), f"excluir a skill mudou: {k}")


class TestMigracaoV7(unittest.TestCase):
    def test_exclusoes_antigas_ganham_data_aproximada(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            conn = sqlite3.connect(path)
            conn.executescript(dbmod.SCHEMA_V1)
            conn.execute("INSERT INTO skills(name, icon, color, created_at, archived) "
                         "VALUES('Inglês', '📘', '#3b82f6', '2026-01-01 10:00:00', 1)")
            conn.execute("INSERT INTO skills(name, icon, color, created_at) "
                         "VALUES('Físico', '💪', '#ef4444', '2026-01-01 10:00:00')")
            conn.execute("INSERT INTO tasks(title, skill_id, difficulty, recurrence, created_at, archived) "
                         "VALUES('Estudar', 1, 'medium', 'daily', '2026-01-01 10:00:00', 1)")
            conn.execute("INSERT INTO tasks(title, skill_id, difficulty, recurrence, created_at, archived) "
                         "VALUES('Nunca feita', 2, 'easy', 'daily', '2026-01-03 10:00:00', 1)")
            conn.execute("INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) "
                         "VALUES(1, 1, 25, 'Estudar', '2026-01-05 08:00:00')")
            conn.execute("PRAGMA user_version = 1")
            conn.commit()
            conn.close()

            db = Database(path, seed=False)
            try:
                self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], dbmod.SCHEMA_VERSION)
                self.assertTrue((Path(tmp) / "levelup.backup-v1.db").exists())
                self.assertEqual(db.total_xp(), 25)
                at = {r["title"]: r["archived_at"] for r in db.conn.execute("SELECT title, archived_at FROM tasks")}
                self.assertEqual(at["Estudar"], "2026-01-05 08:00:00")       # último registro
                self.assertEqual(at["Nunca feita"], "2026-01-03 10:00:00")   # sem registro: criação
                sk = {r["id"]: r["archived_at"] for r in db.conn.execute("SELECT id, archived_at FROM skills")}
                self.assertEqual(sk[1], "2026-01-05 08:00:00")   # Inglês (excluída: a v11 não mexe)
                self.assertIsNone(sk[2])                         # Físico (virou Corpo na v11)
            finally:
                db.conn.close()

            # abrir de novo não roda nada outra vez nem quebra
            Database(path, seed=False).conn.close()

    def test_migracao_repetida_nao_quebra(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            db = Database(path)
            db.conn.execute("PRAGMA user_version = 6")   # coluna já existe: a v7 tem que aceitar
            db.conn.commit()
            db.conn.close()
            db = Database(path)
            try:
                self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], dbmod.SCHEMA_VERSION)
            finally:
                db.conn.close()


if __name__ == "__main__":
    unittest.main()
