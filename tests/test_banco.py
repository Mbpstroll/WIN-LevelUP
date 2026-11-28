"""Banco de dados: missões, desfazer, chefe, vila, conquistas e migrações."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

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

SEGUNDA = datetime(2026, 11, 23, 9, 0)   # uma segunda-feira


def missao(db, titulo, ref=SEGUNDA):
    return next(t for t in db.tasks(ref) if t["title"] == titulo)


class Base(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.rng = random.Random(7)
        self.db.ensure_boss(SEGUNDA, self.rng)
        self.db.ensure_village(SEGUNDA, self.rng)

    def tearDown(self):
        self.db.conn.close()


class TestMissoes(Base):
    def test_concluir_da_xp_e_ouro(self):
        t = missao(self.db, "Treinar 45 minutos")
        ev = self.db.complete_task(t["id"], SEGUNDA)
        self.assertEqual((ev["xp"], ev["gold"]), (50, 25))
        self.assertEqual(self.db.total_xp(), 50)

    def test_nao_conclui_duas_vezes_no_mesmo_dia(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.assertIsNotNone(self.db.complete_task(t["id"], SEGUNDA))
        self.assertIsNone(self.db.complete_task(t["id"], SEGUNDA + timedelta(hours=3)))

    def test_diaria_reseta_no_dia_seguinte(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEGUNDA)
        self.assertFalse(missao(self.db, "Treinar 45 minutos", SEGUNDA + timedelta(days=1))["done"])

    def test_multi_skill_extra_ganha_metade(self):
        t = missao(self.db, "Tocar e cantar uma música em inglês")
        ev = self.db.complete_task(t["id"], SEGUNDA)
        xp_por_skill = {s["name"]: s["xp"] for s in ev["skills"]}
        self.assertEqual(xp_por_skill, {"Guitarra": 50, "Inglês": 25})

    def test_progresso_em_partes(self):
        t = missao(self.db, "Ler em inglês")          # meta de 20 páginas
        a = self.db.complete_task(t["id"], SEGUNDA, amount=5)
        b = self.db.complete_task(t["id"], SEGUNDA, amount=15)
        self.assertFalse(a["completes"])
        self.assertTrue(b["completes"])
        self.assertEqual(a["xp"] + b["xp"], 25)
        self.assertIsNone(self.db.complete_task(t["id"], SEGUNDA, amount=1))


class TestDesfazer(Base):
    def test_desfazer_tira_o_xp(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEGUNDA)
        self.assertTrue(self.db.undo_task(t["id"], SEGUNDA)["ok"])
        self.assertEqual(self.db.total_xp(), 0)
        self.assertFalse(missao(self.db, "Treinar 45 minutos")["done"])

    def test_desfazer_sem_registro(self):
        t = missao(self.db, "Treinar 45 minutos")
        r = self.db.undo_task(t["id"], SEGUNDA)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "")

    def test_desfazer_bloqueado_se_o_ouro_ja_foi_entregue(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEGUNDA)        # +25 de ouro
        v = self.db.village(SEGUNDA)
        for pedido in [v["main"]] + v["sides"]:
            self.db.deliver(pedido["id"], 9999, SEGUNDA)
        self.assertEqual(self.db.gold_balance(), 0)

        r = self.db.undo_task(t["id"], SEGUNDA)
        self.assertFalse(r["ok"])
        self.assertIn("vila", r["reason"])
        self.assertEqual(self.db.gold_balance(), 0)    # nunca fica negativo
        self.assertEqual(self.db.total_xp(), 50)       # nada foi apagado

    def test_desfazer_liberado_se_ainda_tem_ouro(self):
        a = missao(self.db, "Treinar 45 minutos")
        b = missao(self.db, "Alongar 10 minutos")
        self.db.complete_task(a["id"], SEGUNDA)        # +25
        self.db.complete_task(b["id"], SEGUNDA)        # +5
        pedido = self.db.village(SEGUNDA)["sides"][0]
        self.db.deliver(pedido["id"], 5, SEGUNDA)      # sobra 25 no cofre
        self.assertTrue(self.db.undo_task(a["id"], SEGUNDA)["ok"])
        self.assertEqual(self.db.gold_balance(), 0)

    def _derrotar_chefe_com_110_de_dano(self):
        self.db.conn.execute("UPDATE bosses SET max_hp = 100")
        for titulo in ("Treinar 45 minutos", "Assistir um episódio sem legenda",
                       "Praticar escalas por 20 minutos", "Alongar 10 minutos"):
            self.db.complete_task(missao(self.db, titulo)["id"], SEGUNDA)   # 50+25+25+10
        self.assertTrue(self.db.check_boss_defeat(SEGUNDA))

    def test_chefe_continua_derrotado_se_o_dano_ainda_basta(self):
        self._derrotar_chefe_com_110_de_dano()
        self.db.undo_task(missao(self.db, "Alongar 10 minutos")["id"], SEGUNDA)   # fica 100
        self.assertTrue(self.db.boss()["defeated"])

    def test_chefe_volta_a_lutar_se_o_dano_for_desfeito(self):
        self._derrotar_chefe_com_110_de_dano()
        self.db.undo_task(missao(self.db, "Alongar 10 minutos")["id"], SEGUNDA)
        self.db.undo_task(missao(self.db, "Praticar escalas por 20 minutos")["id"], SEGUNDA)  # fica 75
        b = self.db.boss()
        self.assertFalse(b["defeated"])
        self.assertEqual(b["hp"], 25)
        # e pode ser derrotado de novo
        self.db.complete_task(missao(self.db, "Praticar escalas por 20 minutos")["id"], SEGUNDA)
        self.assertTrue(self.db.check_boss_defeat(SEGUNDA))

    def test_desfazer_na_semana_seguinte_nao_mexe_no_chefe_novo(self):
        unica = missao(self.db, "Aprender uma música inteira")    # missão única, 100 XP
        self.db.complete_task(unica["id"], SEGUNDA)
        prox = SEGUNDA + timedelta(weeks=1)
        self.db.ensure_boss(prox, self.rng)
        self.db.conn.execute("UPDATE bosses SET max_hp = 50 WHERE id = ?", (self.db.boss()["id"],))
        self.db.complete_task(missao(self.db, "Treinar 45 minutos", prox)["id"], prox)
        self.assertTrue(self.db.check_boss_defeat(prox))
        # desfazer a missão única da semana passada não mexe no dano desta semana
        self.assertTrue(self.db.undo_task(unica["id"], prox)["ok"])
        self.assertTrue(self.db.boss()["defeated"])


class TestChefeSemanal(Base):
    def test_sobrevive_e_volta_com_vida_cheia(self):
        antes = self.db.boss()
        self.db.ensure_boss(SEGUNDA + timedelta(weeks=1), self.rng)
        depois = self.db.boss()
        self.assertEqual(depois["id"], antes["id"])
        self.assertEqual(depois["attempt"], 2)
        self.assertEqual(depois["damage"], 0)

    def test_derrotado_da_lugar_a_outro(self):
        self.db.conn.execute("UPDATE bosses SET defeated_at = ?", (dbmod.fmt(SEGUNDA),))
        antes = self.db.boss()
        self.db.ensure_boss(SEGUNDA + timedelta(weeks=1), self.rng)
        self.assertNotEqual(self.db.boss()["id"], antes["id"])
        log = self.db.conn.execute("SELECT * FROM boss_log").fetchall()
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0]["defeated"], 1)


class TestVila(Base):
    def test_entrega_nunca_passa_do_saldo(self):
        t = missao(self.db, "Alongar 10 minutos")
        self.db.complete_task(t["id"], SEGUNDA)        # +5
        pedido = self.db.village(SEGUNDA)["sides"][0]
        r = self.db.deliver(pedido["id"], 9999, SEGUNDA)
        self.assertEqual(r["amount"], 5)
        self.assertEqual(self.db.gold_balance(), 0)
        self.assertIsNone(self.db.deliver(pedido["id"], 10, SEGUNDA))

    def test_sempre_tem_tres_secundarias(self):
        self.assertEqual(len(self.db.village(SEGUNDA)["sides"]), dbmod.SIDE_ACTIVE)


class TestResumoEConquistas(Base):
    def test_resumo_e_conquistas_rodam(self):
        for d in range(7):
            ref = SEGUNDA + timedelta(days=d)
            for t in self.db.tasks(ref):
                self.db.complete_task(t["id"], ref)
        prox = SEGUNDA + timedelta(weeks=1)
        self.db.ensure_boss(prox, self.rng)
        s = self.db.weekly_summary(prox)
        self.assertGreater(s["xp"], 0)
        self.assertGreaterEqual(len(s["highlights"]), 3)
        self.db.sync_achievements(prox)
        self.assertGreater(self.db.achievements_view()["unlocked"], 0)


class TestMigracoes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "levelup.db"
        conn = sqlite3.connect(self.path)
        conn.executescript(dbmod.SCHEMA_V1)
        conn.execute("INSERT INTO skills(name, icon, color, created_at) "
                     "VALUES('Físico', '💪', '#ef4444', '2026-01-01 10:00:00')")
        conn.execute("INSERT INTO tasks(title, skill_id, difficulty, recurrence, created_at) "
                     "VALUES('Treinar', 1, 'hard', 'daily', '2026-01-01 10:00:00')")
        conn.execute("INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) "
                     "VALUES(1, 1, 50, 'Treinar', '2026-01-02 10:00:00')")
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
        conn.close()

    def tearDown(self):
        self.tmp.cleanup()

    def versao(self):
        conn = sqlite3.connect(self.path)
        v = conn.execute("PRAGMA user_version").fetchone()[0]
        conn.close()
        return v

    def test_banco_antigo_chega_na_versao_atual_sem_perder_nada(self):
        db = Database(self.path, seed=False)
        self.assertEqual(self.versao(), dbmod.SCHEMA_VERSION)
        self.assertEqual(db.total_xp(), 50)
        self.assertEqual(db.skill_total_xp(1), 50)
        self.assertEqual(db.gold_earned(), 25)
        self.assertEqual(db.skills()[0]["color"], "#d06a55")     # cor nova da v6
        self.assertTrue((Path(self.tmp.name) / "levelup.backup-v1.db").exists())
        db.conn.close()

    def test_falha_no_meio_nao_deixa_o_banco_pela_metade(self):
        original = dbmod.MIGRATIONS[4]
        dbmod.MIGRATIONS[4] = original + "\nINSERT INTO tabela_que_nao_existe VALUES (1);"
        try:
            with self.assertRaises(sqlite3.Error):
                Database(self.path, seed=False)
        finally:
            dbmod.MIGRATIONS[4] = original

        # parou certinho na v3: nada da v4 ficou pela metade
        self.assertEqual(self.versao(), 3)
        conn = sqlite3.connect(self.path)
        colunas = [r[1] for r in conn.execute("PRAGMA table_info(xp_events)")]
        tabelas = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        conn.close()
        self.assertNotIn("gold", colunas)
        self.assertNotIn("village_requests", tabelas)

        # na próxima abertura, continua de onde parou
        db = Database(self.path, seed=False)
        self.assertEqual(self.versao(), dbmod.SCHEMA_VERSION)
        self.assertEqual(db.total_xp(), 50)
        self.assertEqual(db.gold_earned(), 25)
        db.conn.close()

    def test_banco_novo_vem_com_skills_e_missoes(self):
        novo = Path(self.tmp.name) / "novo.db"
        db = Database(novo)
        self.assertEqual(len(db.skills()), 3)
        self.assertGreater(len(db.tasks()), 0)
        conn = sqlite3.connect(novo)
        self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], dbmod.SCHEMA_VERSION)
        conn.close()
        db.conn.close()


if __name__ == "__main__":
    unittest.main()


class TestRaioX(Base):
    def test_conta_cada_missao_da_skill_no_periodo(self):
        fisico = next(s for s in self.db.skills() if s["name"] == "Físico")
        treino = missao(self.db, "Treinar 45 minutos")
        for d in range(3):   # 3 dias seguidos de treino
            self.db.complete_task(treino["id"], SEGUNDA + timedelta(days=d))
        x = self.db.skill_xray(fisico["id"], 30, SEGUNDA + timedelta(days=2, hours=1))
        itens = {i["title"]: i for i in x["items"]}
        self.assertEqual(itens["Treinar 45 minutos"]["activeDays"], 3)
        self.assertEqual(itens["Treinar 45 minutos"]["xp"], 150)
        self.assertEqual(itens["Treinar 45 minutos"]["lastLabel"], "hoje")
        self.assertTrue(itens["Alongar 10 minutos"]["idle"])
        self.assertEqual(x["totalXp"], 150)
        self.assertEqual(x["items"][-1]["title"], "Alongar 10 minutos")   # paradas no fim

    def test_periodo_curto_deixa_registro_antigo_de_fora(self):
        fisico = next(s for s in self.db.skills() if s["name"] == "Físico")
        treino = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(treino["id"], SEGUNDA)
        x = self.db.skill_xray(fisico["id"], 7, SEGUNDA + timedelta(days=10))
        self.assertEqual(x["totalXp"], 0)


    def test_raio_x_com_progresso_conta_so_o_dia_da_meta(self):
        ingles = next(s for s in self.db.skills() if s["name"] == "Inglês")
        ler = missao(self.db, "Ler em inglês")                       # meta de 20 páginas
        self.db.complete_task(ler["id"], SEGUNDA, amount=5)                         # só parte
        self.db.complete_task(ler["id"], SEGUNDA + timedelta(days=1), amount=20)    # meta batida
        x = self.db.skill_xray(ingles["id"], 30, SEGUNDA + timedelta(days=1, hours=1))
        it = next(i for i in x["items"] if i["title"] == "Ler em inglês")
        self.assertEqual(it["doneDays"], 1)
        self.assertEqual(it["partialDays"], 1)
        self.assertEqual(it["xp"], 25 + 6)      # 5 de 20 páginas no 1º dia + XP cheio no 2º


class TestSecoesMinimizadas(unittest.TestCase):
    def test_lembra_secoes_minimizadas(self):
        try:
            from levelup.backend import Backend
        except ImportError:
            self.skipTest("PySide6 não instalado")
        be = Backend(Database(":memory:"))
        be.setSectionCollapsed("daily", True)
        be.setSectionCollapsed("once", True)
        be.setSectionCollapsed("daily", False)
        self.assertEqual(be.collapsedSections, ["once"])
