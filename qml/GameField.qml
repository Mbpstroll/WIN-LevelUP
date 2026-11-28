import QtQuick
import QtQuick.Controls.Basic
import "."

TextField {
    id: field
    implicitHeight: 44
    property bool paper: false
    color: paper ? Theme.ink : Theme.text
    placeholderTextColor: paper ? Theme.inkMute : Theme.textMute
    selectionColor: Theme.xpGlow
    selectedTextColor: "white"
    font.pixelSize: 15
    leftPadding: 14
    rightPadding: 14
    background: Rectangle {
        radius: Theme.radiusSm
        color: field.paper ? "#fbf4e3" : Theme.bgDeep
        border.color: field.activeFocus ? (field.paper ? Theme.inkGold : Theme.xp) : (field.paper ? Theme.paperLine : Theme.border)
        border.width: field.activeFocus ? 2 : 1
    }
}
