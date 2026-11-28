"""Relatório pro Claude (v1.21.0 e v1.21.1).

Regras:
- janela principal: as últimas 4 semanas inteiras (seg a dom), a semana atual à parte
- com menos de 7 dias desde o primeiro XP (v1.21.1, opção B): a janela vai do primeiro XP
  até agora, "cumprida" conta só dias inteiros (até ontem) e hoje aparece à parte
- singular e plural certos (1 dia, 1 vez, 1 registro parcial)
- diária: "cumprida X de Y dias" conta só os dias em que ela valia e depois de criada;
  feita fora do dia aparece separada
- semanal: "X de Y semanas", só as semanas inteiras depois de criada
- ritmo: XP médio em dia útil e no fim de semana, por dia da semana e por horário
- só lê o banco; gravado de uma vez (sem arquivo pela metade)
- onde fica: Documentos/Level UP com o banco padrão, ao lado do banco nos outros casos,
  LEVELUP_REPORT_DIR troca a pasta, banco em memória não grava
"""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import os
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod
from levelup import report
from levelup.db import Database

INICIO = datetime(2026, 9, 28, 8, 0)     # segunda
HOJE = datetime(2026, 11, 26, 15, 0)     # quinta. Janela: 26/10 a 22/11; semana atual desde 23/11
JAN = datetime(2026, 10, 26)             # primeiro dia da janela (segunda)
SEG_QUA_SEX = 0b0010101


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = INICIO
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.db.ensure_boss(INICIO, random.Random(5))
        self.corpo = self.db.add_skill("Corpo", "💪", "#d06a55")
        self.mente = self.db.add_skill("Mente", "📘", "#5f9fd1")

    def criar(self, titulo, rec="daily", dif="medium", quando=None, skill=None, **kw):
        self.agora = quando or INICIO
        return self.db.add_task(titulo, skill or self.corpo, dif, rec, **kw)

    def fazer(self, tid, quando, amount=None):
        self.agora = quando
        self.assertIsNotNone(self.db.complete_task(tid, ref=quando, amount=amount))

    def historico(self):
        """Um XP antigo (28/09), pra o relatório usar a janela normal de 4 semanas."""
        self.db.conn.execute(
            "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) VALUES(NULL, ?, 10, 'Antigo', ?)",
            (self.corpo, dbmod.fmt(INICIO)))
        self.db.conn.commit()

    def texto(self, quando=HOJE):
        self.agora = quando
        return report.build_report(self.db, quando)

    def bloco(self, texto, titulo):
        """As linhas da missão `titulo` (do título até a próxima missão)."""
        linhas = texto.splitlines()
        i = next(i for i, l in enumerate(linhas) if l.startswith(f"- **{titulo}**"))
        out = [linhas[i]]
        for l in linhas[i + 1:]:
            if not l.startswith("  - "):
                break
            out.append(l)
        return "\n".join(out)


