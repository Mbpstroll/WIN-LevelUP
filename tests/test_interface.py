"""Abre cada página do app sem janela e confere que o QML carrega sem erro nem aviso."""

import os as _os
_os.environ.setdefault("LEVELUP_SEED", "legacy")   # testes usam o banco inicial antigo (Físico, Inglês, Guitarra)

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGINAS = {0: "Missões", 1: "Vila", 2: "Skills", 3: "Evolução", 4: "Conquistas"}

try:
    import PySide6  # noqa: F401
    TEM_QT = True
except ImportError:
    TEM_QT = False


@unittest.skipUnless(TEM_QT, "PySide6 não instalado")
class TestInterface(unittest.TestCase):
    def test_todas_as_paginas_abrem_sem_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pagina, nome in PAGINAS.items():
                with self.subTest(pagina=nome):
                    shot = Path(tmp) / f"pagina{pagina}.png"
                    env = dict(os.environ,
                               QT_QPA_PLATFORM="offscreen",
                               LEVELUP_DB=str(Path(tmp) / "teste.db"),
                               LEVELUP_SHOT=str(shot),
                               LEVELUP_PAGE=str(pagina),
                               LEVELUP_SHOT_DELAY="800")
                    r = subprocess.run([sys.executable, str(ROOT / "main.py")], env=env,
                                       capture_output=True, text=True, timeout=60)
                    saida = (r.stdout + r.stderr).strip()
                    self.assertEqual(r.returncode, 0, saida)
                    self.assertTrue(shot.exists(), "a tela não foi capturada")
                    avisos = [l for l in saida.splitlines()
                              if ".qml" in l or "Error" in l or "Warning" in l]
                    self.assertEqual(avisos, [], "\n".join(avisos))

    def test_roteiro_clicando_como_gente(self):
        """Formulários, atalhos, raio-x e janela pequena (900x520), com cliques e digitação de verdade."""
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "roteiro_interface.py")], env=env,
                           capture_output=True, text=True, timeout=240)
        saida = (r.stdout + r.stderr).strip()
        self.assertIn("ROTEIRO OK", r.stdout, saida)
        self.assertEqual(r.returncode, 0, saida)


if __name__ == "__main__":
    unittest.main()
