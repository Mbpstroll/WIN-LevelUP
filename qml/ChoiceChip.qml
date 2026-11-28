import QtQuick
import "."

// Chip selecionável usado nos formulários
Rectangle {
    id: chip
    property string label: ""
    property string sublabel: ""
    property bool selected: false
    property color accent: Theme.xp
    property bool paper: false
    signal clicked()

    implicitWidth: Math.max(70, col.implicitWidth + 24)
    implicitHeight: sublabel ? 50 : 36
    radius: Theme.radiusSm
    color: selected ? Qt.rgba(accent.r, accent.g, accent.b, paper ? 0.14 : 0.18)
                    : paper ? (mouse.containsMouse ? Theme.paperDeep : "transparent")
                    : (mouse.containsMouse ? Theme.surfaceHi : Theme.bgDeep)
    border.color: selected ? accent : (paper ? Theme.paperLine : Theme.border)
    border.width: selected ? 2 : 1
    Behavior on color { ColorAnimation { duration: 100 } }

    Column {
        id: col
        anchors.centerIn: parent
        spacing: 1
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: chip.label
            color: chip.paper ? (chip.selected ? Theme.ink : Theme.inkSoft) : (chip.selected ? Theme.text : Theme.textDim)
            font.pixelSize: 13
            font.bold: chip.selected
        }
        Text {
            visible: chip.sublabel !== ""
            anchors.horizontalCenter: parent.horizontalCenter
            text: chip.sublabel
            color: chip.selected ? chip.accent : (chip.paper ? Theme.inkMute : Theme.textMute)
            font.pixelSize: 11
            font.bold: true
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: chip.clicked()
    }
}
