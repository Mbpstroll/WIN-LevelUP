"""Bot do Telegram (v1.18.0): o controle remoto do Level UP pelo celular, sem internet nos testes."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QCoreApplication

from levelup import db as dbmod
from levelup import telegram_bot as tg
from levelup.backend import Backend
from levelup.db import Database

SEG = datetime(2026, 11, 16, 9, 0)      # segunda-feira
MEU = 111
OUTRO = 222

app = QCoreApplication.instance() or QCoreApplication([])


class FakeLink:
    """No lugar da rede: guarda o que o bot mandaria."""

    def __init__(self):
        self.sent = []
        self.on = False

    def send(self, chat_id, text, keyboard=None):
        self.sent.append((chat_id, text, keyboard))

    def running(self):
        return self.on

    def start(self, token, offset=0):
        self.on = True

    def stop(self):
        self.on = False


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dbmod.now
        self.agora = SEG
        dbmod.now = lambda: self.agora
        self.addCleanup(setattr, dbmod, "now", self._orig)
        self.db = Database(":memory:", seed=False)
        self.addCleanup(self.db.conn.close)
        self.corpo = self.db.add_skill("Corpo", "💪", "#d06a55")
        self.mente = self.db.add_skill("Mente", "📘", "#5f9fd1")
        self.agua = self.db.add_task("Beber 2L de água", self.corpo, "easy", "daily")
        self.ler = self.db.add_task("Ler 20 páginas", self.mente, "medium", "daily", 20, "páginas")
        self.filo = self.db.add_task("Estudar filosofia", self.mente, "medium", "weekly")
        self.db.set_setting("telegram_token", "123456:" + "A" * 35)
        self.backend = Backend(self.db)
        self.link = FakeLink()
        self.backend._tg = self.link
        self.uid = 0

    def manda(self, text, chat=MEU, quando=None):
        self.uid += 1
        quando = quando or self.agora
        update = {"update_id": 1000 + self.uid,
                  "message": {"message_id": self.uid, "date": int(quando.timestamp()),
                              "chat": {"id": chat, "type": "private"}, "text": text}}
        antes = len(self.link.sent)
        self.backend._on_telegram_updates([update])
        return self.link.sent[antes:]

    def textos(self, enviados):
        return "\n---\n".join(t for _c, t, _k in enviados)

    def botoes(self, enviados):
        kb = [k for _c, _t, k in enviados if k][-1]
        return [b["text"] for row in kb["keyboard"] for b in row]

    def xp(self):
        return self.db.total_xp()


class TestLigar(Base):
    def test_start_prende_o_bot_no_primeiro_chat(self):
        resp = self.manda("/start")
        self.assertEqual(self.db.get_setting("telegram_chat_id"), str(MEU))
        self.assertIn("só seu", self.textos(resp))
        self.assertEqual(self.botoes(resp), ["💪 Corpo", "📘 Mente", tg.TODAY, tg.BOSS, tg.UNDO])
        self.assertEqual(self.backend.telegramState, "on")

    def test_outra_pessoa_e_ignorada(self):
        self.manda("/start")
        self.assertEqual(self.manda("/start", chat=OUTRO), [])
        self.assertEqual(self.manda("✅ Beber 2L de água", chat=OUTRO), [])
        self.assertEqual(self.xp(), 0)

    def test_antes_do_start_nada_acontece(self):
        self.assertEqual(self.manda("💪 Corpo"), [])
        self.assertEqual(self.db.get_setting("telegram_chat_id"), "")
        self.assertEqual(self.backend.telegramState, "waiting")

    def test_mensagem_repetida_nao_conta_duas_vezes(self):
        self.manda("/start")
        update = {"update_id": 5000, "message": {"message_id": 9, "date": int(SEG.timestamp()),
                                                 "chat": {"id": MEU, "type": "private"},
                                                 "text": "✅ Beber 2L de água"}}
        self.backend._on_telegram_updates([update])
        n = len(self.link.sent)
        self.backend._on_telegram_updates([update])
        self.assertEqual(len(self.link.sent), n)

    def test_token_invalido_nem_tenta(self):
        self.backend.connectTelegram("isso não é token")
        self.assertEqual(self.backend.telegramState, "error")
        self.assertIn("código do bot", self.backend.telegramDetail)

    def test_desconectar_limpa_tudo(self):
        self.manda("/start")
        self.backend.disconnectTelegram()
        self.assertEqual(self.backend.telegramState, "off")
        for k in ("telegram_token", "telegram_chat_id", "telegram_offset"):
            self.assertEqual(self.db.get_setting(k), "")


class TestMissoes(Base):
    def setUp(self):
        super().setUp()
        self.manda("/start")

    def test_skill_mostra_o_que_falta(self):
        resp = self.manda("📘 Mente")
        texto = self.textos(resp)
        self.assertIn("Ler 20 páginas", texto)
        self.assertIn("Estudar filosofia", texto)
        self.assertNotIn("Beber", texto)
        self.assertEqual(self.botoes(resp), ["📈 Ler 20 páginas (0/20)", "✅ Estudar filosofia", tg.BACK])

    def test_tocar_conclui_e_o_morador_responde(self):
        self.manda("💪 Corpo")
        resp = self.manda("✅ Beber 2L de água")
        texto = self.textos(resp)
        self.assertIn("Tormo, o ferreiro", texto)
        self.assertIn("+10 XP", texto)
        self.assertIn("+5 🪙", texto)
        self.assertIn("Nada faltando em Corpo", texto)
        self.assertEqual(self.xp(), 10)
        ev = self.db.conn.execute("SELECT created_at FROM xp_events").fetchone()
        self.assertEqual(ev["created_at"], "2026-11-16 09:00:00")

    def test_ja_feita_nao_da_xp_de_novo(self):
        self.manda("✅ Beber 2L de água")
        resp = self.manda("✅ Beber 2L de água")
        self.assertIn("já estava feita hoje", self.textos(resp))
        self.assertEqual(self.xp(), 10)

    def test_progresso_pergunta_quanto(self):
        self.manda("📘 Mente")
        resp = self.manda("📈 Ler 20 páginas (0/20)")
        self.assertIn("Quanto você fez", self.textos(resp))
        self.assertEqual(self.botoes(resp), ["5", "10", tg.COMPLETE, tg.BACK])
        resp = self.manda("10")
        self.assertIn("(10/20 páginas)", self.textos(resp))
        self.assertIn("Elisa", self.textos(resp))
        self.assertEqual(self.xp(), 12)          # metade de 25, arredondado
        # o botão novo mostra o progresso e digitar um número livre também vale
        self.assertIn("📈 Ler 20 páginas (10/20)", self.botoes(resp))
        self.manda("📈 Ler 20 páginas (10/20)")
        resp = self.manda("7 páginas")
        self.assertIn("(17/20 páginas)", self.textos(resp))
        self.manda("📈 Ler 20 páginas (17/20)")
        resp = self.manda(tg.COMPLETE)
        self.assertIn("(20/20 páginas)", self.textos(resp))
        self.assertEqual(self.xp(), 25)

    def test_numero_sem_missao_escolhida_nao_faz_nada(self):
        resp = self.manda("10")
        self.assertIn("Não entendi", self.textos(resp))
        self.assertEqual(self.xp(), 0)

    def test_hoje_lista_todas_as_skills(self):
        resp = self.manda(tg.TODAY)
        texto = self.textos(resp)
        self.assertIn("faltam 3", texto)
        self.assertIn("💪 Corpo", texto)
        self.assertIn("📘 Mente", texto)

    def test_hoje_vazio_e_dever_cumprido(self):
        for t in (self.agua, self.ler, self.filo):
            self.db.complete_task(t)
        self.assertIn("Dever cumprido", self.textos(self.manda("/hoje")))

    def test_fora_do_dia_aparece_separado(self):
        self.db.update_task(self.agua, "Beber 2L de água", self.corpo, "easy", "daily", weekdays=0b0000010)
        resp = self.manda("💪 Corpo")
        self.assertIn("💤 Fora do dia", self.textos(resp))
        self.assertNotIn("Beber", self.textos(self.manda(tg.TODAY)))

    def test_tocado_ontem_com_o_pc_desligado_conta_ontem(self):
        ontem = SEG - timedelta(hours=10)      # domingo, 23h
        resp = self.manda("✅ Beber 2L de água", quando=ontem)
        self.assertIn("contou pra domingo, 15/11", self.textos(resp))
        ev = self.db.conn.execute("SELECT created_at FROM xp_events").fetchone()
        self.assertEqual(ev["created_at"], "2026-11-15 23:00:00")
        # hoje ela está aberta de novo
        self.assertFalse(next(t for t in self.db.tasks() if t["id"] == self.agua)["done"])

    def test_mensagem_de_ontem_chega_depois_do_pc_de_hoje(self):
        """v1.21.1: o PC marcou a missão hoje antes de o bot processar a mensagem de ontem.
        Antes, o bot respondia "já estava feita" e o dia de ontem ficava como pulado."""
        self.backend._register(self.agua)                     # hoje, 9h, no PC
        ontem = SEG - timedelta(hours=10)                      # domingo, 23h, no celular
        resp = self.manda("✅ Beber 2L de água", quando=ontem)
        self.assertIn("contou pra domingo, 15/11", self.textos(resp))
        self.assertNotIn("já estava feita", self.textos(resp))
        dias = [r["created_at"][:10] for r in self.db.conn.execute(
            "SELECT created_at FROM xp_events ORDER BY created_at")]
        self.assertEqual(dias, ["2026-11-15", "2026-11-16"])
        self.assertEqual(self.xp(), 20)

    def test_semanal_de_domingo_chega_depois_da_segunda(self):
        self.backend._register(self.filo)                     # segunda, no PC
        resp = self.manda("✅ Estudar filosofia", quando=SEG - timedelta(hours=10))
        self.assertNotIn("já estava feita", self.textos(resp))
        self.assertEqual(self.xp(), 50)

    def test_desfazer_mensagem_de_ontem_com_a_de_hoje_feita_no_pc(self):
        ontem = SEG - timedelta(hours=10)
        self.manda("✅ Beber 2L de água", quando=ontem)
        self.backend._register(self.agua)                     # hoje, no PC
        resp = self.manda(tg.UNDO)
        self.assertIn("Desfeito", self.textos(resp))
        dias = [r["created_at"][:10] for r in self.db.conn.execute("SELECT created_at FROM xp_events")]
        self.assertEqual(dias, ["2026-11-16"])                 # só o de ontem saiu

    def test_chefe(self):
        self.backend._register(self.agua)
        texto = self.textos(self.manda(tg.BOSS))
        b = self.db.boss()
        self.assertIn(f"Vida: {b['hp']} de {b['maxHp']}", texto)
        self.assertIn("Dano causado: 10", texto)
        self.assertIn("Capanga de hoje", texto)

    def test_desfazer(self):
        self.manda("✅ Beber 2L de água")
        resp = self.manda(tg.UNDO)
        self.assertIn("Desfeito", self.textos(resp))
        self.assertEqual(self.xp(), 0)
        self.assertIn("Não tem nada", self.textos(self.manda("/desfazer")))

    def test_desfazer_respeita_o_ouro_entregue(self):
        self.manda("✅ Beber 2L de água")
        self.db.conn.execute("INSERT INTO gold_deliveries(request_id, amount, created_at) "
                             "VALUES(1, ?, '2026-11-16 09:30:00')", (self.db.gold_balance(),))
        self.db.conn.commit()
        resp = self.manda(tg.UNDO)
        self.assertIn("já foi entregue na vila", self.textos(resp))
        self.assertEqual(self.xp(), 10)

    def test_desfazer_nao_mexe_no_que_foi_refeito_no_pc(self):
        self.manda("📈 Ler 20 páginas (0/20)")
        self.manda("5")
        self.backend._register(self.ler, 5)       # mais 5 pelo PC
        resp = self.manda(tg.UNDO)
        self.assertIn("Desfaça por lá", self.textos(resp))

    def test_level_up_e_conquista_aparecem_na_resposta(self):
        epica = self.db.add_task("Maratona", self.corpo, "epic", "once")
        dura = self.db.add_task("Treino pesado", self.corpo, "hard", "once")
        self.backend._register(dura)
        resp = self.manda("✅ Maratona")
        texto = self.textos(resp)
        self.assertIn("Borin, o guardião", texto)
        self.assertIn("subiu pro nível 2", texto)
        self.assertEqual(epica, self.db.conn.execute(
            "SELECT task_id FROM xp_events ORDER BY id DESC").fetchone()[0])


class TestMoradores(unittest.TestCase):
    def test_cada_skill_tem_seu_morador(self):
        got = {n: tg.persona_for(n)["name"] for n in
               ("Corpo", "Mente", "Alma", "Criativo", "Programação", "Físico", "Inglês", "Coquetelaria")}
        self.assertEqual(got["Corpo"], "Tormo, o ferreiro")
        self.assertEqual(got["Físico"], "Tormo, o ferreiro")
        self.assertEqual(got["Inglês"], "Elisa, a bibliotecária")
        self.assertEqual(got["Programação"], "Mestra Engrenagem")
        self.assertEqual(got["Coquetelaria"], "Borin, o guardião")

    def test_token(self):
        self.assertTrue(tg.valid_token("123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"))
        self.assertFalse(tg.valid_token("123:abc"))
        self.assertFalse(tg.valid_token(""))


if __name__ == "__main__":
    unittest.main()
