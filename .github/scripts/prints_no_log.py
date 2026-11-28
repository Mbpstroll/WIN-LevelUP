"""Escreve os prints do roteiro no log do GitHub Actions, reduzidos, em base64.

Serve pra ver as telas do Windows sem baixar o artifact (o Claude, por exemplo,
lê o log mas nem sempre consegue baixar arquivos). Uso: python prints_no_log.py PASTA
"""
import base64
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage

app = QGuiApplication(sys.argv[:1])
pasta = Path(sys.argv[1])
for png in sorted(pasta.glob("*.png")):
    img = QImage(str(png)).scaledToWidth(640, Qt.SmoothTransformation)
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "JPG", 55)
    print(f"=== PRINT {png.name} ===")
    texto = base64.b64encode(bytes(data)).decode()
    for i in range(0, len(texto), 4000):
        print(texto[i:i + 4000])
    print(f"=== FIM {png.name} ===")
