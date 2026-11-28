"""Review das skills (v1.20.0).

Regras:
- tendência: XP por dia dos últimos 14 dias contra os 14 anteriores; até 20% é "estável"
- "começando" nas 3 primeiras semanas da skill
- parada (limite que se adapta às missões da skill):
  diárias: 3 dias de missão sem XP, sem contar hoje nem os dias fora da diária
  semanais: a semana passada inteira (seg a dom) e esta sem XP
  únicas pendentes: 14 dias inteiros sem XP
- selo: parada, ou queda de mais de 40% e de pelo menos 25 XP; nunca sem missões ou sem XP
"""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup.db import Database

INICIO = datetime(2026, 9, 7, 8, 0)      # segunda, bem antes de tudo
SEG = datetime(2026, 11, 16, 8, 0)       # segunda
SEG_QUA_SEX = 0b0010101


def dia(n, hora=9):
    """Dia n a partir da segunda SEG (negativo = antes)."""
    return SEG + timedelta(days=n, hours=hora - 8)


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = INICIO
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.db.ensure_boss(INICIO, random.Random(5))
        self.skill = self.db.add_skill("Corpo", "💪", "#d06a55")

    def criar(self, titulo, rec="daily", dif="medium", quando=None, skill=None, **kw):
        self.agora = quando or INICIO
        return self.db.add_task(titulo, skill or self.skill, dif, rec, **kw)

    def fazer(self, tid, quando):
        self.agora = quando
        self.assertIsNotNone(self.db.complete_task(tid, ref=quando))

    def review(self, quando, skill=None):
        self.agora = quando
        return self.db.skill_review(quando)[skill or self.skill]


class TestUltimoXp(Base):
    def test_rotulos(self):
        t = self.criar("Água")
        self.fazer(t, dia(0))
        self.assertEqual(self.review(dia(0, 20))["lastLabel"], "hoje")
        self.assertEqual(self.review(dia(1))["lastLabel"], "ontem")
        self.assertEqual(self.review(dia(6))["lastLabel"], "há 6 dias")
        self.assertEqual(self.review(dia(6))["daysAgo"], 6)

    def test_nunca_ganhou_xp_nao_tem_selo(self):
        self.criar("Água")
        r = self.review(dia(0))
        self.assertEqual(r["lastLabel"], "")
        self.assertEqual(r["daysAgo"], -1)
        self.assertFalse(r["stale"])
        self.assertFalse(r["badge"])

    def test_xp_de_missao_extra_conta(self):
        outra = self.db.add_skill("Mente", "📘", "#5f9fd1")
        t = self.criar("Caminhar lendo", skill=outra, extras=[self.skill])
        self.fazer(t, dia(0))
        r = self.review(dia(2))
        self.assertEqual(r["lastLabel"], "há 2 dias")
        self.assertTrue(r["hasMissions"])


class TestTendencia(Base):
    def setUp(self):
        super().setUp()
        # missões únicas médias (25 XP cada), existentes desde INICIO
        self.ts = [self.criar(f"M{i}", rec="once") for i in range(8)]
        self.pend = self.criar("Pendente", rec="once")   # pra skill ter missão pra fazer

    def xp_em(self, n, dia_n):
        """n missões de 25 XP no dia dia_n (cada única só vale uma vez)."""
        for _ in range(n):
            self.fazer(self.ts.pop(0), dia(dia_n))

    def test_caindo_forte_acende_o_selo(self):
        self.xp_em(4, -20)        # janela anterior: 100 XP
        self.xp_em(2, 0)          # janela atual: 50 XP
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "down")
        self.assertEqual(r["trendLabel"], "↘ caindo 50%")
        self.assertTrue(r["dropping"])
        self.assertTrue(r["badge"])
        self.assertFalse(r["stale"])
        self.assertEqual(r["reason"], "O XP caiu 50% nas últimas 2 semanas")

    def test_estavel_ate_20_por_cento(self):
        self.xp_em(4, -20)        # 100
        self.xp_em(3, -5)         # 75 (-25%) seria caindo;
        self.xp_em(1, 0)          # 100 no total: igual
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "flat")
        self.assertEqual(r["trendLabel"], "→ estável")
        self.assertFalse(r["badge"])

    def test_caindo_sem_selo_quando_a_queda_e_pequena(self):
        self.xp_em(4, -20)        # 100
        self.xp_em(3, 0)          # 75: -25%, caindo mas abaixo de 40%
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "down")
        self.assertFalse(r["dropping"])
        self.assertFalse(r["badge"])

    def test_subindo(self):
        self.xp_em(2, -20)        # 50
        self.xp_em(3, 0)          # 75: +50%
        self.assertEqual(self.review(dia(0, 20))["trendLabel"], "↗ subindo 50%")

    def test_subindo_vezes(self):
        self.xp_em(2, -20)        # 50
        self.xp_em(5, 0)          # 125: 2,5x
        self.assertEqual(self.review(dia(0, 20))["trendLabel"], "↗ subindo 2,5x")

    def test_voltou_depois_de_duas_semanas_paradas(self):
        self.xp_em(1, -40)        # skill com histórico, mas nada na janela anterior
        self.xp_em(1, 0)
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "up")
        self.assertEqual(r["trendLabel"], "↗ subindo")

    def test_sem_xp_nas_duas_janelas(self):
        self.xp_em(1, -40)
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "none")
        self.assertEqual(r["trendLabel"], "")

    def test_queda_pequena_em_xp_nao_acende(self):
        # 20 XP pra 10 XP é -50%, mas a diferença é menor que uma missão Média
        a = self.criar("Fácil 1", rec="once", dif="easy")
        b = self.criar("Fácil 2", rec="once", dif="easy")
        c = self.criar("Fácil 3", rec="once", dif="easy")
        self.fazer(a, dia(-20))
        self.fazer(b, dia(-20))
        self.fazer(c, dia(0))
        r = self.review(dia(0, 20))
        self.assertEqual(r["trend"], "down")
        self.assertFalse(r["dropping"])
        self.assertFalse(r["badge"])


