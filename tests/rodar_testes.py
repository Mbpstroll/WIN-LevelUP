"""Roda a suíte inteira. Uso: python tests/rodar_testes.py

No Windows, um arquivo aberto não pode ser apagado. Alguns testes deixam o banco
de teste aberto até o coletor de lixo do Python fechar, e aí apagar a pasta
temporária no fim do teste daria erro (só no teste, nunca no app). Aqui a limpeza
das pastas temporárias fecha o que sobrou antes e ignora o que ainda estiver preso.
"""

import gc
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

if sys.platform == "win32":
    _rmtree = shutil.rmtree

    def _rmtree_tolerante(path, *args, **kwargs):
        gc.collect()
        kwargs["ignore_errors"] = True
        kwargs.pop("onerror", None)
        kwargs.pop("onexc", None)
        return _rmtree(path, **kwargs)

    shutil.rmtree = _rmtree_tolerante

    class _TemporaryDirectory(tempfile.TemporaryDirectory):
        def __init__(self, *args, **kwargs):
            kwargs["ignore_cleanup_errors"] = True
            super().__init__(*args, **kwargs)

        def cleanup(self):
            gc.collect()
            super().cleanup()

    tempfile.TemporaryDirectory = _TemporaryDirectory


if __name__ == "__main__":
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
