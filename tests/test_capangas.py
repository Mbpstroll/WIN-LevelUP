"""Capangas (v1.15.0): o inimigo diário de segunda a sexta.

Vida = 60% do XP de um dia útil típico (mínimo 30). O XP do dia dá dano nele.
Derrotar rende 3 de ouro. Se sobreviver, foge à meia-noite e o que sobrou de vida cura o
chefe da semana (só o que o chefe tinha perdido; nunca passa da vida máxima).
"""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup import bosses as bossrules
from levelup.db import Database

SEG = datetime(2026, 11, 16, 8, 0)      # segunda-feira


def dia(n, hora=8):
    return SEG.replace(hour=hora) + timedelta(days=n)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = SEG
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.rng = random.Random(5)
        sk = self.db.add_skill("Físico", "💪", "#d06a55")
        self.facil = self.db.add_task("Alongar", sk, "easy", "daily")        # 10 XP, 5 ouro
        self.media = self.db.add_task("Ler", sk, "medium", "daily")          # 25 XP, 12 ouro
        self.dificil = self.db.add_task("Treinar", sk, "hard", "daily")      # 50 XP, 25 ouro
        self.epica = self.db.add_task("Épica", sk, "epic", "daily")          # 100 XP, 50 ouro
        self.em(SEG)
        # chefe com vida conhecida pra conta ficar fácil (e o capanga de segunda refeito pra ele)
        self.db.conn.execute("UPDATE bosses SET max_hp = 300, key = 'goblin', name = 'Goblin Saqueador' "
                             "WHERE id = ?", (self.db.current_boss_row()["id"],))
        self.db.conn.execute("DELETE FROM minions")
        self.db.conn.commit()
        self.em(SEG)

    def em(self, quando):
        self.agora = quando
        self.db.ensure_boss(quando, self.rng)

    def fazer(self, task, quando):
        self.em(quando)                       # o app atualiza antes de cada ação
        ev = self.db.complete_task(task, quando)
        self.db.check_minion_defeat(quando)
        self.db.check_boss_defeat(quando)
        return ev

    def capanga(self, quando=None):
        return self.db.minion(quando or self.agora)

    def chefe(self):
        return self.db.boss(self.agora)

    def linha(self, n):
        return self.db._minion_row(dia(n).date())


class TestQuandoAparece(Base):
    def test_segunda_a_sexta_sim_fim_de_semana_nao(self):
        for n in range(7):
            self.em(dia(n))
            m = self.capanga()
            if n < 5:
                self.assertTrue(m, f"dia {n} sem capanga")
            else:
                self.assertEqual(m, {}, f"dia {n} com capanga")
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM minions").fetchone()[0], 5)

    def test_dois_capangas_do_chefe_se_revezam(self):
        a, b = bossrules.MINIONS["goblin"]
        nomes = []
        for n in range(5):
            self.em(dia(n))
            nomes.append(self.capanga()["key"])
        self.assertEqual(nomes, [a[0], b[0], a[0], b[0], a[0]])

    def test_semana_do_lorde_tem_soldados_do_lorde(self):
        self.db.conn.execute("UPDATE bosses SET key = 'lorde', name = 'Lorde Cinzento'")
        self.db.conn.execute("DELETE FROM minions")
        self.db.conn.commit()
        self.em(dia(0))
        self.assertEqual(self.capanga()["key"], bossrules.MINIONS["lorde"][0][0])
        self.assertIn(self.capanga()["name"], ("Soldado Cinzento", "Batedor Cinzento"))

    def test_nao_aparece_antes_da_versao(self):
        # instalou na quarta: segunda e terça não ganham capanga retroativo
        self.db.conn.execute("DELETE FROM minions")
        self.db.set_setting("minions_since", "2026-11-18")
        self.em(dia(2))
        dias = [r[0] for r in self.db.conn.execute("SELECT day FROM minions ORDER BY day")]
        self.assertEqual(dias, ["2026-11-18"])
        self.assertEqual(self.db.take_minion_news(), [])


class TestVida(Base):
    def test_sem_historico_usa_o_padrao(self):
        # 60% de 60 (300 por semana / 5 dias) = 36, arredonda pra 40
        self.assertEqual(self.capanga()["maxHp"], 40)

    def test_sessenta_por_cento_do_dia_util_tipico(self):
        # semana passada: 100 XP por dia útil, e um sábado enorme que não conta
        for n in range(-7, -2):
            self.db.complete_task(self.epica, dia(n))
        self.db.complete_task(self.epica, dia(-2))
        self.db.complete_task(self.dificil, dia(-2))
        self.assertEqual(self.db._avg_weekday_xp(dia(0).date()), 100)
        self.assertEqual(bossrules.minion_hp(100), 60)

    def test_dias_parados_nao_baixam_a_media(self):
        self.db.complete_task(self.media, dia(-7))          # só um dia útil com 25
        self.assertEqual(self.db._avg_weekday_xp(dia(0).date()), 25)
        self.assertEqual(bossrules.minion_hp(25), 30)          # mínimo 30

    def test_vida_fica_fixa_no_dia(self):
        antes = self.capanga()["maxHp"]
        self.fazer(self.epica, dia(0, 9))
        self.em(dia(0, 15))
        self.assertEqual(self.capanga()["maxHp"], antes)


