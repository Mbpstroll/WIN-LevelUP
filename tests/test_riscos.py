"""Cenários de risco: virada de dia/semana com o app aberto, editar e apagar
coisas com histórico, app aberto duas vezes e restaurar backup."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import random
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup.db import Database

SEG = datetime(2026, 11, 23, 9, 0)   # segunda-feira


def missao(db, titulo, ref=SEG):
    return next(t for t in db.tasks(ref) if t["title"] == titulo)


def skill(db, nome):
    return next(s for s in db.skills() if s["name"] == nome)


class Relogio:
    """Troca o 'agora' do banco durante o teste."""
    def __init__(self, quando):
        self.quando = quando
        self._orig = dbmod.now

    def __enter__(self):
        dbmod.now = lambda: self.quando
        return self

    def __exit__(self, *a):
        dbmod.now = self._orig


class Base(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.addCleanup(self.db.conn.close)
        self.db.ensure_boss(SEG, random.Random(7))
        self.db.ensure_village(SEG, random.Random(7))


# ---------- 1. virada de dia e de semana com o app aberto ----------
try:
    from PySide6.QtCore import QCoreApplication, QDate
    from levelup.backend import Backend
    TEM_QT = True
except ImportError:
    TEM_QT = False


@unittest.skipUnless(TEM_QT, "PySide6 não instalado")
class TestViradaComAppAberto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_virada_do_dia_libera_as_diarias(self):
        domingo = datetime(2026, 11, 29, 23, 50)
        with Relogio(domingo) as rel:
            db = Database(":memory:")
            self.addCleanup(db.conn.close)
            be = Backend(db)
            treino = next(t for t in be.tasks if t["title"] == "Treinar 45 minutos")
            be.completeTask(treino["id"])
            self.assertTrue(next(t for t in be.tasks if t["id"] == treino["id"])["done"])

            # passa da meia-noite com o app aberto: o relógio interno percebe a troca de dia
            rel.quando = datetime(2026, 11, 30, 0, 1)     # segunda-feira
            be._today = QDate(2026, 11, 29)
            be._check_day()
            treino_agora = next(t for t in be.tasks if t["id"] == treino["id"])
            self.assertFalse(treino_agora["done"])
            # semana nova: o chefe da semana passada foi pro histórico e tem chefe pra semana nova
            row = db.current_boss_row()
            self.assertEqual(row["week"], "2026-11-30 00:00:00")
            self.assertEqual(db.conn.execute("SELECT COUNT(*) FROM boss_log").fetchone()[0], 1)
            # e o resumo da semana fica pendente pra abrir
            self.assertTrue(be.summaryPending)

    def test_conta_no_dia_certo_perto_da_meia_noite(self):
        with Relogio(datetime(2026, 11, 24, 23, 59, 30)):
            db = Database(":memory:")
            self.addCleanup(db.conn.close)
            t = missao(db, "Treinar 45 minutos", datetime(2026, 11, 24, 23, 59, 30))
            db.complete_task(t["id"])
        # no dia seguinte a diária está livre e o XP de "hoje" não carrega o de ontem
        with Relogio(datetime(2026, 11, 25, 0, 0, 30)):
            self.assertFalse(missao(db, "Treinar 45 minutos", datetime(2026, 11, 25, 0, 0, 30))["done"])
            self.assertEqual(db.profile()["todayXp"], 0)


# ---------- 2. editar missão que já tem histórico ----------
class TestEditarComHistorico(Base):
    def editar(self, t, **mud):
        dados = dict(title=t["title"], skill_id=t["skillId"], difficulty=t["difficulty"],
                     recurrence=t["recurrence"], target=t["target"], unit=t["unit"],
                     extras=list(t["extraSkillIds"]))
        dados.update(mud)
        self.db.update_task(t["id"], **dados)

    def test_mudar_dificuldade_nao_mexe_no_xp_ja_ganho(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        xp = skill(self.db, "Físico")["totalXp"]
        self.editar(t, difficulty="easy")
        self.assertEqual(skill(self.db, "Físico")["totalXp"], xp)
        self.assertEqual(self.db.total_xp(), xp)

    def test_mudar_skill_deixa_o_historico_na_skill_antiga(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        guitarra = skill(self.db, "Guitarra")
        self.editar(t, skill_id=guitarra["id"])
        self.assertEqual(skill(self.db, "Físico")["totalXp"], 50)
        self.assertEqual(skill(self.db, "Guitarra")["totalXp"], 0)
        # e a missão continua concluída hoje (não dá pra ganhar XP de novo trocando a skill)
        self.assertIsNone(self.db.complete_task(t["id"], SEG + timedelta(minutes=5)))

    def test_raio_x_da_skill_antiga_mostra_missao_movida(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        self.editar(t, skill_id=skill(self.db, "Guitarra")["id"])
        x = self.db.skill_xray(skill(self.db, "Físico")["id"], 30, SEG + timedelta(hours=1))
        it = next(i for i in x["items"] if i["title"] == "Treinar 45 minutos")
        self.assertTrue(it["moved"])
        self.assertFalse(it["archived"])

    def test_baixar_a_meta_abaixo_do_feito_conclui_sem_quebrar(self):
        ler = missao(self.db, "Ler em inglês")            # meta 20
        self.db.complete_task(ler["id"], SEG, amount=15)
        self.editar(ler, target=10)
        agora = missao(self.db, "Ler em inglês", SEG + timedelta(minutes=1))
        self.assertTrue(agora["done"])
        self.assertEqual(agora["progress"], 10)
        self.assertIsNone(self.db.complete_task(ler["id"], SEG + timedelta(minutes=2), amount=5))

    def test_trocar_diaria_por_semanal_conta_o_que_ja_foi_feito(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        self.editar(t, recurrence="weekly")
        quarta = SEG + timedelta(days=2)
        self.assertTrue(missao(self.db, "Treinar 45 minutos", quarta)["done"])
        self.assertIsNone(self.db.complete_task(t["id"], quarta))

    def test_subir_a_meta_depois_de_concluir_nao_da_xp_extra(self):
        ler = missao(self.db, "Ler em inglês")            # meta 20, vale 25 XP
        self.db.complete_task(ler["id"], SEG, amount=20)
        self.editar(ler, target=40)
        self.assertTrue(missao(self.db, "Ler em inglês", SEG + timedelta(minutes=1))["done"])
        self.assertIsNone(self.db.complete_task(ler["id"], SEG + timedelta(minutes=2), amount=20))
        self.assertEqual(self.db.total_xp(), 25)
        # no dia seguinte vale a meta nova normalmente
        amanha = SEG + timedelta(days=1)
        self.db.complete_task(ler["id"], amanha, amount=40)
        self.assertEqual(self.db.total_xp(), 50)

    def test_virar_missao_com_progresso_depois_de_concluir_nao_da_xp_extra(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        self.editar(t, target=10, unit="min")
        self.assertIsNone(self.db.complete_task(t["id"], SEG + timedelta(minutes=1), amount=9))
        self.assertEqual(self.db.total_xp(), 50)

    def test_mudar_a_meta_no_meio_nunca_passa_do_xp_cheio(self):
        ler = missao(self.db, "Ler em inglês")            # meta 20, vale 25 XP
        self.db.complete_task(ler["id"], SEG, amount=15)
        self.editar(ler, target=40)
        self.db.complete_task(ler["id"], SEG + timedelta(minutes=1), amount=25)
        self.assertEqual(self.db.total_xp(), 25)          # fecha exatamente no XP cheio
        self.assertEqual(skill(self.db, "Inglês")["totalXp"], 25)

    def test_mudar_o_titulo_atualiza_e_mantem_o_historico(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        self.editar(t, title="Treino de força")
        self.assertEqual(skill(self.db, "Físico")["totalXp"], 50)
        x = self.db.skill_xray(skill(self.db, "Físico")["id"], 30, SEG + timedelta(hours=1))
        self.assertIn("Treino de força", [i["title"] for i in x["items"]])


# ---------- 3. apagar skill ou missão com histórico ----------
class TestApagarComHistorico(Base):
    def test_apagar_missao_mantem_o_xp_ganho(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        nivel = self.db.profile()["level"]
        total = self.db.total_xp()
        self.db.archive_task(t["id"])
        self.assertNotIn(t["id"], [x["id"] for x in self.db.tasks(SEG)])
        self.assertEqual(self.db.total_xp(), total)
        self.assertEqual(skill(self.db, "Físico")["totalXp"], 50)
        self.assertEqual(self.db.profile()["level"], nivel)
        self.assertTrue(self.db.history())                       # histórico continua lá
        self.assertIsNone(self.db.complete_task(t["id"], SEG + timedelta(days=1)))

    def test_apagar_skill_mantem_o_nivel_geral(self):
        t = missao(self.db, "Treinar 45 minutos")
        self.db.complete_task(t["id"], SEG)
        total = self.db.total_xp()
        fisico = skill(self.db, "Físico")
        self.db.archive_skill(fisico["id"])
        self.assertNotIn("Físico", [s["name"] for s in self.db.skills()])
        self.assertEqual(self.db.total_xp(), total)
        # as missões dela saem da lista e o resto do app continua funcionando
        self.assertNotIn("Treinar 45 minutos", [x["title"] for x in self.db.tasks(SEG)])
        self.db.history()
        self.db.stats()
        self.db.weekly_summary(SEG + timedelta(days=7))
        self.db.achievements_view()

    def test_apagar_skill_extra_nao_quebra_a_missao(self):
        t = missao(self.db, "Tocar e cantar uma música em inglês")   # Guitarra + Inglês extra
        self.db.archive_skill(skill(self.db, "Inglês")["id"])
        r = self.db.complete_task(t["id"], SEG)
        self.assertEqual([s["name"] for s in r["skills"]], ["Guitarra"])


# ---------- 4. app aberto duas vezes no mesmo banco ----------
class TestDuasInstancias(unittest.TestCase):
    def test_duas_conexoes_nao_dao_xp_em_dobro(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            a = Database(path)
            b = Database(path)
            try:
                t = missao(a, "Treinar 45 minutos")
                self.assertIsNotNone(a.complete_task(t["id"], SEG))
                # a segunda janela ainda mostrava a missão aberta; o clique dela não registra de novo
                self.assertIsNone(b.complete_task(t["id"], SEG + timedelta(minutes=1)))
                self.assertEqual(b.total_xp(), 50)
            finally:
                a.conn.close()
                b.conn.close()

    def test_trava_de_instancia_unica(self):
        from levelup import single
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "levelup.db"
            primeira = single.acquire(db_path)
            self.assertIsNotNone(primeira)
            self.assertIsNone(single.acquire(db_path))     # segunda abertura percebe a primeira
            primeira.unlock()
            de_novo = single.acquire(db_path)               # depois de fechar, abre normal
            self.assertIsNotNone(de_novo)
            de_novo.unlock()


# ---------- 5. restaurar backup ----------
class TestRestaurarBackup(unittest.TestCase):
    def test_backup_da_migracao_restaura_os_dados(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            db = Database(path)
            t = missao(db, "Treinar 45 minutos")
            db.complete_task(t["id"], SEG)
            total = db.total_xp()
            # finge que o banco é de uma versão antiga pra forçar migração + backup
            db.conn.execute("PRAGMA user_version = 5")
            db.conn.commit()
            db.conn.close()
            db = Database(path)
            db.conn.close()
            backup = Path(tmp) / "levelup.backup-v5.db"
            self.assertTrue(backup.exists())
            # algo deu errado: volta o backup no lugar do banco
            shutil.copy(backup, path)
            db = Database(path)
            try:
                self.assertEqual(db.total_xp(), total)
                ok = db.conn.execute("PRAGMA integrity_check").fetchone()[0]
                self.assertEqual(ok, "ok")
            finally:
                db.conn.close()

    def test_backup_do_install_sh_e_uma_copia_valida(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "levelup.db"
            db = Database(path)
            db.complete_task(missao(db, "Treinar 45 minutos")["id"], SEG)
            total = db.total_xp()
            db.conn.close()
            copia = Path(tmp) / "levelup.backup-antes-1.12.1.db"
            shutil.copy(path, copia)          # é o que o install.sh faz (com o app fechado)
            c = sqlite3.connect(copia)
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            c.close()
            db = Database(copia)
            try:
                self.assertEqual(db.total_xp(), total)
            finally:
                db.conn.close()


if __name__ == "__main__":
    unittest.main()
