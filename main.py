#!/usr/bin/env python3
"""Level Up: sistema de níveis da vida real."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from levelup import __version__, single
from levelup.backend import Backend
from levelup.db import Database, default_db_path

# empacotado pelo PyInstaller, os arquivos (qml, assets) ficam em sys._MEIPASS
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
IS_WINDOWS = sys.platform == "win32"


def _write_report(db):
    """Relatório pro Claude. Falha nunca impede o app de fechar."""
    try:
        from levelup import report
        report.write_report(db)
    except Exception:
        pass


def main():
    if IS_WINDOWS:
        # sem isso, rodando pelo pythonw, a barra de tarefas mostra o ícone do Python
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LevelUP.App")
        except Exception:
            pass
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("levelup")
    app.setOrganizationName("levelup")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("levelup")
    # PNG não depende de plugin de imagem, então funciona igual no .exe
    app.setWindowIcon(QIcon(str(ROOT / "assets" / "levelup.png")))

    db_path = Path(os.environ.get("LEVELUP_DB") or default_db_path())
    # uma janela só por banco: se já estiver aberto, traz a janela existente pra frente
    lock = single.acquire(db_path)
    if lock is None:
        if single.notify_running(db_path):
            sys.exit(0)
        # ninguém respondeu: a trava sobrou de um app que não fechou direito
        lock = single.force_acquire(db_path)

    # desligar o PC (ou fechar pelo sistema) encerra o app direitinho
    import signal
    from PySide6.QtCore import QTimer as _Tick
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    tick = _Tick()
    tick.timeout.connect(lambda: None)   # dá chance do Python tratar o sinal
    tick.start(500)

    db = Database(db_path)
    backend = Backend(db, parent=app)

    if IS_WINDOWS:
        from levelup import system
        # "abrir ao ligar" ligado: regrava o caminho, caso o app tenha mudado de pasta
        if system.autostart_enabled():
            system.set_autostart(True)
        # o Windows avisa antes de desligar: grava o relatório já, porque o código depois
        # do app.exec() pode não chegar a rodar
        try:
            app.commitDataRequest.connect(lambda *_: _write_report(db))
        except Exception:
            pass

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(ROOT / "qml" / "Main.qml")))
    if not engine.rootObjects():
        sys.exit(1)

    win = engine.rootObjects()[0]

    def bring_to_front():
        win.show()
        win.raise_()
        win.requestActivate()

    server = single.listen(db_path, bring_to_front, parent=app)  # noqa: F841 (precisa ficar vivo)

    # Atalho pra capturar telas em testes: LEVELUP_SHOT=arquivo.png
    shot = os.environ.get("LEVELUP_SHOT")
    if shot:
        from PySide6.QtCore import QTimer
        page = int(os.environ.get("LEVELUP_PAGE", "0"))
        win.setProperty("currentPage", page)
        if os.environ.get("LEVELUP_DEMO_LEVELUP"):
            QTimer.singleShot(300, lambda: backend.levelUp.emit("skill", "Guitarra", "🎸", 5))
        delay = int(os.environ.get("LEVELUP_SHOT_DELAY", "1500"))
        QTimer.singleShot(delay, lambda: (win.grabWindow().save(shot), app.quit()))

    code = app.exec()
    # relatório pro Claude com o que foi feito até fechar (falha não impede de fechar)
    _write_report(db)
    # destrói a interface antes do backend pra não gerar avisos ao fechar
    del engine
    lock.unlock()
    sys.exit(code)


if __name__ == "__main__":
    main()