class TestDerrotar(Base):
    def test_xp_do_dia_derruba_e_rende_tres_de_ouro(self):
        ouro = self.db.gold_balance()
        ev1 = self.fazer(self.media, dia(0, 9))               # 25 de 40
        m = self.capanga()
        self.assertEqual((m["hp"], m["defeated"]), (15, False))
        self.assertEqual(self.db.gold_balance(), ouro + ev1["gold"])
        self.agora = dia(0, 10)
        ev2 = self.db.complete_task(self.dificil, dia(0, 10))  # +50
        self.assertEqual(self.db.check_minion_defeat(dia(0, 10))["gold"], 3)
        self.assertIsNone(self.db.check_minion_defeat(dia(0, 10)))   # avisa uma vez só
        m = self.capanga()
        self.assertEqual((m["hp"], m["defeated"]), (0, True))
        self.assertEqual(self.db.gold_balance(), ouro + ev1["gold"] + ev2["gold"] + 3)

    def test_capanga_nao_da_xp_nem_dano_extra_no_chefe(self):
        self.fazer(self.epica, dia(0, 9))
        self.assertEqual(self.db.total_xp(), 100)
        self.assertEqual(self.chefe()["damage"], 100)

    def test_derrotado_continua_derrotado_no_dia_seguinte(self):
        self.fazer(self.epica, dia(0, 9))
        self.em(dia(1))
        r = self.linha(0)
        self.assertIsNotNone(r["defeated_at"])
        self.assertIsNone(r["fled_at"])
        self.assertEqual(self.db.take_minion_news(), [])

    def test_zerou_sem_ser_marcado_conta_como_derrotado(self):
        self.db.complete_task(self.epica, dia(0, 9))            # sem check_minion_defeat
        self.em(dia(1))
        self.assertIsNotNone(self.linha(0)["defeated_at"])
        self.assertEqual(self.linha(0)["heal"], 0)


class TestDesfazer(Base):
    def test_desfazer_revive_e_tira_o_ouro(self):
        ouro = self.db.gold_balance()
        self.fazer(self.epica, dia(0, 9))
        self.assertEqual(self.db.gold_balance(), ouro + 50 + 3)
        self.assertTrue(self.db.undo_task(self.epica, dia(0, 9))["ok"])
        m = self.capanga()
        self.assertFalse(m["defeated"])
        self.assertEqual(m["hp"], m["maxHp"])
        self.assertEqual(self.db.gold_balance(), ouro)

    def test_desfazer_que_nao_revive_mantem_o_ouro(self):
        self.fazer(self.epica, dia(0, 9))
        self.fazer(self.dificil, dia(0, 10))
        ouro = self.db.gold_balance()
        self.assertTrue(self.db.undo_task(self.dificil, dia(0, 10))["ok"])    # 100 ainda derruba 40
        self.assertTrue(self.capanga()["defeated"])
        self.assertEqual(self.db.gold_balance(), ouro - 25)

    def test_ouro_do_capanga_ja_entregue_bloqueia_o_desfazer(self):
        self.fazer(self.epica, dia(0, 9))                       # 50 + 3 no cofre
        self.db.ensure_village(dia(0, 9))
        # entrega 3 na vila: sobram 50, que pagariam a missão mas não o ouro do capanga
        rid = self.db.conn.execute("SELECT id FROM village_requests LIMIT 1").fetchone()[0]
        self.db.conn.execute("INSERT INTO gold_deliveries(request_id, amount, created_at) VALUES(?, ?, ?)",
                             (rid, 3, dbmod.fmt(dia(0, 9))))
        self.db.conn.commit()
        r = self.db.undo_task(self.epica, dia(0, 10))
        self.assertFalse(r["ok"])
        self.assertIn("ouro", r["reason"])
        self.assertTrue(self.capanga()["defeated"])
        self.assertGreaterEqual(self.db.gold_balance(), 0)


