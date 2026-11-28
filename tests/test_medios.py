"""Regras do jogo conferidas a fundo: conquistas, resumo semanal, campanha da vila,
vida dos chefes e subir vários níveis de uma vez."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import achievements as ach
from levelup import bosses as bossrules
from levelup import village_data as vdata
from levelup import xp as xprules
from levelup.db import Database, fmt

SEG = datetime(2026, 11, 2, 9, 0)    # uma segunda-feira


def skill(db, nome):
    return next(s for s in db.skills() if s["name"] == nome)


def missao(db, titulo, ref=SEG):
    return next(t for t in db.tasks(ref) if t["title"] == titulo)


def evento(db, quando, xp, skill_id=None, gold=None, task_id=None, completes=1):
    """Registra XP direto no histórico (pra montar cenários longos rápido)."""
    skill_id = skill_id or db.skills()[0]["id"]
    gold = xprules.gold_for(xp) if gold is None else gold
    cur = db.conn.execute(
        "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at, amount, completes, gold) "
        "VALUES(?, ?, ?, ?, ?, 1, ?, ?)", (task_id, skill_id, xp, "teste", fmt(quando), completes, gold))
    db.conn.execute("INSERT INTO xp_event_skills(event_id, skill_id, xp) VALUES(?, ?, ?)",
                    (cur.lastrowid, skill_id, xp))
    db.conn.commit()


class Base(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.addCleanup(self.db.conn.close)
        self.rng = random.Random(3)


# ---------- 6. conquistas ----------
class TestConquistas(Base):
    def tier(self, key):
        r = self.db.conn.execute("SELECT tier FROM achievements WHERE key = ?", (key,)).fetchone()
        return r["tier"] if r else 0

    def test_cada_nivel_abre_exatamente_no_numero_certo(self):
        for a in ach.ACHIEVEMENTS:
            limits = a[6]
            if limits is None:
                self.assertEqual(ach.tier_for(0, None), 0)
                self.assertEqual(ach.tier_for(1, None), 1)
                continue
            self.assertEqual(limits, sorted(limits), a[1])            # limites sempre crescentes
            for i, lim in enumerate(limits):
                self.assertEqual(ach.tier_for(lim - 1, limits), i, (a[1], lim))
                self.assertEqual(ach.tier_for(lim, limits), i + 1, (a[1], lim))

    def test_primeira_vez_e_silenciosa_e_depois_avisa(self):
        self.assertEqual(self.db.sync_achievements(SEG), [])        # histórico antigo: sem aviso
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        novas = {u["key"]: u for u in self.db.sync_achievements(SEG)}
        self.assertIn("aventureiro", novas)                         # 1ª missão concluída
        self.assertEqual(novas["aventureiro"]["tierName"], "Ferro")
        self.assertFalse(novas["aventureiro"]["newTitle"])          # título só no Ouro

    def test_titulo_libera_no_ouro(self):
        self.db.sync_achievements(SEG)
        fis = skill(self.db, "Físico")["id"]
        for i in range(149):
            evento(self.db, SEG + timedelta(minutes=i), 10, fis)
        self.db.sync_achievements(SEG)
        self.assertEqual(self.tier("aventureiro"), 3)               # 149 missões: Prata
        evento(self.db, SEG + timedelta(hours=5), 10, fis)
        novas = {u["key"]: u for u in self.db.sync_achievements(SEG)}
        self.assertEqual(novas["aventureiro"]["tierName"], "Ouro")
        self.assertTrue(novas["aventureiro"]["newTitle"])
        self.assertIn("Incansável", [t["title"] for t in self.db.achievements_view()["titles"]])

    def test_nivel_nunca_volta_mesmo_desfazendo(self):
        self.db.sync_achievements(SEG)
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        self.db.sync_achievements(SEG)
        self.db.undo_task(t["id"], SEG)
        self.db.sync_achievements(SEG)
        self.assertEqual(self.tier("aventureiro"), 1)

    def test_secretas_ficam_escondidas_ate_abrir(self):
        self.db.sync_achievements(SEG)
        view = self.db.achievements_view()
        secretas = next(c for c in view["categories"] if c["key"] == "secretas")["items"]
        self.assertTrue(all(i["hidden"] for i in secretas))
        evento(self.db, datetime(2026, 11, 3, 2, 30), 10)            # missão às 2h30: Coruja
        self.db.sync_achievements(SEG)
        coruja = next(i for c in self.db.achievements_view()["categories"]
                      for i in c["items"] if i["key"] == "coruja")
        self.assertFalse(coruja["hidden"])

    def test_metricas_de_constancia(self):
        fis = skill(self.db, "Físico")["id"]
        for d in range(7):                                         # 7 dias seguidos, 1 semana cheia
            evento(self.db, SEG + timedelta(days=d), 20, fis)
        evento(self.db, SEG + timedelta(days=20), 20, fis)          # volta depois de 13 dias
        evento(self.db, datetime(2026, 11, 25, 7, 30), 20, fis)     # antes das 8h
        m = self.db.achievement_metrics(SEG)
        self.assertEqual(m["best_streak"], 7)
        self.assertEqual(m["perfect_weeks"], 1)
        self.assertEqual(m["active_days"], 9)
        self.assertEqual(m["comeback"], 1)
        self.assertEqual(m["early_missions"], 1)
        self.assertEqual(m["best_day_xp"], 20)

    def test_dia_com_todas_as_diarias(self):
        dia = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
        for t in self.db.tasks(dia):
            if t["recurrence"] == "daily":
                self.db.complete_task(t["id"], dia, amount=t["target"] or None)
        self.assertEqual(self.db.achievement_metrics(dia)["all_dailies_days"], 1)

    def test_colecionador_e_diamante(self):
        self.db.sync_achievements(SEG)
        self.assertEqual(self.tier("colecionador"), 0)
        # finge um histórico enorme: todas as métricas lá em cima
        real = self.db.achievement_metrics
        self.db.achievement_metrics = lambda ref=None: {k: 10 ** 6 for k in real(ref)}
        self.db.sync_achievements(SEG)
        self.assertEqual(self.tier("colecionador"), 1)
        self.assertEqual(self.tier("diamante"), 1)


# ---------- 7. resumo semanal ----------
class TestResumoSemanal(Base):
    def test_numeros_da_semana_batem(self):
        fis, ing = skill(self.db, "Físico")["id"], skill(self.db, "Inglês")["id"]
        anterior = SEG - timedelta(weeks=1)
        evento(self.db, anterior + timedelta(hours=1), 100, fis)                 # semana anterior: 100
        evento(self.db, SEG + timedelta(hours=1), 50, fis)                       # seg 10h: 50
        evento(self.db, SEG + timedelta(days=2, hours=10), 30, ing)              # qua 19h: 30
        evento(self.db, SEG + timedelta(days=2, hours=11), 40, ing)              # qua 20h: 40
        s = self.db.weekly_summary(SEG + timedelta(weeks=1, hours=1))
        self.assertEqual(s["xp"], 120)
        self.assertEqual(s["prevXp"], 100)
        self.assertEqual(s["change"], 20)
        self.assertEqual(s["quests"], 3)
        self.assertEqual(s["activeDays"], 2)
        self.assertEqual(s["bestDay"]["label"], "quarta")
        self.assertEqual(s["bestDay"]["xp"], 70)
        self.assertEqual(s["topSkill"]["name"], "Inglês")
        periodos = {p["label"]: p["xp"] for p in s["rhythmPeriods"]}
        self.assertEqual(periodos["Manhã"], 50)
        self.assertEqual(periodos["Noite"], 70)
        cmp = {x["name"]: x for x in s["skillsCompare"]}
        self.assertEqual((cmp["Físico"]["xp"], cmp["Físico"]["prev"]), (50, 100))
        self.assertEqual(s["idleSkills"], ["Guitarra"])

    def test_diarias_puladas(self):
        treino = missao(self.db, "Treinar 45 minutos")
        criada = SEG - timedelta(days=30)
        self.db.conn.execute("UPDATE tasks SET created_at = ?", (fmt(criada),))
        self.db.conn.execute("UPDATE tasks SET archived = 1 WHERE recurrence = 'daily' AND id != ?",
                             (treino["id"],))
        self.db.conn.commit()
        for d in (0, 1, 2):
            self.db.complete_task(treino["id"], SEG + timedelta(days=d))
        s = self.db.weekly_summary(SEG + timedelta(weeks=1, hours=1))
        pulada = {x["title"]: x for x in s["skipped"]}
        self.assertEqual((pulada["Treinar 45 minutos"]["done"], pulada["Treinar 45 minutos"]["possible"]), (3, 7))

    def test_destaque_do_capitulo_usa_o_capitulo_certo(self):
        self.db.ensure_village(SEG, self.rng)
        evento(self.db, SEG - timedelta(days=60), 0, gold=10 ** 6)
        v = self.db.village(SEG)
        self.db.deliver(v["main"]["id"], 9999, SEG + timedelta(hours=1))           # capítulo 1
        self.db.deliver(v["sides"][0]["id"], 9999, SEG + timedelta(hours=2))       # secundária depois
        s = self.db.weekly_summary(SEG + timedelta(weeks=1, hours=1))
        capitulo = [h for h in s["highlights"] if "campanha" in h["text"]]
        self.assertTrue(capitulo)
        self.assertEqual(capitulo[0]["big"], "Capítulo 1")

    def test_batalha_contra_o_lorde_aparece_com_o_rotulo_dele(self):
        self.db.conn.execute(
            "INSERT INTO bosses(key, name, icon, category, max_hp, week) VALUES(?, ?, ?, ?, ?, ?)",
            (vdata.LORD["key"], vdata.LORD["name"], vdata.LORD["icon"], "epic", 500,
             "2026-11-02 00:00:00"))
        self.db.conn.commit()
        evento(self.db, SEG + timedelta(hours=1), 50)
        self.db.ensure_boss(SEG + timedelta(weeks=1), self.rng)
        s = self.db.weekly_summary(SEG + timedelta(weeks=1, hours=1))
        self.assertEqual(s["battle"]["categoryLabel"], "Senhor da guerra")


# ---------- 8. campanha da vila inteira ----------
class TestCampanha(Base):
    def entregar_principal(self, quando):
        v = self.db.village(quando)
        self.assertTrue(v["hasMain"], "sem missão principal")
        self.assertIsNotNone(self.db.deliver(v["main"]["id"], 10 ** 6, quando))
        self.db.ensure_village(quando, self.rng)
        return v["main"]

    def test_campanha_do_inicio_ao_fim(self):
        evento(self.db, SEG - timedelta(days=60), 0, gold=10 ** 7)      # ouro de sobra (fora da média de 14 dias)
        quando = SEG
        self.db.ensure_boss(quando, self.rng)
        self.db.ensure_village(quando, self.rng)
        vistos = []
        for _ in range(14):                                              # capítulos 1 a 14
            vistos.append(self.entregar_principal(quando)["chapter"])
        self.assertEqual(vistos, list(range(1, 15)))
        self.assertTrue(self.db.lord_due())
        # chefe da semana ainda vivo; na virada da semana o Lorde entra no lugar dele
        quando = SEG + timedelta(weeks=1)
        self.db.ensure_boss(quando, self.rng)
        self.assertEqual(self.db.boss(quando)["name"], vdata.LORD["name"])
        self.assertTrue(self.db.boss(quando)["isLord"])
        # capítulo 15 (o cerco) sai, e o 16 fica travado até o Lorde cair
        self.assertEqual(self.entregar_principal(quando)["chapter"], 15)
        v = self.db.village(quando)
        self.assertTrue(v["mainLocked"])
        self.assertFalse(v["hasMain"])
        # Lorde sobrevive: volta na semana seguinte (tentativa 2), festival continua travado
        quando += timedelta(weeks=1)
        self.db.ensure_boss(quando, self.rng)
        b = self.db.boss(quando)
        self.assertTrue(b["isLord"])
        self.assertEqual(b["attempt"], 2)
        # derrota o Lorde: festival abre
        evento(self.db, quando + timedelta(hours=1), b["maxHp"])
        self.assertTrue(self.db.check_boss_defeat(quando + timedelta(hours=1)))
        self.db.ensure_village(quando, self.rng)
        self.assertEqual(self.entregar_principal(quando)["chapter"], 16)
        v = self.db.village(quando)
        self.assertTrue(v["campaignDone"])
        # pós-campanha: 5 projetos e depois acaba
        posts = [self.entregar_principal(quando)["title"] for _ in range(5)]
        self.assertEqual(posts, [p[0] for p in vdata.POST_CAMPAIGN])
        self.assertFalse(self.db.village(quando)["hasMain"])
        # e o Lorde não volta mais: semana seguinte é chefe comum
        quando += timedelta(weeks=1)
        self.db.ensure_boss(quando, self.rng)
        self.assertFalse(self.db.boss(quando)["isLord"])
        m = self.db.achievement_metrics(quando)
        self.assertEqual((m["act1"], m["act2"], m["act3"], m["campaign_done"], m["post_done"],
                          m["lord_defeated"]), (1, 1, 1, 1, 1, 1))

    def test_secundarias_nao_repetem_nas_ultimas_60(self):
        evento(self.db, SEG - timedelta(days=60), 0, gold=10 ** 7)
        self.db.ensure_village(SEG, self.rng)
        chaves = []
        for _ in range(110):
            v = self.db.village(SEG)
            self.assertEqual(len(v["sides"]), 3)
            pedido = v["sides"][0]
            chaves.append(self.db.conn.execute(
                "SELECT key FROM village_requests WHERE id = ?", (pedido["id"],)).fetchone()["key"])
            self.db.deliver(pedido["id"], 10 ** 6, SEG)
            self.db.ensure_village(SEG, self.rng)
        for i, k in enumerate(chaves):
            janela = chaves[max(0, i - 57):i]       # 60 últimas criadas (contando as 3 ativas)
            self.assertNotIn(k, janela, f"{k} repetiu cedo demais")

    def test_custo_acompanha_o_ritmo_de_ouro(self):
        self.assertEqual(self.db._cost(1, SEG), 40)                     # sem histórico: 40 por dia
        for d in range(14):
            evento(self.db, SEG - timedelta(days=d + 1), 60, gold=60)
        self.assertEqual(self.db._cost(1, SEG), 60)
        self.assertEqual(self.db._cost(2, SEG), 120)
        self.assertEqual(self.db._cost(0.1, SEG), 15)                   # mínimo 15


# ---------- 9. vida dos chefes ----------
class TestVidaDoChefe(Base):
    def test_sem_historico_usa_300(self):
        for cat, (_, _, mult) in bossrules.CATEGORIES.items():
            esperado = max(bossrules.MIN_HP, -(-int(300 * mult) // 10) * 10)
            self.assertEqual(bossrules.hp_for(cat, 0), esperado)

    def test_media_das_ultimas_4_semanas_ativas(self):
        # semanas: -1: 400, -2: 0 (de folga), -3: 200, -4: 600, -5: 1000 (fora da conta)
        for semanas, xp in [(1, 400), (3, 200), (4, 600), (5, 1000)]:
            evento(self.db, SEG - timedelta(weeks=semanas) + timedelta(hours=1), xp)
        self.assertEqual(self.db._avg_weekly_xp(SEG), 400)                 # (400+200+600)/3
        self.assertEqual(bossrules.hp_for("medium", 400), 340)            # 400 x 0,85

    def test_vida_minima(self):
        self.assertEqual(bossrules.hp_for("easy", 10), bossrules.MIN_HP)

    def test_sobreviveu_volta_cheio_e_conta_a_tentativa(self):
        self.db.ensure_boss(SEG, self.rng)
        evento(self.db, SEG + timedelta(hours=1), 10)
        self.db.ensure_boss(SEG + timedelta(weeks=1), self.rng)
        b = self.db.boss(SEG + timedelta(weeks=1))
        self.assertEqual(b["attempt"], 2)
        self.assertEqual(b["damage"], 0)
        self.assertEqual(b["hp"], b["maxHp"])
        # pulando 3 semanas sem abrir o app, conta as 3
        self.db.ensure_boss(SEG + timedelta(weeks=4), self.rng)
        self.assertEqual(self.db.boss(SEG + timedelta(weeks=4))["attempt"], 5)

    def test_vida_do_lorde_e_capitaes(self):
        for semanas in (1, 2, 3, 4):
            evento(self.db, SEG - timedelta(weeks=semanas) + timedelta(hours=1), 500)
        self.assertEqual(self.db._lord_hp(SEG), 800)                       # 500 x 1,6
        for i, k in enumerate(["goblin", "orc", "zumbi"]):
            self.db.conn.execute(
                "INSERT INTO bosses(key, name, icon, category, max_hp, week, defeated_at) "
                "VALUES(?, ?, '?', 'easy', 100, ?, ?)", (k, k, fmt(SEG), fmt(SEG)))
        self.db.conn.commit()
        self.assertEqual(self.db._lord_hp(SEG), 680)                       # -15%
        for k in ["kobold", "soldado", "esqueleto", "mumia", "golem", "demonio"]:
            self.db.conn.execute(
                "INSERT INTO bosses(key, name, icon, category, max_hp, week, defeated_at) "
                "VALUES(?, ?, '?', 'hard', 100, ?, ?)", (k, k, fmt(SEG), fmt(SEG)))
        self.db.conn.commit()
        self.assertEqual(self.db._lord_hp(SEG), 480)                       # trava em -40%


# ---------- 10. subir vários níveis de uma vez ----------
class TestVariosNiveis(Base):
    def test_curva_e_pulo_de_nivel(self):
        info = xprules.level_info(0, xprules.SKILL_BASE)
        self.assertEqual(info["level"], 1)
        # XP pra sair do 1 e do 2 juntos cai direto no 3
        total = xprules.xp_to_next(1, xprules.SKILL_BASE) + xprules.xp_to_next(2, xprules.SKILL_BASE)
        self.assertEqual(xprules.level_info(total, xprules.SKILL_BASE)["level"], 3)
        self.assertEqual(xprules.level_info(total, xprules.SKILL_BASE)["xpInto"], 0)


if __name__ == "__main__":
    unittest.main()
