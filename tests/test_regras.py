"""Regras puras: XP, níveis, ouro e sorteio de chefes."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import bosses
from levelup import xp


class TestXP(unittest.TestCase):
    def test_progresso_fecha_no_xp_cheio(self):
        # registrar aos poucos tem que somar exatamente o XP da missão
        for full in (10, 25, 50, 100):
            for target in (1, 3, 7, 20, 30):
                for passo in (1, 2, 5):
                    total, feito = 0, 0
                    while feito < target:
                        novo = min(target, feito + passo)
                        total += xp.proportional(full, feito, novo, target)
                        feito = novo
                    self.assertEqual(total, full, (full, target, passo))

    def test_skill_extra_ganha_metade(self):
        self.assertEqual(xp.secondary_xp(10), 5)
        self.assertEqual(xp.secondary_xp(25), 13)
        self.assertEqual(xp.secondary_xp(100), 50)

    def test_ouro_e_metade_do_xp(self):
        self.assertEqual([xp.gold_for(v) for v in (10, 25, 50, 100)], [5, 12, 25, 50])

    def test_curva_de_nivel(self):
        self.assertEqual(xp.level_info(0, xp.SKILL_BASE)["level"], 1)
        self.assertEqual(xp.level_info(99, xp.SKILL_BASE)["level"], 1)
        self.assertEqual(xp.level_info(100, xp.SKILL_BASE)["level"], 2)
        # cada nível pede mais XP que o anterior
        custos = [xp.xp_to_next(n, xp.SKILL_BASE) for n in range(1, 20)]
        self.assertEqual(custos, sorted(custos))


class TestChefes(unittest.TestCase):
    def test_chances_por_categoria(self):
        rng = random.Random(42)
        contagem = {k: 0 for k in bosses.CATEGORIES}
        n = 20000
        for _ in range(n):
            contagem[bosses.roll(rng)["category"]] += 1
        for cat, (_, chance, _) in bosses.CATEGORIES.items():
            self.assertAlmostEqual(contagem[cat] / n * 100, chance, delta=2, msg=cat)

    def test_nao_repete_o_chefe_anterior(self):
        rng = random.Random(1)
        for _ in range(500):
            self.assertNotEqual(bosses.roll(rng, avoid_key="goblin")["key"], "goblin")

    def test_vida_minima(self):
        self.assertGreaterEqual(bosses.hp_for("easy", 1), bosses.MIN_HP)


if __name__ == "__main__":
    unittest.main()