class TestConteudo(Base):
    def test_secoes_e_cabecalho(self):
        self.historico()
        self.criar("Beber água", dif="easy")
        t = self.texto()
        for sec in ("# Level UP: relatório pro Claude", "## Como ler (pro Claude)", "## Personagem",
                    "## Skills", "## Missões ativas", "## Ritmo", "## Diárias mais puladas",
                    "## XP por semana", "## Chefe e capangas"):
            self.assertIn(sec, t)
        self.assertIn("de 26/10 a 22/11", t)
        self.assertIn("desde 23/11", t)
        self.assertIn("**manter**, **ajustar**, **trocar** e **nova**", t)
        self.assertIn("Histórico: 60 dias de dados (desde 28/09/2026)", t)
        self.assertNotIn("Pouco histórico", t)

    def test_diaria_conta_so_os_dias_dela(self):
        tid = self.criar("Academia", weekdays=SEG_QUA_SEX)
        # na janela: 12 dias de seg/qua/sex. Faz 3 segundas e uma terça (fora do dia)
        self.fazer(tid, JAN + timedelta(days=0, hours=19))
        self.fazer(tid, JAN + timedelta(days=1, hours=7))
        for d in (7, 14):
            self.fazer(tid, JAN + timedelta(days=d, hours=19))
        b = self.bloco(self.texto(), "Academia")
        self.assertIn("Diária (Seg, Qua, Sex)", b)
        self.assertIn("cumprida 3 de 12 dias (25%), mais 1 vez fora do dia", b)
        self.assertIn("dias em que fez: Seg 3 · Ter 1 · Qua 0", b)
        self.assertIn("horário: noite 75%, manhã 25%", b)

    def test_diaria_criada_no_meio_da_janela(self):
        tid = self.criar("Ler", quando=JAN + timedelta(days=21, hours=9))   # segunda 16/11
        self.fazer(tid, JAN + timedelta(days=21, hours=21))
        b = self.bloco(self.texto(), "Ler")
        self.assertIn("cumprida 1 de 7 dias (14%)", b)

    def test_diaria_criada_depois_da_janela(self):
        self.historico()
        self.criar("Nova", quando=HOJE - timedelta(days=1))
        b = self.bloco(self.texto(), "Nova")
        self.assertIn("criada em 25/11/2026 (ontem)", b)
        self.assertIn("nova, ainda sem dia valendo nas 4 semanas (veja a semana atual)", b)
        self.assertIn("semana atual: 0 de 1 dia até ontem", b)
        self.assertIn("hoje: ainda não", b)
        self.assertIn("nunca registrada", b)

    def test_missao_antiga_nao_mostra_ha_quanto_tempo(self):
        self.historico()
        self.criar("Velha")
        self.assertIn("· criada em 28/09/2026\n", self.texto())

    def test_semana_atual_e_ultima_vez(self):
        self.historico()
        tid = self.criar("Água", dif="easy")
        self.fazer(tid, HOJE - timedelta(days=3, hours=5))   # segunda 23/11
        self.fazer(tid, HOJE - timedelta(hours=5))           # hoje
        b = self.bloco(self.texto(), "Água")
        self.assertIn("semana atual: 1 de 3 dias até ontem", b)
        self.assertIn("hoje: feita", b)
        self.assertNotIn("última vez", b)

    def test_hoje_fora_do_dia(self):
        self.historico()
        tid = self.criar("Academia", weekdays=SEG_QUA_SEX)   # hoje é quinta
        b = self.bloco(self.texto(), "Academia")
        self.assertIn("hoje: fora do dia", b)
        self.fazer(tid, HOJE - timedelta(hours=2))
        b = self.bloco(self.texto(), "Academia")
        self.assertIn("hoje: feita fora do dia", b)

    def test_semanal(self):
        tid = self.criar("Filosofia", rec="weekly", skill=self.mente)
        for w in (0, 2, 3):
            self.fazer(tid, JAN + timedelta(weeks=w, days=5, hours=10))
        b = self.bloco(self.texto(), "Filosofia")
        self.assertIn("Semanal · Médio", b)
        self.assertIn("cumprida 3 de 4 semanas", b)
        self.assertIn("semana atual: ainda não", b)

    def test_unica_com_meta_e_extras(self):
        tid = self.criar("Curso de SQL", rec="once", dif="epic", target=10, unit="aulas",
                         extras=[self.mente])
        self.fazer(tid, JAN + timedelta(days=2, hours=20), amount=4)
        b = self.bloco(self.texto(), "Curso de SQL")
        self.assertIn("Única · Épico · meta 10 aulas · extras: Mente", b)
        self.assertIn("pendente, 4/10 aulas", b)
        self.assertIn("1 registro parcial da meta nas 4 semanas", b)

    def test_ritmo_dia_util_e_fim_de_semana(self):
        tid = self.criar("Treino")            # 25 XP
        for w in range(4):
            self.fazer(tid, JAN + timedelta(weeks=w, hours=20))           # segunda à noite
            self.fazer(tid, JAN + timedelta(weeks=w, days=5, hours=10))   # sábado de manhã
        t = self.texto()
        self.assertIn("Dia útil (seg a sex): 5 XP por dia, com XP em 4 de 20 dias", t)
        self.assertIn("Fim de semana: 12 XP por dia, com XP em 4 de 8 dias", t)   # 100 / 8 = 12,5
        self.assertIn("XP por dia da semana: Seg 100 · Ter 0 · Qua 0 · Qui 0 · Sex 0 · Sáb 100 · Dom 0", t)
        self.assertIn("Horário em dia útil: noite 100%", t)
        self.assertIn("Horário no fim de semana: manhã 100%", t)

    def test_mais_puladas_em_ordem(self):
        a = self.criar("A")
        b = self.criar("B")
        for d in range(28):
            self.fazer(a, JAN + timedelta(days=d, hours=9))
            if d % 2 == 0:
                self.fazer(b, JAN + timedelta(days=d, hours=9))
        c = self.criar("C")   # criada antes da janela, nunca feita
        t = self.texto()
        sec = t.split("## Diárias mais puladas")[1].split("##")[0]
        self.assertNotIn("- A:", sec)
        self.assertLess(sec.index("- C: 0 de 28 dias"), sec.index("- B: 14 de 28 dias"))
        del c

    def test_skills_e_alerta(self):
        tid = self.criar("Treino")
        self.fazer(tid, JAN + timedelta(hours=9))
        t = self.texto()
        linha = next(l for l in t.splitlines() if l.startswith("| 💪 Corpo"))
        self.assertIn("| 25 |", linha)
        self.assertIn("Enferrujando", linha)
        linha_m = next(l for l in t.splitlines() if l.startswith("| 📘 Mente"))
        self.assertIn("sem missões ligadas", linha_m)

    def test_xp_por_semana_comeca_no_primeiro_xp(self):
        tid = self.criar("Treino")
        self.fazer(tid, JAN + timedelta(weeks=1, hours=9))
        t = self.texto()
        sec = t.split("## XP por semana")[1].split("##")[0]
        self.assertNotIn("Semana de 26/10", sec)
        self.assertIn("Semana de 02/11: 25 XP", sec)
        self.assertIn("Semana atual (23/11, em andamento): 0 XP", sec)

    def test_escuta_do_bardo(self):
        self.db.add_skill  # noqa
        self.agora = JAN + timedelta(days=3, hours=20)
        self.db.conn.execute(
            "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) VALUES(NULL, ?, 30, ?, ?)",
            (self.mente, "🎧 Um texto", dbmod.fmt(self.agora)))
        self.db.conn.commit()
        self.assertIn("Escuta no Bardo UP", self.texto())

    def test_missao_e_skill_excluidas_nao_aparecem(self):
        tid = self.criar("Velha")
        self.fazer(tid, JAN + timedelta(hours=9))
        self.agora = JAN + timedelta(days=2)
        self.db.archive_task(tid)
        self.assertNotIn("**Velha**", self.texto())

    def test_so_le_o_banco(self):
        tid = self.criar("Treino")
        self.fazer(tid, JAN + timedelta(hours=9))
        antes = self.db.conn.total_changes
        self.texto()
        self.assertEqual(self.db.conn.total_changes, antes)

    def test_banco_vazio_nao_quebra(self):
        db = Database(":memory:", seed=False)
        self.addCleanup(db.conn.close)
        t = report.build_report(db, HOJE)
        self.assertIn("Nenhuma missão ativa", t)
        self.assertIn("Sem batalhas registradas", t)


