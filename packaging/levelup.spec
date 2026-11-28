# Receita do PyInstaller: transforma o app num LevelUP.exe com tudo dentro
# (Python, PySide6, telas e imagens). Quem roda é o GitHub Actions, num Windows.
# Pra montar na mão, de dentro da pasta do projeto:
#   pyinstaller packaging/levelup.spec --noconfirm
# O resultado fica em dist/LevelUP/ (a pasta inteira é o app; o .exe sozinho não roda).

from pathlib import Path

ROOT = Path(SPECPATH).parent
ICON = ROOT / "assets" / "levelup.ico"

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    # telas e imagens vão junto, nas mesmas pastas do código (o app acha por sys._MEIPASS)
    datas=[(str(ROOT / "qml"), "qml"), (str(ROOT / "assets"), "assets")],
    hiddenimports=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LevelUP",
    icon=str(ICON),
    console=False,          # sem a janela preta do terminal
    upx=False,              # compactar o .exe aumenta os alarmes falsos de antivírus
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="LevelUP",
)
