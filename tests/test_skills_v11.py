"""v1.17.0: as 5 skills (Corpo, Mente, Alma, Criativo, Programação), sem perder XP."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from levelup.db import Database


def nomes(db):
    return {s["name"]: s for s in db.skills()}


class TestMigracaoSkills(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "levelup.db"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def banco_v10(self, extra=None):
        """Um banco como o da v1.16.0: Físico, Inglês, Guitarra (do seed) e Filosofia."""
        db = Database(self.path)
        db.add_skill("Filosofia", "🦉", "#9a86c9")
        for t in db.tasks():
            db.complete_task(t["id"])
        if extra:
            extra(db)
        antes = {s["name"]: s["totalXp"] for s in db.skills()}
        total = db.total_xp()
        db.conn.execute("PRAGMA user_version = 10")
        db.conn.commit()
        db.conn.close()
        return antes, total

    def test_renomeia_e_preserva_xp(self):
        antes, total = self.banco_v10()
        db = Database(self.path)
        depois = nomes(db)
        self.assertEqual(set(depois), {"Corpo", "Mente", "Alma", "Criativo", "Programação"})
        self.assertEqual(depois["Corpo"]["totalXp"], antes["Físico"])
        self.assertEqual(depois["Mente"]["totalXp"], antes["Inglês"])
        self.assertEqual(depois["Criativo"]["totalXp"], antes["Guitarra"])
        self.assertEqual(depois["Alma"]["totalXp"], 0)
        self.assertEqual(depois["Programação"]["totalXp"], 0)
        self.assertEqual(db.total_xp(), total)
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], 11)

    def test_missoes_continuam_e_vao_junto(self):
        self.banco_v10()
        db = Database(self.path)
        t = next(t for t in db.tasks() if t["title"] == "Tocar e cantar uma música em inglês")
        self.assertEqual(t["skillName"], "Criativo")
        self.assertEqual([e["name"] for e in t["extraSkills"]], ["Mente"])
        self.assertTrue(t["done"])   # concluída hoje continua concluída

    def test_backup_antes_de_migrar(self):
        self.banco_v10()
        Database(self.path).conn.close()
        backup = self.tmp / "levelup.backup-v10.db"
        self.assertTrue(backup.exists())
        nomes_backup = {r[0] for r in sqlite3.connect(backup).execute("SELECT name FROM skills")}
        self.assertIn("Inglês", nomes_backup)

    def test_soma_quando_a_skill_nova_ja_existe(self):
        def criar_mente(db):
            mente = db.add_skill("Mente", "🧠", "#9a86c9")
            tid = db.add_task("Ler um livro", mente, "medium", "daily", 0, "", [])
            db.complete_task(tid)
        antes, total = self.banco_v10(criar_mente)
        db = Database(self.path)
        depois = nomes(db)
        self.assertEqual(depois["Mente"]["totalXp"], antes["Inglês"] + antes["Mente"])
        self.assertNotIn("Inglês", depois)
        self.assertEqual(db.total_xp(), total)
        mente = depois["Mente"]["id"]
        titulos = {t["title"] for t in db.tasks() if t["skillId"] == mente}
        self.assertIn("Ler um livro", titulos)
        self.assertIn("Ler em inglês", titulos)

    def test_evento_com_as_duas_skills_soma_sem_duplicar(self):
        def mente_extra(db):
            mente = db.add_skill("Mente", "🧠", "#9a86c9")
            ing = next(s["id"] for s in db.skills() if s["name"] == "Inglês")
            tid = db.add_task("Resenha em inglês", ing, "hard", "once", 0, "", [mente])
            db.complete_task(tid)
        antes, _ = self.banco_v10(mente_extra)
        db = Database(self.path)
        t = next(t for t in db.tasks() if t["title"] == "Resenha em inglês")
        self.assertEqual(t["skillName"], "Mente")
        self.assertEqual(t["extraSkills"], [])
        self.assertEqual(nomes(db)["Mente"]["totalXp"], antes["Inglês"] + antes["Mente"])

    def test_banco_novo_nao_muda(self):
        db = Database(":memory:")      # nos testes: banco inicial antigo
        self.assertEqual([s["name"] for s in db.skills()], ["Físico", "Inglês", "Guitarra"])


    def test_bardo_up_vai_pra_mente(self):
        self.banco_v10()
        db = Database(self.path)
        self.assertEqual(db.english_skill_id(), nomes(db)["Mente"]["id"])

    def test_skill_desconhecida_fica_como_esta(self):
        self.banco_v10(lambda db: db.add_skill("Coquetelaria", "🍸", "#c27aa6"))
        db = Database(self.path)
        self.assertIn("Coquetelaria", nomes(db))


class TestBancoNovo(unittest.TestCase):
    """Banco novo já nasce com as 5 skills e as missões genéricas da versão Windows."""

    def setUp(self):
        antes = _os.environ.pop("LEVELUP_SEED", None)
        self.addCleanup(lambda: _os.environ.__setitem__("LEVELUP_SEED", antes) if antes else None)
        self.db = Database(":memory:")

    def test_cinco_skills(self):
        self.assertEqual([s["name"] for s in self.db.skills()],
                         ["Corpo", "Mente", "Alma", "Criativo", "Programação"])

    def test_missoes_genericas(self):
        # versão Windows: 12 missões genéricas, pelo menos 2 por skill
        tasks = self.db.tasks()
        self.assertEqual(len(tasks), 12)
        for s in self.db.skills():
            self.assertGreaterEqual(len([t for t in tasks if t["skillId"] == s["id"]]), 2, s["name"])
        ler = next(t for t in tasks if t["title"] == "Ler 10 páginas")
        self.assertEqual((ler["target"], ler["unit"], ler["recurrence"]), (10, "páginas", "daily"))
        self.assertEqual(sum(1 for t in tasks if t["recurrence"] == "daily"), 7)
        self.assertEqual([t["title"] for t in tasks if t["recurrence"] == "once"],
                         ["Ajustar as missões pra sua rotina"])
        # nenhuma missão pessoal da versão do Mint sobrou
        for pessoal in ("SQL", "JavaScript", "guitarra", "drink", "jogo", "filosofia", "HQ"):
            self.assertFalse(any(pessoal in t["title"] for t in tasks), pessoal)

    def test_nome_padrao_generico(self):
        self.assertEqual(self.db.get_setting("player_name"), "Aventureiro")

    def test_bardo_up_e_bot_acham_a_mente(self):
        from levelup import telegram_bot as tg
        self.assertEqual(self.db.english_skill_id(),
                         next(s["id"] for s in self.db.skills() if s["name"] == "Mente"))
        self.assertEqual(tg.persona_for("Alma")["name"], "Irmão Aldo")

    def test_migracao_nao_mexe(self):
        self.assertEqual(self.db.conn.execute("PRAGMA user_version").fetchone()[0], 11)


if __name__ == "__main__":
    unittest.main()