class TestPoucoHistorico(Base):
    """v1.21.1: menos de 7 dias desde o primeiro XP (opção B)."""

    def test_sem_xp(self):
        self.criar("Beber água", dif="easy", quando=HOJE - timedelta(hours=3))
        t = self.texto()
        self.assertIn("**Ainda sem XP registrado.**", t)
        b = self.bloco(t, "Beber água")
        self.assertNotIn("nova, ainda sem dia inteiro", b)     # primeiro dia: o topo já explica
        self.assertIn("hoje: ainda não", b)
        self.assertIn("Ainda não tem nenhum dia inteiro de dados", t)
        self.assertIn("Ainda sem dia inteiro pra contar", t)

    def test_igual_ao_relatorio_do_miguel(self):
        """Reset hoje, missões criadas hoje, uma feita hoje: o caso de 27/11/2026."""
        manha = HOJE.replace(hour=9)
        a = self.criar("Treinar na academia", quando=manha, weekdays=0b0011111)
        self.criar("Beber 2L de água", dif="easy", quando=manha)
        self.criar("Ver um vídeo em inglês", rec="weekly", quando=manha, skill=self.mente)
        self.fazer(a, HOJE.replace(hour=14))
        t = self.texto()
        self.assertIn("**Pouco histórico: 1 dia de dados** (desde 26/11/2026, hoje incluído)", t)
        self.assertNotIn("ainda não teve", t)
        self.assertNotIn("0 de 1 dias", t)
        self.assertNotIn("4 semanas antes", t)
        self.assertIn("## Missões ativas (desde o primeiro XP)", t)
        b = self.bloco(t, "Treinar na academia")
        self.assertIn("criada em 26/11/2026 (hoje)", b)
        self.assertIn("hoje: feita", b)
        self.assertNotIn("última vez", b)                        # "hoje: feita" já diz
        self.assertIn("dias em que fez: Seg 0 · Ter 0 · Qua 0 · Qui 1", b)
        self.assertIn("horário: tarde 100%", b)
        w = self.bloco(t, "Ver um vídeo em inglês")
        self.assertIn("semana atual: ainda não", w)
        self.assertNotIn("incompleta", w)
        self.assertIn("Desde o primeiro XP: 25 XP, com XP em 1 de 1 dia (hoje incluído)", t)
        self.assertIn("| 💪 Corpo | 1 | 25 |", t)

    def test_cumprida_conta_so_dias_inteiros(self):
        inicio = HOJE.replace(hour=8) - timedelta(days=5)     # sábado 21/11
        tid = self.criar("Água", dif="easy", quando=inicio)
        for d in (0, 2, 4):                                   # sáb, seg, qua
            self.fazer(tid, inicio + timedelta(days=d, hours=12))
        t = self.texto()
        self.assertIn("Pouco histórico: 6 dias de dados", t)
        b = self.bloco(t, "Água")
        self.assertIn("cumprida 3 de 5 dias até ontem (60%)", b)
        self.assertIn("hoje: ainda não", b)
        self.assertNotIn("semana atual: ", b)                  # a janela já é "até agora"
        self.assertIn("- Água: 3 de 5 dias", t)
        self.assertIn("Dia útil (seg a sex): 7 XP por dia, com XP em 2 de 3 dias", t)
        self.assertIn("Fim de semana: 5 XP por dia, com XP em 1 de 2 dias", t)
        self.assertIn("As médias contam só dias inteiros (até ontem)", t)

    def test_missao_nova_depois_do_primeiro_dia(self):
        inicio = HOJE.replace(hour=8) - timedelta(days=3)
        a = self.criar("Velha", quando=inicio)
        self.fazer(a, inicio + timedelta(hours=2))
        self.criar("Nova", quando=HOJE.replace(hour=9))
        b = self.bloco(self.texto(), "Nova")
        self.assertIn("nova, ainda sem dia inteiro valendo (só conta hoje)", b)

    def test_semanal_que_comecou_no_meio_da_semana(self):
        inicio = HOJE.replace(hour=8) - timedelta(days=5)     # sábado 21/11 (semana de 16/11)
        tid = self.criar("Filosofia", rec="weekly", quando=inicio, skill=self.mente)
        self.fazer(tid, inicio + timedelta(hours=3))
        b = self.bloco(self.texto(), "Filosofia")
        self.assertIn("semana de 16/11 (incompleta, começou no meio): feita", b)
        self.assertIn("semana atual: ainda não", b)

    def test_limite_de_7_dias(self):
        tid = self.criar("Água", dif="easy")
        self.fazer(tid, HOJE - timedelta(days=5))             # 6 dias de histórico
        self.assertIn("Pouco histórico: 6 dias", self.texto())
        db2 = Database(":memory:", seed=False)
        self.addCleanup(db2.conn.close)
        self.db, velho = db2, self.db
        self.db.ensure_boss(INICIO, random.Random(5))
        self.corpo = self.db.add_skill("Corpo", "💪", "#d06a55")
        tid = self.criar("Água", dif="easy")
        self.fazer(tid, HOJE - timedelta(days=6))             # 7 dias: janela normal
        t = self.texto()
        self.assertIn("Histórico: 7 dias de dados", t)
        self.assertIn("Janela principal: as últimas 4 semanas inteiras", t)
        del velho

    def test_capanga_de_hoje(self):
        self.agora = HOJE
        self.db._ensure_minions(HOJE)
        self.assertIn("- Capanga de hoje: ", self.texto())