class TestComecando(Base):
    def test_tres_primeiras_semanas(self):
        self.agora = dia(-10)
        nova = self.db.add_skill("Nova", "⭐", "#4fb0b0")
        t = self.criar("Código", skill=nova, quando=dia(-10))
        self.fazer(t, dia(-10))
        self.assertEqual(self.review(dia(10), nova)["trend"], "new")
        self.assertEqual(self.review(dia(10), nova)["trendLabel"], "🌱 começando")
        self.assertNotEqual(self.review(dia(11), nova)["trend"], "new")

    def test_comecando_ainda_pode_ficar_parada(self):
        self.agora = dia(-6)
        nova = self.db.add_skill("Nova", "⭐", "#4fb0b0")
        t = self.criar("Código", skill=nova, quando=dia(-6))
        self.fazer(t, dia(-6))
        r = self.review(dia(0), nova)
        self.assertEqual(r["trend"], "new")
        self.assertTrue(r["stale"])
        self.assertTrue(r["badge"])

    def test_janela_anterior_parcial_compara_por_dia(self):
        # skill com 25 dias: a janela anterior só tem 12 dias de existência
        self.agora = dia(-25)
        nova = self.db.add_skill("Nova", "⭐", "#4fb0b0")
        ts = [self.criar(f"U{i}", rec="once", skill=nova, quando=dia(-25)) for i in range(4)]
        self.criar("Pendente", rec="once", skill=nova, quando=dia(-25))
        self.fazer(ts[0], dia(-20))
        self.fazer(ts[1], dia(-18))          # 50 XP em 12 dias
        self.fazer(ts[2], dia(-3))
        self.fazer(ts[3], dia(0))            # 50 XP em 14 dias: -14% por dia, estável
        r = self.review(dia(0, 20), nova)
        self.assertEqual(r["trend"], "flat")


class TestParadaDiarias(Base):
    def test_hoje_nao_conta(self):
        t = self.criar("Água")
        self.fazer(t, dia(0))                 # segunda
        r = self.review(dia(3))               # quinta de manhã: terça e quarta perdidas
        self.assertEqual(r["missedDays"], 2)
        self.assertFalse(r["stale"])
        r = self.review(dia(4))               # sexta: ter, qua, qui
        self.assertEqual(r["missedDays"], 3)
        self.assertTrue(r["stale"])
        self.assertTrue(r["badge"])
        self.assertEqual(r["reason"], "Sem XP em 3 dias de missão")

    def test_dia_fora_da_diaria_nao_conta(self):
        t = self.criar("Academia", weekdays=SEG_QUA_SEX)
        self.fazer(t, dia(0))                 # segunda
        self.assertEqual(self.review(dia(3))["missedDays"], 1)    # quinta: só quarta
        r = self.review(dia(7))               # segunda seguinte: quarta e sexta
        self.assertEqual(r["missedDays"], 2)
        self.assertFalse(r["stale"])
        r = self.review(dia(8))               # terça: quarta, sexta, segunda
        self.assertEqual(r["missedDays"], 3)
        self.assertTrue(r["stale"])

    def test_feita_fora_do_dia_zera(self):
        t = self.criar("Academia", weekdays=SEG_QUA_SEX)
        self.fazer(t, dia(0))
        self.fazer(t, dia(5))                 # sábado, fora do dia: vale
        r = self.review(dia(8))               # terça: só a segunda perdida
        self.assertEqual(r["missedDays"], 1)
        self.assertFalse(r["stale"])

    def test_diaria_nova_nao_conta_antes_de_existir(self):
        u = self.criar("Única antiga", rec="once")
        self.criar("Pendente", rec="once")
        self.fazer(u, dia(-10))
        self.criar("Água", quando=dia(-1, 10))   # criada ontem
        r = self.review(dia(0))
        self.assertEqual(r["missedDays"], 1)
        self.assertFalse(r["stale"])

    def test_missao_excluida_nao_conta(self):
        t = self.criar("Água")
        self.fazer(t, dia(0))
        self.agora = dia(1)
        self.db.archive_task(t)
        r = self.review(dia(10))
        self.assertFalse(r["hasMissions"])
        self.assertFalse(r["badge"])


