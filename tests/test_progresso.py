"""Missões com progresso: partes, XP, ouro, dano no chefe, reset, desfazer e raio-x."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)
import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from levelup.db import Database
from levelup import xp as xprules

SEG = datetime(2026, 11, 23, 9, 0)

class TestProgresso(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.db.ensure_boss(SEG, random.Random(7))
        self.db.ensure_village(SEG, random.Random(7))
        self.addCleanup(self.db.conn.close)
        self.ler = next(t for t in self.db.tasks(SEG) if t["title"] == "Ler em inglês")   # 20 páginas, médio
    def task(self, ref, tid=None):
        tid = tid or self.ler["id"]
        return next(t for t in self.db.tasks(ref) if t["id"] == tid)
    def skill_xp(self, name):
        return next(s for s in self.db.skills() if s["name"] == name)["totalXp"]

    def test_partes_xp_ouro_dano_e_status(self):
        boss0 = self.db.boss(SEG)
        hp0 = boss0["hp"]
        gold0 = self.db.gold_balance()
        tot_xp = tot_gold = 0
        for i, n in enumerate([3, 4, 6, 7]):
            r = self.db.complete_task(self.ler["id"], SEG + timedelta(minutes=i), amount=n)
            tot_xp += r["xp"]; tot_gold += r["gold"]
            t = self.task(SEG + timedelta(minutes=i))
            self.assertEqual(t["progress"], [3, 7, 13, 20][i])
            self.assertEqual(t["done"], i == 3)
        self.assertEqual(tot_xp, 25)                   # XP cheio de uma missão média
        self.assertEqual(tot_gold, xprules.gold_for(25))
        self.assertEqual(self.db.gold_balance() - gold0, tot_gold)
        self.assertEqual(hp0 - self.db.boss(SEG)["hp"], 25)   # dano = XP
        self.assertEqual(self.skill_xp("Inglês"), 25)

    def test_passar_da_meta_corta_no_que_falta(self):
        r = self.db.complete_task(self.ler["id"], SEG, amount=50)
        self.assertEqual(r["amount"], 20)
        self.assertEqual(r["xp"], 25)
        self.assertIsNone(self.db.complete_task(self.ler["id"], SEG, amount=5))

    def test_concluir_direto_completa_o_que_falta(self):
        self.db.complete_task(self.ler["id"], SEG, amount=8)
        r = self.db.complete_task(self.ler["id"], SEG)       # botão de concluir
        self.assertEqual(r["amount"], 12)
        self.assertTrue(self.task(SEG)["done"])

    def test_diaria_reseta_no_dia_seguinte(self):
        self.db.complete_task(self.ler["id"], SEG, amount=20)
        amanha = SEG + timedelta(days=1)
        t = self.task(amanha)
        self.assertEqual(t["progress"], 0); self.assertFalse(t["done"])
        self.assertIsNotNone(self.db.complete_task(self.ler["id"], amanha, amount=5))

    def test_desfazer_tira_so_o_ultimo_registro(self):
        self.db.complete_task(self.ler["id"], SEG, amount=5)
        self.db.complete_task(self.ler["id"], SEG + timedelta(minutes=1), amount=7)
        xp_antes = self.skill_xp("Inglês")
        self.assertTrue(self.db.undo_task(self.ler["id"], SEG + timedelta(minutes=2))["ok"])
        self.assertEqual(self.task(SEG + timedelta(minutes=2))["progress"], 5)
        self.assertLess(self.skill_xp("Inglês"), xp_antes)
        # refazendo até o fim, o total continua sendo o XP cheio
        self.db.complete_task(self.ler["id"], SEG + timedelta(minutes=3), amount=15)
        self.assertEqual(self.skill_xp("Inglês"), 25)

    def test_semanal_com_progresso_e_multi_skill(self):
        g = next(s for s in self.db.skills() if s["name"] == "Guitarra")
        f = next(s for s in self.db.skills() if s["name"] == "Físico")
        self.db.add_task("Correr 10 km", f["id"], "hard", "weekly", 10, "km", [g["id"]])
        t = next(t for t in self.db.tasks(SEG) if t["title"] == "Correr 10 km")
        tot = {}
        for d, n in [(0, 3), (2, 3), (4, 4)]:
            r = self.db.complete_task(t["id"], SEG + timedelta(days=d), amount=n)
            for s in r["skills"]:
                tot[s["name"]] = tot.get(s["name"], 0) + s["xp"]
        self.assertEqual(tot["Físico"], 50)
        self.assertEqual(tot["Guitarra"], xprules.secondary_xp(50))
        self.assertTrue(self.task(SEG + timedelta(days=4), t["id"])["done"])
        # semana seguinte zera
        self.assertEqual(self.task(SEG + timedelta(days=7), t["id"])["progress"], 0)

    def test_progresso_derruba_o_chefe_e_desfazer_revive(self):
        hp = self.db.boss(SEG)["hp"]
        self.db.conn.execute("UPDATE bosses SET max_hp = ?", (20,)); self.db.conn.commit()
        self.db.complete_task(self.ler["id"], SEG, amount=10)
        self.db.complete_task(self.ler["id"], SEG + timedelta(minutes=1), amount=10)
        self.db.check_boss_defeat(SEG + timedelta(minutes=1))
        self.assertTrue(self.db.boss(SEG + timedelta(minutes=1))["defeated"])
        self.db.undo_task(self.ler["id"], SEG + timedelta(minutes=2))
        self.assertFalse(self.db.boss(SEG + timedelta(minutes=2))["defeated"])

    def test_raio_x_de_missao_com_progresso(self):
        ing = next(s for s in self.db.skills() if s["name"] == "Inglês")
        self.db.complete_task(self.ler["id"], SEG, amount=5)                         # parcial
        self.db.complete_task(self.ler["id"], SEG + timedelta(days=1), amount=20)    # completa
        x = self.db.skill_xray(ing["id"], 30, SEG + timedelta(days=1, hours=1))
        it = next(i for i in x["items"] if i["title"] == "Ler em inglês")
        self.assertEqual(it["activeDays"], 2)     # dias com registro
        self.assertEqual(it["times"], 1)          # só 1 dia fechou a meta
        self.assertTrue(it["progressTask"])

if __name__ == "__main__":
    unittest.main()
