import QtQuick
import "."

// Rótulo pequeno dos formulários
Text {
    property bool paper: false
    color: paper ? Theme.inkMute : Theme.textMute
    font.pixelSize: 11
    font.bold: true
    font.letterSpacing: 2
}
