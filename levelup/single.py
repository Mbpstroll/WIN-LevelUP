"""Garante que só uma janela do Level Up use o mesmo banco por vez.

Se o app já estiver aberto (ex: o autostart abriu e você clicou no atalho),
a segunda abertura só traz a janela que já existe pra frente e fecha.
"""

import hashlib
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket


def _name(db_path) -> str:
    key = hashlib.sha1(str(Path(db_path).resolve()).encode()).hexdigest()[:12]
    return f"levelup-{key}"


def acquire(db_path):
    """Tenta pegar a trava do banco. Retorna a trava, ou None se outra janela já tem."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(db_path.with_name(db_path.name + ".lock")))
    lock.setStaleLockTime(0)          # trava de um app que travou/fechou à força é liberada
    if lock.tryLock(100):
        return lock
    return None


def force_acquire(db_path):
    """Pega a trava mesmo se ela ficou pra trás (ex: PC desligado com o app aberto)."""
    db_path = Path(db_path)
    lock = QLockFile(str(db_path.with_name(db_path.name + ".lock")))
    lock.removeStaleLockFile()
    if not lock.tryLock(100):
        Path(str(db_path) + ".lock").unlink(missing_ok=True)
        lock.tryLock(100)
    return lock


def notify_running(db_path) -> bool:
    """Pede pra janela que já está aberta aparecer. Retorna True se conseguiu avisar."""
    sock = QLocalSocket()
    sock.connectToServer(_name(db_path))
    if not sock.waitForConnected(1000):
        return False
    sock.write(b"show")
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def listen(db_path, on_show, parent=None):
    """Fica ouvindo pedidos de outra abertura e chama on_show() quando chegar um."""
    name = _name(db_path)
    QLocalServer.removeServer(name)   # limpa sobra de um app que fechou à força
    server = QLocalServer(parent)

    def _incoming():
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.disconnected.connect(conn.deleteLater)
        on_show()

    server.newConnection.connect(_incoming)
    server.listen(name)
    return server