class TestPlural(Base):
    ERRADO = __import__("re").compile(r"\b1 (dias|vezes|registros|semanas|textos|derrotados)\b")

    def test_nenhum_plural_com_1(self):
        self.historico()
        a = self.criar("Academia", weekdays=SEG_QUA_SEX)
        self.fazer(a, JAN + timedelta(days=1, hours=7))       # terça: 1 vez fora do dia
        self.fazer(a, JAN + timedelta(days=2, hours=7))       # quarta
        u = self.criar("Curso", rec="once", target=10, unit="aulas")
        self.fazer(u, JAN + timedelta(days=3, hours=20), amount=2)
        self.agora = JAN + timedelta(days=3, hours=21)
        self.db.conn.execute(
            "INSERT INTO xp_events(task_id, skill_id, xp, title, created_at) VALUES(NULL, ?, 30, '🎧 Texto', ?)",
            (self.mente, dbmod.fmt(self.agora)))
        self.db.conn.commit()
        self.criar("Nova semanal", rec="weekly", quando=HOJE - timedelta(days=10))
        t = self.texto()
        self.assertIn("mais 1 vez fora do dia", t)
        self.assertIn("1 registro parcial da meta", t)
        self.assertIn("1 texto,", t)
        self.assertIn("cumprida 0 de 1 semana", t)
        self.assertIsNone(self.ERRADO.search(t), self.ERRADO.search(t) and self.ERRADO.search(t).group(0))

    def test_plural_em_pouco_historico(self):
        tid = self.criar("Água", dif="easy", quando=HOJE - timedelta(days=1, hours=5))
        self.fazer(tid, HOJE - timedelta(days=1, hours=2))
        t = self.texto()
        self.assertIn("Pouco histórico: 2 dias de dados", t)
        self.assertIn("cumprida 1 de 1 dia até ontem (100%)", t)
        self.assertIsNone(TestPlural.ERRADO.search(t))


