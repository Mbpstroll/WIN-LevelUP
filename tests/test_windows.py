"""Partes específicas da versão Windows.

Rodam em qualquer sistema: o registro do Windows e o winsound são trocados por
versões falsas. No Windows de verdade (GitHub Actions), a classe TestRegistroReal
também grava e apaga uma entrada de teste no registro.
"""

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("LEVELUP_SEED", "legacy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from levelup import db as dbmod, inbox_reader, report, system  # noqa: E402


class FakeWinreg:
    """Registro falso: só o pedaço que o system.py usa."""
    HKEY_CURRENT_USER = "HKCU"
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    class _Key:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def OpenKey(self, root, path):
        return self._Key(path)

    def CreateKeyEx(self, root, path, reserved, access):
        return self._Key(path)

    def QueryValueEx(self, key, name):
        if (key.path, name) not in self.values:
            raise FileNotFoundError(name)
        return self.values[(key.path, name)], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[(key.path, name)] = value

    def DeleteValue(self, key, name):
        if (key.path, name) not in self.values:
            raise FileNotFoundError(name)
        del self.values[(key.path, name)]


class TestAbrirAoLigar(unittest.TestCase):
    def setUp(self):
        self.reg = FakeWinreg()
        patches = [mock.patch.object(system, "IS_WINDOWS", True),
                   mock.patch.object(system, "_winreg", self.reg)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_liga_e_desliga(self):
        self.assertFalse(system.autostart_enabled())
        self.assertTrue(system.set_autostart(True))
        valor = self.reg.values[(system.RUN_KEY, "LevelUP")]
        self.assertEqual(valor, system.launch_command())
        self.assertFalse(system.set_autostart(False))
        self.assertEqual(self.reg.values, {})

    def test_desligar_sem_estar_ligado_nao_quebra(self):
        self.assertFalse(system.set_autostart(False))

    def test_comando_pelo_codigo_usa_pythonw(self):
        with tempfile.TemporaryDirectory() as tmp:
            python = Path(tmp) / "python.exe"
            pythonw = Path(tmp) / "pythonw.exe"
            python.write_text("")
            pythonw.write_text("")
            with mock.patch.object(system, "FROZEN", False), \
                    mock.patch.object(sys, "executable", str(python)):
                cmd = system.launch_command()
        self.assertTrue(cmd.startswith(f'"{pythonw}"'), cmd)
        self.assertIn("main.py", cmd)

    def test_comando_empacotado_e_o_exe(self):
        with mock.patch.object(system, "FROZEN", True), \
                mock.patch.object(sys, "executable", r"C:\Programas\LevelUP\LevelUP.exe"):
            self.assertEqual(system.launch_command(), r'"C:\Programas\LevelUP\LevelUP.exe"')


class TestSom(unittest.TestCase):
    def test_toca_pelo_winsound_sem_travar(self):
        chamadas = []
        fake = types.SimpleNamespace(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4,
                                     PlaySound=lambda path, flags: chamadas.append((path, flags)))
        with mock.patch.object(system, "IS_WINDOWS", True), \
                mock.patch.dict(sys.modules, {"winsound": fake}):
            system.play("complete")
        self.assertEqual(len(chamadas), 1)
        path, flags = chamadas[0]
        self.assertTrue(path.endswith("complete.wav"))
        self.assertTrue(flags & 2, "o som precisa ser assíncrono pra não travar a tela")

    def test_som_que_falha_nao_derruba(self):
        def explode(*_):
            raise RuntimeError("sem placa de som")
        fake = types.SimpleNamespace(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4, PlaySound=explode)
        with mock.patch.object(system, "IS_WINDOWS", True), \
                mock.patch.dict(sys.modules, {"winsound": fake}):
            system.play("complete")   # não pode levantar erro

    def test_sons_existem(self):
        for nome in ("achievement", "coin", "complete", "levelup", "progress"):
            self.assertTrue((system.SOUNDS / f"{nome}.wav").exists(), nome)


class TestPastas(unittest.TestCase):
    def test_save_no_appdata(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.dict(os.environ, {"APPDATA": r"C:\Users\Joao\AppData\Roaming"}):
            caminho = dbmod.default_db_path()
        self.assertEqual(caminho.name, "levelup.db")
        self.assertEqual(caminho.parent.name, "LevelUP")
        self.assertIn("Roaming", str(caminho))

    def test_documentos_pergunta_pro_sistema(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(report, "_windows_documents", return_value=Path("D:/OneDrive/Documentos")):
            self.assertEqual(report.documents_dir(), Path("D:/OneDrive/Documentos"))

    def test_documentos_sem_resposta_do_sistema(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(report, "_windows_documents", return_value=None):
            self.assertEqual(report.documents_dir(), Path.home() / "Documents")

    def test_relatorio_do_save_padrao_vai_pros_documentos(self):
        with tempfile.TemporaryDirectory() as tmp:
            appdata, docs = Path(tmp) / "Roaming", Path(tmp) / "OneDrive" / "Documentos"
            docs.mkdir(parents=True)
            with mock.patch.object(sys, "platform", "win32"), \
                    mock.patch.dict(os.environ, {"APPDATA": str(appdata)}), \
                    mock.patch.object(report, "_windows_documents", return_value=docs):
                os.environ.pop("LEVELUP_REPORT_DIR", None)
                db = dbmod.Database(dbmod.default_db_path())
                try:
                    self.assertEqual(db.path, appdata / "LevelUP" / "levelup.db")
                    caminho = report.write_report(db)
                finally:
                    db.conn.close()
            self.assertEqual(caminho, docs / "Level UP" / "relatorio-claude.md")
            self.assertTrue(caminho.exists())

    def test_caminho_na_tela_e_inteiro_no_windows(self):
        from levelup.backend import Backend
        caminho = str(Path.home() / "AppData" / "Roaming" / "LevelUP" / "x.db")
        with mock.patch.object(sys, "platform", "win32"):
            self.assertEqual(Backend._short_home(caminho), caminho)

    def test_bardo_up_desligado(self):
        antes = os.environ.pop("LEVELUP_INBOX", None)
        try:
            self.assertIsNone(inbox_reader.inbox_dir())
        finally:
            if antes is not None:
                os.environ["LEVELUP_INBOX"] = antes

    def test_arquivos_do_app_existem(self):
        raiz = system.ROOT
        for rel in ("qml/Main.qml", "assets/levelup.png", "assets/levelup.ico",
                    "assets/village/village_day.png", "assets/textures/parchment.png"):
            self.assertTrue((raiz / rel).exists(), rel)


@unittest.skipUnless(sys.platform == "win32", "só no Windows de verdade")
class TestRegistroReal(unittest.TestCase):
    """No Windows do GitHub Actions: grava e apaga uma entrada de teste no registro."""

    def setUp(self):
        p = mock.patch.object(system, "RUN_NAME", "LevelUP-teste-automatico")
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(system.set_autostart, False)

    def test_registro_de_verdade(self):
        self.assertTrue(system.set_autostart(True))
        self.assertTrue(system.autostart_enabled())
        self.assertFalse(system.set_autostart(False))

    def test_documentos_de_verdade(self):
        pasta = report.documents_dir()
        self.assertTrue(pasta.is_dir(), pasta)

    def test_save_de_verdade_fica_no_appdata(self):
        self.assertTrue(str(dbmod.default_db_path()).startswith(os.environ["APPDATA"]))


if __name__ == "__main__":
    unittest.main()
