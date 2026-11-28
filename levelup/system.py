"""Integrações com o sistema: sons e abrir ao ligar o PC.

Versão Windows:
- o som toca pelo winsound, que já vem no Python do Windows (o PySide6-Essentials
  não traz o módulo de som do Qt, então ele não serve aqui)
- "abrir ao ligar" é uma entrada em HKEY_CURRENT_USER\\...\\CurrentVersion\\Run,
  que não pede permissão de administrador

O caminho do Linux continua aqui só pra o código rodar no Mint durante o
desenvolvimento e nos testes automáticos.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
# empacotado pelo PyInstaller: os arquivos do app ficam em sys._MEIPASS
FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
SOUNDS = ROOT / "assets" / "sounds"

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "LevelUP"

_winreg = None   # os testes trocam por um registro falso


def _reg():
    if _winreg is not None:
        return _winreg
    import winreg
    return winreg


# ---------- sons ----------
def _player():
    if IS_WINDOWS:
        return None
    # paplay funciona tanto em PulseAudio quanto em PipeWire
    for cmd in (["paplay"], ["pw-play"], ["aplay", "-q"]):
        if shutil.which(cmd[0]):
            return cmd
    return None


_PLAYER = _player()


def play(name: str):
    """Toca um som sem travar a interface. Falhas são ignoradas em silêncio."""
    path = SOUNDS / f"{name}.wav"
    if not path.exists():
        return
    if IS_WINDOWS:
        try:
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_NODEFAULT)
        except Exception:
            pass
        return
    if _PLAYER is None:
        return
    try:
        subprocess.Popen(_PLAYER + [str(path)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


# ---------- abrir ao ligar o PC ----------
def launch_command() -> str:
    """O comando que o Windows roda ao entrar: o LevelUP.exe instalado ou, rodando
    pelo código, o pythonw.exe (que abre sem a janela preta do terminal)."""
    if FROZEN:
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    windowless = exe.with_name("pythonw.exe")
    if windowless.exists():
        exe = windowless
    return f'"{exe}" "{ROOT / "main.py"}"'


def autostart_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(Path.home(), ".config")
    return Path(base) / "autostart" / "levelup.desktop"


def autostart_enabled() -> bool:
    if IS_WINDOWS:
        reg = _reg()
        try:
            with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY) as key:
                reg.QueryValueEx(key, RUN_NAME)
            return True
        except OSError:
            return False
    return autostart_file().exists()


def _linux_launch_command() -> str:
    installed = Path.home() / ".local" / "bin" / "levelup"
    if installed.exists():
        return str(installed)
    return f'"{sys.executable}" "{ROOT / "main.py"}"'


def set_autostart(enabled: bool) -> bool:
    if IS_WINDOWS:
        reg = _reg()
        try:
            with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, RUN_KEY, 0, reg.KEY_SET_VALUE) as key:
                if enabled:
                    reg.SetValueEx(key, RUN_NAME, 0, reg.REG_SZ, launch_command())
                else:
                    try:
                        reg.DeleteValue(key, RUN_NAME)
                    except FileNotFoundError:
                        pass
        except OSError:
            pass
        return autostart_enabled()

    path = autostart_file()
    try:
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Level Up\n"
                "Comment=Suba de nível na vida real\n"
                f"Exec={_linux_launch_command()}\n"
                f"Icon={ROOT / 'assets' / 'levelup.svg'}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n"
                "X-GNOME-Autostart-Delay=5\n",
                encoding="utf-8",
            )
        elif path.exists():
            path.unlink()
    except OSError:
        pass
    return autostart_enabled()