class TestOndeGrava(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self._env = {k: os.environ.get(k) for k in ("LEVELUP_REPORT_DIR", "XDG_CONFIG_HOME", "HOME", "XDG_DATA_HOME")}

        def volta():
            for k, v in self._env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(volta)
        os.environ.pop("LEVELUP_REPORT_DIR", None)

    def test_ao_lado_do_banco(self):
        db = Database(self.dir / "teste.db")
        self.addCleanup(db.conn.close)
        path = report.write_report(db)
        self.assertEqual(path, self.dir / "relatorio-claude.md")
        self.assertTrue(path.read_text(encoding="utf-8").startswith("# Level UP"))
        self.assertFalse((self.dir / "relatorio-claude.md.tmp").exists())

    def test_memoria_nao_grava(self):
        db = Database(":memory:")
        self.addCleanup(db.conn.close)
        self.assertIsNone(report.write_report(db))

    def test_variavel_troca_a_pasta(self):
        os.environ["LEVELUP_REPORT_DIR"] = str(self.dir / "outra")
        db = Database(self.dir / "teste.db")
        self.addCleanup(db.conn.close)
        self.assertEqual(report.write_report(db), self.dir / "outra" / "relatorio-claude.md")

    @unittest.skipIf(sys.platform == "win32", "caminho do Linux (o do Windows está no test_windows.py)")
    def test_banco_padrao_vai_pra_documentos(self):
        home = self.dir / "casa"
        (home / ".config").mkdir(parents=True)
        (home / ".config" / "user-dirs.dirs").write_text(
            '# gerado pelo xdg-user-dirs\nXDG_DESKTOP_DIR="$HOME/Área de trabalho"\n'
            'XDG_DOCUMENTS_DIR="$HOME/Documentos"\n', encoding="utf-8")
        os.environ["HOME"] = str(home)
        os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
        os.environ["XDG_DATA_HOME"] = str(home / ".local" / "share")
        db = Database(dbmod.default_db_path())
        self.addCleanup(db.conn.close)
        self.assertEqual(report.report_path(db.path), home / "Documentos" / "Level UP" / "relatorio-claude.md")
        self.assertTrue(report.write_report(db).exists())

    @unittest.skipIf(sys.platform == "win32", "caminho do Linux (o do Windows está no test_windows.py)")
    def test_sem_user_dirs_usa_documentos(self):
        home = self.dir / "casa2"
        (home / "Documents").mkdir(parents=True)
        os.environ["HOME"] = str(home)
        os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
        self.assertEqual(report.documents_dir(), home / "Documents")

    def test_regrava_por_cima(self):
        db = Database(self.dir / "teste.db")
        self.addCleanup(db.conn.close)
        p = report.write_report(db)
        p.write_text("velho", encoding="utf-8")
        report.write_report(db)
        self.assertNotEqual(p.read_text(encoding="utf-8"), "velho")


try:
    import PySide6  # noqa: F401
    TEM_QT = True
except ImportError:
    TEM_QT = False


@unittest.skipUnless(TEM_QT, "PySide6 não instalado")
class TestBackend(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QCoreApplication
        self.app = QCoreApplication.instance() or QCoreApplication([])
        from levelup.backend import Backend
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._env = os.environ.get("LEVELUP_REPORT_DIR")
        os.environ.pop("LEVELUP_REPORT_DIR", None)
        self.addCleanup(self._volta)
        self.db = Database(Path(self.tmp.name) / "levelup.db")
        self.addCleanup(self.db.conn.close)
        self.be = Backend(self.db)

    def _volta(self):
        if self._env is None:
            os.environ.pop("LEVELUP_REPORT_DIR", None)
        else:
            os.environ["LEVELUP_REPORT_DIR"] = self._env

    def test_atualizar_agora(self):
        self.assertEqual(self.be.reportUpdated, "")
        self.assertTrue(self.be.reportPath.endswith("relatorio-claude.md"))
        self.assertTrue(self.be.updateReport())
        self.assertTrue(self.be.reportUpdated.startswith("hoje às "))
        self.assertTrue((Path(self.tmp.name) / "relatorio-claude.md").exists())

    def test_abrir_o_app_gera(self):
        self.be.flushNotices()
        self.assertTrue((Path(self.tmp.name) / "relatorio-claude.md").exists())
        self.be._tg.stop() if hasattr(self.be._tg, "stop") else None

    def test_erro_nao_derruba(self):
        bloqueio = Path(self.tmp.name) / "arquivo"
        bloqueio.write_text("x")
        os.environ["LEVELUP_REPORT_DIR"] = str(bloqueio / "dentro")   # pasta dentro de um arquivo
        self.assertFalse(self.be.updateReport())
        self.assertTrue(self.be.reportError.startswith("Não deu pra salvar o relatório"))
        self.assertEqual(self.be.reportUpdated, "")
        os.environ.pop("LEVELUP_REPORT_DIR")
        self.assertTrue(self.be.updateReport())
        self.assertEqual(self.be.reportError, "")


if __name__ == "__main__":
    unittest.main()
