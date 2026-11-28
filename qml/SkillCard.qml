import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Rectangle {
    id: card
    property var skill
    signal editRequested()
    signal xrayRequested()
    signal missionsRequested()

    readonly property color accent: skill ? skill.color : Theme.xp
    readonly property var review: skill && skill.review ? skill.review : ({})

    implicitHeight: 186
    radius: Theme.radius
    color: Theme.surface
    border.color: hover.containsMouse ? Qt.rgba(accent.r, accent.g, accent.b, 0.6) : Theme.border
    Behavior on border.color { ColorAnimation { duration: 150 } }

    // brilho de fundo na cor da skill
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.16) }
            GradientStop { position: 0.6; color: "transparent" }
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: card.xrayRequested()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Rectangle {
                implicitWidth: 54; implicitHeight: 54
                radius: 14
                color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.18)
                border.color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.5)
                Text { anchors.centerIn: parent; text: skill ? skill.icon : ""; font.pixelSize: 26 }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: skill ? skill.name : ""
                    color: Theme.text
                    font.pixelSize: 18
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    text: skill ? (skill.doneCount === 1 ? "1 missão concluída" : skill.doneCount + " missões concluídas") : ""
                    color: Theme.textMute
                    font.pixelSize: 12
                }
                Text {
                    text: "📊 clique pra ver o raio-x"
                    color: Theme.textDim
                    opacity: hover.containsMouse || editMouse.containsMouse ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 120 } }
                    font.pixelSize: 11
                }
            }
            // editar direto, sem abrir o raio-x (aparece ao passar o mouse)
            Rectangle {
                implicitWidth: 30; implicitHeight: 30
                Layout.alignment: Qt.AlignTop
                radius: 15
                opacity: hover.containsMouse || editMouse.containsMouse ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 120 } }
                color: editMouse.containsMouse ? Theme.surfaceHi : Qt.rgba(0, 0, 0, 0.25)
                border.color: Theme.border
                Text { anchors.centerIn: parent; text: "✎"; color: Theme.textDim; font.pixelSize: 14 }
                MouseArea {
                    id: editMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: parent.opacity > 0
                    cursorShape: Qt.PointingHandCursor
                    onClicked: card.editRequested()
                }
            }
            ColumnLayout {
                spacing: -2
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: "NÍVEL"
                    color: Theme.textMute
                    font.pixelSize: 10
                    font.bold: true
                    font.letterSpacing: 1
                }
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: skill ? skill.level : 1
                    color: card.accent
                    font.pixelSize: 34
                    font.bold: true
                }
            }
        }

        Item { Layout.fillHeight: true }

        // review: há quanto tempo a skill não ganha XP e pra onde ela está indo
        RowLayout {
            objectName: "reviewRow"
            Layout.fillWidth: true
            spacing: 10
            Text {
                objectName: "reviewLast"
                Layout.fillWidth: true
                text: card.review.lastLabel ? "⏱ último XP " + card.review.lastLabel : "⏱ ainda sem XP"
                color: Theme.textDim
                font.pixelSize: 12
                elide: Text.ElideRight
            }
            Text {
                objectName: "reviewTrend"
                text: card.review.hasMissions === false ? "sem missões ligadas" : (card.review.trendLabel || "")
                visible: text !== ""
                color: card.review.hasMissions === false ? Theme.textMute
                       : card.review.trend === "up" ? Theme.success
                       : card.review.trend === "down" ? Theme.rust : Theme.textDim
                font.pixelSize: 12
                font.bold: card.review.trend === "up" || card.review.trend === "down"
            }
        }

        XpBar {
            Layout.fillWidth: true
            barHeight: 10
            progress: skill ? skill.progress : 0
            colorA: Qt.darker(card.accent, 1.4)
            colorB: card.accent
        }

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: skill ? skill.xpInto + " / " + skill.xpNeeded + " XP" : ""
                color: Theme.textDim
                font.pixelSize: 12
            }
            Item { Layout.fillWidth: true }
            Text {
                text: skill ? "faltam " + (skill.xpNeeded - skill.xpInto) : ""
                color: Theme.textMute
                font.pixelSize: 12
            }
        }
    }

    // selo "Enferrujando": preso na borda de cima, leva pras missões da skill
    Rectangle {
        id: rustTag
        objectName: "rustTag"
        visible: card.review.badge === true
        z: 5
        anchors.right: parent.right
        anchors.rightMargin: 18
        y: -height / 2
        width: tagRow.implicitWidth + 20
        height: 24
        radius: 12
        color: tagMouse.containsMouse ? Qt.lighter(Theme.rustBg, 1.25) : Theme.rustBg
        border.color: Theme.rustEdge
        border.width: tagMouse.containsMouse ? 2 : 1
        Behavior on color { ColorAnimation { duration: 120 } }
        Row {
            id: tagRow
            anchors.centerIn: parent
            spacing: 5
            Text { text: "🕸️"; font.pixelSize: 11; anchors.verticalCenter: parent.verticalCenter }
            Text {
                text: "Enferrujando"
                color: Theme.rust
                font.pixelSize: 11
                font.bold: true
                font.letterSpacing: 0.5
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        MouseArea {
            id: tagMouse
            anchors.fill: parent
            anchors.margins: -4
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: card.missionsRequested()
        }

        ToolTip {
            id: tagTip
            objectName: "rustTip"
            visible: tagMouse.containsMouse
            delay: 250
            y: rustTag.height + 8
            x: rustTag.width - width
            padding: 12
            background: Rectangle {
                color: Theme.surfaceHi
                radius: Theme.radiusSm
                border.color: Theme.rustEdge
            }
            contentItem: Column {
                spacing: 4
                width: 250
                Text {
                    width: parent.width
                    text: (card.review.residentIcon || "") + "  " + (card.review.residentName || "")
                    color: Theme.rust
                    font.pixelSize: 12
                    font.bold: true
                    wrapMode: Text.WordWrap
                }
                Text {
                    width: parent.width
                    text: "\u201C" + (card.review.residentLine || "") + "\u201D"
                    color: Theme.text
                    font.pixelSize: 13
                    font.italic: true
                    wrapMode: Text.WordWrap
                }
                Text {
                    width: parent.width
                    text: card.review.reason || ""
                    visible: text !== ""
                    color: Theme.textDim
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                Text {
                    width: parent.width
                    topPadding: 4
                    text: "Clique pra ver as missões de " + (card.skill ? card.skill.name : "")
                    color: Theme.textMute
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }
    }
}