class TestFugaECura(Base):
    def test_foge_e_cura_o_que_sobrou(self):
        self.fazer(self.media, dia(0, 9))            # chefe 25 de dano; capanga 15 de vida
        self.assertEqual(self.capanga()["heal"], 15)
        self.em(dia(1))
        self.assertEqual(self.linha(0)["heal"], 15)
        self.assertEqual(self.chefe()["damage"], 10)
        self.assertEqual(self.chefe()["hp"], 290)
        news = self.db.take_minion_news()
        self.assertEqual([(n["name"], n["heal"]) for n in news], [(self.linha(0)["name"], 15)])
        self.assertEqual(self.db.take_minion_news(), [])

    def test_cura_nunca_passa_da_vida_maxima(self):
        self.fazer(self.facil, dia(0, 9))            # chefe 10 de dano; capanga sobra 30
        self.em(dia(1))
        self.assertEqual(self.linha(0)["heal"], 10)  # só o que o chefe tinha perdido
        self.assertEqual(self.chefe()["hp"], 300)

    def test_cura_nao_fica_guardada_pra_depois(self):
        self.em(dia(1))                              # segunda sem nada: chefe cheio, cura 0
        self.assertEqual(self.linha(0)["heal"], 0)
        self.fazer(self.epica, dia(1, 9))
        self.fazer(self.dificil, dia(1, 10))
        self.assertEqual(self.chefe()["damage"], 150)

    def test_chefe_derrotado_nao_e_curado(self):
        self.db.conn.execute("UPDATE bosses SET max_hp = 100")
        self.db.conn.commit()
        self.fazer(self.epica, dia(1, 9))            # chefe cai na terça; capanga de terça cai junto
        self.assertTrue(self.chefe()["defeated"])
        self.em(dia(2))
        self.assertTrue(self.capanga()["bossDown"])
        self.assertEqual(self.capanga()["heal"], 0)
        self.em(dia(3))                               # quarta fugiu, mas o chefe já tinha caído
        self.assertEqual(self.linha(2)["heal"], 0)
        self.assertTrue(self.chefe()["defeated"])

    def test_cura_faz_o_chefe_precisar_de_mais_dano(self):
        self.db.conn.execute("UPDATE bosses SET max_hp = 120")
        self.db.conn.commit()
        self.fazer(self.media, dia(0, 9))             # 25 no chefe, capanga sobra 15
        self.em(dia(1))                               # cura 15: chefe com 110
        self.assertEqual(self.chefe()["hp"], 110)
        self.fazer(self.epica, dia(1, 9))             # 100: ainda não cai (sobram 10)
        self.assertFalse(self.chefe()["defeated"])
        self.assertEqual(self.chefe()["hp"], 10)
        self.fazer(self.facil, dia(1, 10))
        self.assertTrue(self.chefe()["defeated"])

    def test_desfazer_traz_o_chefe_de_volta_contando_a_cura(self):
        self.db.conn.execute("UPDATE bosses SET max_hp = 120")
        self.db.conn.commit()
        self.fazer(self.media, dia(0, 9))
        self.em(dia(1))                               # cura 15
        self.fazer(self.epica, dia(1, 9))
        self.fazer(self.facil, dia(1, 10))            # 135 de XP - 15 de cura = 120: caiu
        self.assertTrue(self.chefe()["defeated"])
        self.assertTrue(self.db.undo_task(self.facil, dia(1, 11))["ok"])
        self.assertFalse(self.chefe()["defeated"])
        self.assertEqual(self.chefe()["hp"], 10)

    def test_dias_sem_abrir_o_app_tambem_fogem(self):
        self.fazer(self.epica, dia(0, 9))             # segunda: chefe 100 de dano, capanga cai
        self.db.take_minion_news()
        self.em(dia(3))                               # só abre na quinta
        # terça e quarta fugiram sem levar dano. Vida de 60 (60% dos 100 de segunda),
        # e a cura para quando o chefe volta a ficar cheio
        self.assertEqual([self.linha(n)["max_hp"] for n in (1, 2)], [60, 60])
        self.assertEqual([self.linha(n)["heal"] for n in (1, 2)], [60, 40])
        self.assertEqual(self.chefe()["damage"], 0)
        self.assertEqual(len(self.db.take_minion_news()), 2)
        self.assertTrue(self.capanga())               # quinta tem capanga novo

    def test_capanga_de_sexta_cura_o_chefe_antes_de_fechar_a_semana(self):
        self.em(dia(4))                               # seg a qui fugiram com o chefe cheio
        self.db.conn.execute("UPDATE minions SET max_hp = 200 WHERE day = ?", (dia(4).strftime("%Y-%m-%d"),))
        self.db.conn.commit()
        self.fazer(self.epica, dia(4, 9))             # sexta: 100 no chefe, capanga de 200 sobrevive
        self.em(dia(7))                               # só abre na segunda seguinte
        sexta = self.linha(4)
        self.assertEqual(sexta["heal"], 100)          # sobrou 100 de vida, chefe tinha perdido 100
        log = self.db.conn.execute("SELECT damage FROM boss_log ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(log["damage"], 0)            # a semana fechou com o dano que ficou

    def test_fim_de_semana_nao_cura(self):
        self.fazer(self.epica, dia(5, 9))             # sábado
        self.em(dia(6))
        self.em(dia(7))
        log = self.db.conn.execute("SELECT damage FROM boss_log ORDER BY id DESC LIMIT 1").fetchone()
        # seg a sex fugiram com o chefe ainda cheio (cura 0); o sábado ficou inteiro
        self.assertEqual(log["damage"], 100)


class TestBestiario(Base):
    def grupo(self):
        b = self.db.bestiary(self.agora)
        return next(g for g in b["groups"] if g["key"] == "minions")

    def item(self, key):
        return next(e for e in self.grupo()["items"] if e["key"] == key)

    def test_aba_com_todos_os_capangas(self):
        g = self.grupo()
        self.assertEqual(g["label"], "Capangas")
        self.assertEqual(g["total"], sum(len(v) for v in bossrules.MINIONS.values()))
        b = self.db.bestiary(self.agora)
        self.assertEqual(b["total"], sum(len(v) for v in bossrules.BESTIARY.values()) + 1)   # topo: só chefes
        todos = next(g for g in b["groups"] if g["key"] == "all")
        chaves = {e["key"] for e in todos["items"]}
        self.assertTrue({e["key"] for e in g["items"]} <= chaves)          # capangas também em Todos

    def test_capanga_de_hoje_em_combate_e_o_resto_escondido(self):
        hoje = self.capanga()["key"]
        conhecidos = [e["key"] for e in self.grupo()["items"] if e["revealed"]]
        self.assertEqual(conhecidos, [hoje])
        e = self.item(hoje)
        self.assertEqual((e["status"], e["fightingNow"]), ("fighting", True))
        self.assertEqual(e["categoryLabel"], "Capanga de Goblin Saqueador")

    def test_derrotado_e_fugiu(self):
        a, b = [m[0] for m in bossrules.MINIONS["goblin"]]
        self.fazer(self.epica, dia(0, 9))             # segunda: derrotado
        self.em(dia(2))                               # terça fugiu
        self.assertTrue(self.item(a)["fightingNow"])                  # quarta é o primeiro de novo
        self.assertEqual(self.item(a)["status"], "defeated")          # mas já caiu uma vez
        b_ = self.db.bestiary(self.agora)
        self.assertEqual(b_["minionsDefeated"], 1)
        todos = next(g for g in b_["groups"] if g["key"] == "all")
        self.assertEqual(todos["defeated"], b_["defeated"] + 1)
        self.assertEqual(self.item(a)["timesDefeated"], 1)
        self.assertEqual(self.item(b)["statusLabel"], "Fugiu")
        self.assertEqual(self.item(b)["timesFled"], 1)
        texto = " ".join(self.item(a)["lines"] + self.item(b)["lines"]).lower()
        self.assertNotIn("cur", texto)                # o Bestiário não fala da cura

    def test_so_le(self):
        antes = self.db.conn.total_changes
        self.db.bestiary(self.agora)
        self.assertEqual(self.db.conn.total_changes, antes)


class TestMigracaoV9(unittest.TestCase):
    def test_banco_v8_ganha_capangas_sem_perder_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            db = Database(path)
            sk = db.skills()[0]["id"]
            t = db.tasks()[0]["id"]
            db.complete_task(t, datetime(2026, 11, 10, 9, 0))
            antes_xp, antes_ouro = db.total_xp(), db.gold_balance()
            # volta o banco pra v8 (sem a tabela de capangas)
            db.conn.execute("DROP TABLE minions")
            db.conn.execute("DELETE FROM settings WHERE key = 'minions_since'")
            db.conn.execute("PRAGMA user_version = 8")
            db.conn.commit()
            db.conn.close()
            db = Database(path)
            try:
                self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], dbmod.SCHEMA_VERSION)
                self.assertTrue((Path(tmp) / "levelup.backup-v8.db").exists())
                self.assertEqual((db.total_xp(), db.gold_balance()), (antes_xp, antes_ouro))
                self.assertEqual(db.get_setting("minions_since"), dbmod.now().strftime("%Y-%m-%d"))
                db.ensure_boss()
                hoje = dbmod.now().date()
                n = db.conn.execute("SELECT COUNT(*) FROM minions").fetchone()[0]
                self.assertEqual(n, 1 if hoje.weekday() < 5 else 0)
            finally:
                db.conn.close()


if __name__ == "__main__":
    unittest.main()
