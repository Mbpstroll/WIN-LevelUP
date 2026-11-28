import QtQuick
import QtQuick.Controls.Basic
import "."

Button {
    id: control
    property bool primary: true
    property bool danger: false
    property bool paper: false      // botão secundário em cima de pergaminho
    property color accent: danger ? Theme.danger : Theme.xpGlow

    implicitHeight: 40
    leftPadding: 18
    rightPadding: 18
    font.pixelSize: 14
    font.bold: true
    hoverEnabled: true

    contentItem: Text {
        text: control.text
        font: control.font
        color: control.primary ? "white" : control.paper ? Theme.inkSoft : (control.danger ? Theme.danger : Theme.textDim)
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: Theme.radiusSm
        color: control.primary
               ? (control.down ? Qt.darker(control.accent, 1.3)
                               : control.hovered ? Qt.lighter(control.accent, 1.15) : control.accent)
               : control.paper ? (control.hovered ? Theme.paperDeep : "transparent")
               : (control.hovered ? Theme.surfaceHi : "transparent")
        border.color: control.primary ? Qt.lighter(control.accent, 1.3) : control.paper ? Theme.paperLine : Theme.border
        border.width: 1
        Behavior on color { ColorAnimation { duration: 120 } }
    }

    scale: down ? 0.97 : 1
    Behavior on scale { NumberAnimation { duration: 80 } }
}
