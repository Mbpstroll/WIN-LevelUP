"""Bestiário (v1.14.0): todos os monstros e o que aconteceu com cada um. Só lê o histórico."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup import bosses as bossrules
from levelup import village_data as vdata
from levelup.db import Database, monday_of

SEG = datetime(2026, 11, 16, 8, 0)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = SEG
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.rng = random.Random(3)
        # aqui o assunto é o chefe: sem capangas (eles curam o chefe e têm teste próprio)
        self.db.set_setting("minions_since", "2999-01-01")
        self.db.ensure_boss(SEG, self.rng)
        sk = self.db.add_skill("Físico", "💪", "#d06a55")
        self.epica = self.db.add_task("Treino épico", sk, "epic", "daily")
        self.facil = self.db.add_task("Alongar", sk, "easy", "daily")

    def em(self, quando):
        self.agora = quando
        self.db.ensure_boss(quando, self.rng)

    def grupo(self, b, key):
        return next(g for g in b["groups"] if g["key"] == key)

    def ficha(self, key, ref=None):
        b = self.db.bestiary(ref or self.agora)
        return next(e for g in b["groups"] if g["key"] == "all" for e in g["items"] if e["key"] == key)

    def atual(self):
        return self.db.current_boss_row()

    def derrotar_na_semana(self, inicio):
        """Faz missões épicas todo dia até o chefe cair."""
        for d in range(7):
            dia = inicio + timedelta(days=d, hours=2)
            self.db.complete_task(self.epica, dia)
            if self.db.check_boss_defeat(dia):
                return dia
        return None


class TestCatalogo(Base):
    def test_todos_os_monstros_aparecem(self):
        b = self.db.bestiary(SEG)
        catalogo = sum(len(v) for v in bossrules.BESTIARY.values())
        self.assertEqual(b["total"], catalogo + 1)                  # + o Lorde
        self.assertEqual([g["key"] for g in b["groups"]], ["all", "easy", "medium", "hard", "epic", "lord", "minions"])
        todos = b["groups"][0]
        # cada monstro uma vez só: os chefes e, desde a v1.15.1, os capangas também
        self.assertEqual(todos["total"], b["total"] + b["minionsTotal"])
        self.assertEqual(len({e["key"] for e in todos["items"]}), todos["total"])
        self.assertEqual(todos["defeated"], b["defeated"] + b["minionsDefeated"])
        lord = self.grupo(b, "lord")
        self.assertEqual(lord["items"][0]["key"], vdata.LORD["key"])
        self.assertEqual(lord["total"], 1 + len(vdata.CAPTAIN_KEYS))
        self.assertEqual(b["captainsTotal"], len(vdata.CAPTAIN_KEYS))
        self.assertEqual(b["defeated"], 0)

    def test_comeco_so_o_chefe_atual_e_conhecido(self):
        b = self.db.bestiary(SEG)
        cur = self.atual()
        self.assertEqual(b["currentKey"], cur["key"])
        conhecidos = {e["key"] for g in b["groups"] if g["key"] != "minions"
                      for e in g["items"] if e["known"]}
        self.assertEqual(conhecidos, {cur["key"]})
        e = self.ficha(cur["key"])
        self.assertEqual(e["status"], "fighting")
        self.assertTrue(e["fightingNow"])
        self.assertEqual(e["weeks"], 1)

    def test_lorde_tem_nome_mas_nao_foi_enfrentado(self):
        e = self.ficha(vdata.LORD["key"])
        self.assertFalse(e["known"])
        self.assertTrue(e["revealed"])
        self.assertEqual(e["status"], "unknown")
        self.assertEqual(e["categoryLabel"], "Senhor da guerra")

    def test_so_le_o_historico(self):
        antes = self.db.conn.total_changes
        self.db.bestiary(SEG)
        self.assertEqual(self.db.conn.total_changes, antes)

    def test_chefe_atual_tem_a_chave(self):
        self.assertEqual(self.db.boss(SEG)["key"], self.atual()["key"])


class TestBatalhas(Base):
    def test_derrotado_na_primeira_semana(self):
        key = self.atual()["key"]
        max_hp = self.atual()["max_hp"]
        quando = self.derrotar_na_semana(SEG)
        self.assertIsNotNone(quando)
        e = self.ficha(key)
        self.assertEqual(e["status"], "defeated")
        self.assertEqual(e["timesDefeated"], 1)
        self.assertEqual(e["firstDefeated"], quando.strftime("%d/%m/%Y"))
        self.assertEqual(e["fastestWeeks"], 1)
        self.assertEqual(e["weeks"], 1)
        self.assertEqual(e["damage"], max_hp)                      # dano passa da vida mas conta até ela
        self.assertEqual(self.db.bestiary(SEG)["defeated"], 1)

    def test_sobreviveu_uma_semana_e_caiu_na_segunda(self):
        key = self.atual()["key"]
        self.db.complete_task(self.facil, SEG + timedelta(hours=1))   # 10 de dano só
        self.em(SEG + timedelta(weeks=1))
        self.assertEqual(self.atual()["key"], key)                  # voltou
        e = self.ficha(key)
        self.assertEqual((e["status"], e["weeks"], e["damage"]), ("fighting", 2, 10))
        self.derrotar_na_semana(SEG + timedelta(weeks=1))
        e = self.ficha(key)
        self.assertEqual((e["status"], e["fastestWeeks"], e["weeks"]), ("defeated", 2, 2))

    def test_semana_fechada_nao_conta_duas_vezes(self):
        key = self.atual()["key"]
        self.derrotar_na_semana(SEG)
        self.em(SEG + timedelta(weeks=1))                           # fecha a semana no registro
        e = self.ficha(key)
        if self.atual()["key"] != key:
            self.assertEqual(e["weeks"], 1)
            self.assertFalse(e["fightingNow"])

    def test_recuou_sem_ser_derrotado(self):
        key = self.atual()["key"]
        # um chefe novo toma o lugar sem o anterior cair (ex: o Lorde chegando)
        self.db._spawn_boss(monday_of(SEG + timedelta(weeks=1)), self.rng, avoid_key=key)
        self.db.conn.commit()
        e = self.ficha(key)
        self.assertEqual(e["status"], "escaped")
        self.assertEqual(e["statusLabel"], "Recuou")
        self.assertFalse(e["fightingNow"])

    def test_derrotado_e_enfrentado_de_novo(self):
        key = self.atual()["key"]
        self.derrotar_na_semana(SEG)
        # o mesmo monstro volta mais tarde
        self.db.conn.execute(
            "INSERT INTO bosses(key, name, icon, category, max_hp, week) "
            "SELECT key, name, icon, category, max_hp, ? FROM bosses WHERE key = ? LIMIT 1",
            (dbmod.fmt(monday_of(SEG + timedelta(weeks=3))), key))
        self.db.conn.commit()
        e = self.ficha(key, SEG + timedelta(weeks=3))
        self.assertEqual(e["status"], "defeated")
        self.assertTrue(e["fightingNow"])
        self.assertEqual(e["encounters"], 2)

    def test_capitao_aparece_no_grupo_do_lorde(self):
        # força um capitão como chefe e derrota
        self.db.conn.execute("UPDATE bosses SET key = 'goblin', name = 'Goblin Saqueador', icon = '👺', "
                             "category = 'easy' WHERE id = ?", (self.atual()["id"],))
        self.db.conn.commit()
        self.derrotar_na_semana(SEG)
        b = self.db.bestiary(SEG)
        self.assertEqual(b["captainsDefeated"], 1)
        lord_group = self.grupo(b, "lord")
        gob = next(e for e in lord_group["items"] if e["key"] == "goblin")
        self.assertEqual(gob["status"], "defeated")
        self.assertTrue(gob["captain"])
        self.assertEqual(lord_group["defeated"], 1)


if __name__ == "__main__":
    unittest.main()
