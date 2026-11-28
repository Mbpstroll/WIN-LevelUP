import QtQuick
import "."

// "+25 XP" que sobe e some
Rectangle {
    id: toast
    property int amount: 0
    property string skillName: ""
    property string skillIcon: ""
    property string detail: ""
    property int gold: 0
    property int damage: 0

    width: row.implicitWidth + 28
    height: 44
    radius: 22
    color: Theme.surfaceHi
    border.color: Theme.xp
    opacity: 0

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 10
        Text { text: toast.skillIcon; font.pixelSize: 18; anchors.verticalCenter: parent.verticalCenter }
        Text {
            text: "+" + toast.amount + " XP"
            color: Theme.xp
            font.pixelSize: 17
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            text: toast.skillName
            color: Theme.textDim
            font.pixelSize: 14
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: toast.gold > 0
            text: "·  +" + toast.gold + " 🪙"
            color: Theme.gold
            font.pixelSize: 15
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: toast.damage > 0
            text: "·  ⚔ " + toast.damage
            color: Theme.danger
            font.pixelSize: 15
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: toast.detail !== ""
            text: "·  " + toast.detail
            color: Theme.textMute
            font.pixelSize: 13
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    property real lift: 0
    transform: Translate { y: -toast.lift }

    SequentialAnimation {
        running: true
        ParallelAnimation {
            NumberAnimation { target: toast; property: "opacity"; to: 1; duration: 180 }
            NumberAnimation { target: toast; property: "lift"; from: 0; to: 30; duration: 350; easing.type: Easing.OutBack }
        }
        PauseAnimation { duration: 1500 }
        ParallelAnimation {
            NumberAnimation { target: toast; property: "opacity"; to: 0; duration: 400 }
            NumberAnimation { target: toast; property: "lift"; to: 60; duration: 400 }
        }
        ScriptAction { script: toast.destroy() }
    }
}
