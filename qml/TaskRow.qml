import QtQuick
import QtQuick.Layouts
import "."

Rectangle {
    id: row
    property var task
    signal editRequested(var task)
    signal progressRequested(var task)

    readonly property bool done: task ? task.done : false
    readonly property bool hasProgress: task ? task.target > 0 : false
    readonly property color diffColor: task ? (Theme.difficultyColors[task.difficulty] || Theme.xp) : Theme.xp

    implicitHeight: hasProgress ? 80 : 62
    radius: Theme.radius
    color: hover.containsMouse ? Theme.surfaceHi : Theme.surface
    border.color: done ? Qt.rgba(0.59, 0.79, 0.42, 0.25) : Theme.border
    Behavior on color { ColorAnimation { duration: 120 } }

    // faixa da cor da skill
    Rectangle {
        width: 4
        height: parent.height - 20
        radius: 2
        anchors.left: parent.left
        anchors.leftMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        color: task ? task.skillColor : Theme.xp
        opacity: row.done ? 0.35 : 1
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 16
        spacing: 14

        // Checkbox
        Item {
            implicitWidth: 30; implicitHeight: 30
            Rectangle {
                id: check
                anchors.fill: parent
                radius: 8
                color: row.done ? Theme.success : "transparent"
                border.color: row.done ? Theme.success : (checkMouse.containsMouse ? Theme.xp : Theme.borderHi)
                border.width: 2
                Behavior on color { ColorAnimation { duration: 150 } }
                Text {
                    anchors.centerIn: parent
                    text: row.done ? "✓" : "+"
                    color: row.done ? "#05261a" : (checkMouse.containsMouse ? Theme.xp : Theme.textDim)
                    font.pixelSize: row.done ? 18 : 20
                    font.bold: true
                    visible: row.done || row.hasProgress
                }
            }
            SequentialAnimation {
                id: pop
                NumberAnimation { target: check; property: "scale"; to: 1.3; duration: 110; easing.type: Easing.OutQuad }
                NumberAnimation { target: check; property: "scale"; to: 1.0; duration: 220; easing.type: Easing.OutBack }
            }
            MouseArea {
                id: checkMouse
                anchors.fill: parent
                anchors.margins: -6
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (row.done) {
                        backend.undoTask(row.task.id)
                    } else if (row.hasProgress) {
                        row.progressRequested(row.task)
                    } else {
                        pop.restart()
                        backend.completeTask(row.task.id)
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Text {
                Layout.fillWidth: true
                text: task ? task.title : ""
                color: row.done ? Theme.textMute : (task && !task.scheduledToday ? Theme.textDim : Theme.text)
                font.pixelSize: 15
                font.bold: true
                font.strikeout: row.done
                elide: Text.ElideRight
            }
            // Linha de detalhes: em janela estreita as skills extras encolhem
            // primeiro (com "…"), depois o nome da skill; a recorrência fica sempre.
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    Layout.maximumWidth: Math.ceil(implicitWidth) + 1
                    Layout.minimumWidth: Math.min(implicitWidth, 110)
                    text: task ? task.skillIcon + "  " + task.skillName : ""
                    color: Theme.textDim
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                Text {
                    visible: task ? task.extraSkills.length > 0 : false
                    Layout.fillWidth: true
                    Layout.maximumWidth: Math.ceil(implicitWidth) + 1
                    Layout.minimumWidth: 0
                    text: task ? task.extraSkills.map(function (e) { return "+ " + e.icon + " " + e.name }).join("   ") : ""
                    color: Theme.textMute
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                Rectangle { width: 3; height: 3; radius: 2; color: Theme.textMute }
                Text {
                    text: task ? task.recurrenceLabel : ""
                    color: Theme.textMute
                    font.pixelSize: 12
                }
                // diária fora do dia dela: quando ela volta
                Rectangle {
                    visible: task ? task.backLabel !== "" && !row.done : false
                    width: 3; height: 3; radius: 2; color: Theme.textMute
                }
                Text {
                    objectName: "backLabel"
                    visible: task ? task.backLabel !== "" && !row.done : false
                    text: task ? task.backLabel : ""
                    color: Theme.textDim
                    font.pixelSize: 12
                }
            }
            RowLayout {
                visible: row.hasProgress
                Layout.fillWidth: true
                Layout.topMargin: 2
                spacing: 10
                XpBar {
                    Layout.fillWidth: true
                    Layout.maximumWidth: 260
                    Layout.minimumWidth: 80
                    barHeight: 6
                    progress: row.hasProgress ? task.progress / task.target : 0
                    colorA: Qt.darker(task ? task.skillColor : Theme.xp, 1.4)
                    colorB: task ? task.skillColor : Theme.xp
                    opacity: row.done ? 0.5 : 1
                }
                Text {
                    Layout.fillWidth: true
                    Layout.maximumWidth: Math.ceil(implicitWidth) + 1
                    Layout.minimumWidth: Math.min(implicitWidth, 90)
                    text: row.hasProgress ? task.progress + "/" + task.target + " " + task.unit : ""
                    color: row.done ? Theme.textMute : Theme.textDim
                    font.pixelSize: 12
                    font.bold: true
                    elide: Text.ElideRight
                }
            }
        }

        // Ações (aparecem no hover)
        Row {
            spacing: 4
            opacity: hover.containsMouse || editMouse.containsMouse || undoMouse.containsMouse ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Rectangle {
                visible: row.hasProgress && !row.done && task.progress > 0
                width: 30; height: 30; radius: 8
                color: undoMouse.containsMouse ? Theme.borderHi : "transparent"
                Text { anchors.centerIn: parent; text: "↶"; color: Theme.textDim; font.pixelSize: 16; font.bold: true }
                MouseArea {
                    id: undoMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: backend.undoTask(row.task.id)
                }
            }
            Rectangle {
                width: 30; height: 30; radius: 8
                color: editMouse.containsMouse ? Theme.borderHi : "transparent"
                Text { anchors.centerIn: parent; text: "✏️"; font.pixelSize: 13 }
                MouseArea {
                    id: editMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: row.editRequested(row.task)
                }
            }
        }

        // Dificuldade
        Rectangle {
            implicitWidth: diffLabel.implicitWidth + 18
            implicitHeight: 24
            radius: 12
            color: Qt.rgba(row.diffColor.r, row.diffColor.g, row.diffColor.b, 0.14)
            border.color: Qt.rgba(row.diffColor.r, row.diffColor.g, row.diffColor.b, 0.45)
            opacity: row.done ? 0.5 : 1
            Text {
                id: diffLabel
                anchors.centerIn: parent
                text: task ? task.difficultyLabel : ""
                color: row.diffColor
                font.pixelSize: 11
                font.bold: true
            }
        }

        // XP
        Text {
            Layout.preferredWidth: 64
            horizontalAlignment: Text.AlignRight
            text: task ? "+" + task.xp + " XP" : ""
            color: row.done ? Theme.textMute : Theme.xp
            font.pixelSize: 14
            font.bold: true
        }
    }
}