class TestParadaSemanais(Base):
    def test_uma_semana_inteira_sem_xp(self):
        t = self.criar("Faxina", rec="weekly")
        self.fazer(t, dia(-1))                # domingo da semana anterior a SEG
        self.assertFalse(self.review(dia(6))["stale"])     # domingo: ainda na semana seguinte
        r = self.review(dia(7))               # segunda: a semana de SEG passou inteira sem XP
        self.assertTrue(r["stale"])
        self.assertEqual(r["reason"], "Uma semana inteira sem XP")

    def test_feita_toda_semana_em_dias_diferentes_nao_acende(self):
        t = self.criar("Faxina", rec="weekly")
        self.fazer(t, dia(0))                 # segunda
        self.fazer(t, dia(13))                # domingo da semana seguinte (13 dias depois)
        for n in range(1, 14):
            self.assertFalse(self.review(dia(n))["stale"], n)

    def test_semanal_criada_no_meio_da_semana_passada(self):
        u = self.criar("Única", rec="once")
        self.criar("Pendente", rec="once", quando=dia(-1))
        self.fazer(u, dia(-20))
        self.criar("Faxina", rec="weekly", quando=dia(2))   # quarta
        r = self.review(dia(7))
        self.assertFalse(r["stale"])


class TestParadaUnicas(Base):
    def test_catorze_dias_inteiros(self):
        u = self.criar("Feita", rec="once")
        self.criar("Pendente", rec="once")
        self.fazer(u, dia(0))
        self.assertFalse(self.review(dia(14))["stale"])     # 13 dias inteiros
        r = self.review(dia(15))
        self.assertTrue(r["stale"])
        self.assertEqual(r["reason"], "14 dias sem XP")

    def test_unica_concluida_nao_e_missao_pra_fazer(self):
        u = self.criar("Feita", rec="once")
        self.fazer(u, dia(0))
        r = self.review(dia(40))
        self.assertFalse(r["hasMissions"])
        self.assertFalse(r["badge"])

    def test_unica_nova_conta_da_criacao(self):
        u = self.criar("Feita", rec="once")
        self.fazer(u, dia(-30))
        self.criar("Pendente", rec="once", quando=dia(-5))
        self.assertFalse(self.review(dia(0))["stale"])


class TestSemMissoes(Base):
    def test_sem_missoes_nunca_tem_selo(self):
        ts = [self.criar(f"U{i}", rec="once") for i in range(4)]
        for t in ts[:3]:
            self.fazer(t, dia(-20))
        self.fazer(ts[3], dia(-1))
        r = self.review(dia(30))
        self.assertFalse(r["hasMissions"])
        self.assertFalse(r["stale"])
        self.assertFalse(r["badge"])
        self.assertEqual(r["reason"], "")

    def test_skill_excluida_fica_de_fora(self):
        outra = self.db.add_skill("Velha", "⭐", "#4fb0b0")
        self.db.archive_skill(outra)
        self.assertNotIn(outra, self.db.skill_review(dia(0)))

    def test_so_le_o_historico(self):
        t = self.criar("Água")
        self.fazer(t, dia(0))
        antes = self.db.conn.total_changes
        self.db.skill_review(dia(10))
        self.assertEqual(self.db.conn.total_changes, antes)


class TestMorador(unittest.TestCase):
    def test_cada_skill_tem_seu_morador(self):
        from levelup.telegram_bot import miss_line, MISS
        self.assertEqual(miss_line("Corpo")["name"], "Tormo, o ferreiro")
        self.assertEqual(miss_line("Físico")["name"], "Tormo, o ferreiro")      # nome antigo
        self.assertEqual(miss_line("Programação")["name"], "Mestra Engrenagem")
        self.assertEqual(miss_line("Cardio")["name"], "Borin, o guardião")
        for linhas in MISS.values():
            self.assertGreaterEqual(len(linhas), 2)

    def test_frase_fixa_no_dia(self):
        from levelup.telegram_bot import miss_line
        self.assertEqual(miss_line("Mente", 10)["line"], miss_line("Mente", 10)["line"])
        self.assertNotEqual(miss_line("Mente", 10)["line"], miss_line("Mente", 11)["line"])


if __name__ == "__main__":
    unittest.main()
