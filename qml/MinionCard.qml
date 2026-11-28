import QtQuick
import QtQuick.Layouts
import "."

// Capanga do dia (segunda a sexta), logo abaixo do chefe.
// O XP do dia dá dano nele. Derrotar rende 3 de ouro; se sobreviver, foge à meia-noite
// e o que sobrou de vida cura o chefe. No fim de semana o card some.
Rectangle {
    id: card
    property var minion: backend.minion
    signal bestiaryRequested(string key)
    readonly property bool has: minion && minion.key !== undefined
    readonly property bool defeated: has && minion.defeated
    readonly property real hpRatio: has && minion.maxHp > 0 ? minion.hp / minion.maxHp : 0
    readonly property bool compact: width < 700
    readonly property color accent: "#d0703a"

    visible: has
    implicitHeight: 64
    radius: Theme.radius
    color: Theme.surface
    border.color: minionMouse.containsMouse ? "#8a6a44" : Theme.borderHi
    border.width: 2
    clip: true

    function hit(amount) {
        hitText.text = "-" + amount
        hitAnim.restart()
    }

    // brilho de fundo
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, card.defeated ? 0.06 : 0.14) }
            GradientStop { position: 0.5; color: "transparent" }
        }
    }

    Item {
        id: body
        anchors.fill: parent

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 18
            spacing: 14

            // retrato
            Rectangle {
                id: portrait
                implicitWidth: 42; implicitHeight: 42; radius: 21
                color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.16)
                border.color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, card.defeated ? 0.3 : 0.7)
                border.width: 2
                Text {
                    anchors.centerIn: parent
                    text: card.has ? card.minion.icon : ""
                    font.pixelSize: 21
                    opacity: card.defeated ? 0.35 : 1
                }
                Text {
                    anchors.centerIn: parent
                    visible: card.defeated
                    text: "✕"
                    color: Theme.danger
                    font.pixelSize: 34
                    font.bold: true
                    opacity: 0.85
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 5
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    spacing: 10
                    Text {
                        text: "CAPANGA DO DIA"
                        color: Theme.textMute
                        font.pixelSize: 10
                        font.bold: true
                        font.letterSpacing: 2
                    }
                    Text {
                        objectName: "minionName"
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: card.has ? card.minion.name : ""
                        color: card.defeated ? Theme.textDim : Theme.text
                        font.pixelSize: 15
                        font.bold: true
                        elide: Text.ElideRight
                    }
                }
                // barra de vida
                Item {
                    Layout.fillWidth: true
                    Layout.maximumWidth: 420
                    implicitHeight: 16
                    Rectangle {
                        anchors.fill: parent
                        radius: 8
                        color: Theme.bgDeep
                        border.color: Theme.border
                    }
                    Rectangle {
                        height: parent.height
                        radius: 8
                        width: Math.max(card.hpRatio > 0 ? 16 : 0, parent.width * card.hpRatio)
                        Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            // laranja queimado, pra não confundir com o vermelho do chefe
                            // (texto branco passa no AA em toda a barra: 5.1 a 9)
                            GradientStop { position: 0.0; color: "#6e2a0c" }
                            GradientStop { position: 1.0; color: "#b4501e" }
                        }
                    }
                    Text {
                        objectName: "minionHpText"
                        anchors.centerIn: parent
                        text: card.has ? (card.defeated ? "DERROTADO" : card.minion.hp + " / " + card.minion.maxHp + " HP") : ""
                        color: "white"
                        font.pixelSize: 11
                        font.bold: true
                        style: Text.Outline
                        styleColor: Qt.rgba(0, 0, 0, 0.6)
                    }
                }
            }

            // recompensa e o que acontece se ele fugir
            ColumnLayout {
                spacing: 3
                Layout.alignment: Qt.AlignVCenter
                Text {
                    objectName: "minionReward"
                    Layout.alignment: Qt.AlignRight
                    text: card.defeated ? "🪙 +" + (card.has ? card.minion.gold : 3) + " no cofre"
                                        : "🪙 +" + (card.has ? card.minion.gold : 3) + (card.compact ? "" : " se derrotar")
                    color: Theme.gold
                    font.pixelSize: 13
                    font.bold: true
                }
                Text {
                    objectName: "minionHeal"
                    Layout.alignment: Qt.AlignRight
                    text: !card.has ? ""
                          : card.defeated ? "✓ não vai curar o chefe"
                          : card.minion.bossDown ? "chefe já caiu: nada pra curar"
                          : (card.compact ? "💚 cura " : "💚 se fugir, cura ") + card.minion.heal + " do chefe"
                    color: card.defeated ? Theme.success : Theme.textDim
                    font.pixelSize: 12
                }
            }
        }
    }

    // dano subindo
    Text {
        id: hitText
        x: 40
        y: 10
        color: Theme.danger
        font.pixelSize: 18
        font.bold: true
        style: Text.Outline
        styleColor: "#3b0a0a"
        opacity: 0
    }

    SequentialAnimation {
        id: hitAnim
        ParallelAnimation {
            SequentialAnimation {
                NumberAnimation { target: body; property: "x"; to: -5; duration: 45 }
                NumberAnimation { target: body; property: "x"; to: 5; duration: 70 }
                NumberAnimation { target: body; property: "x"; to: 0; duration: 60 }
            }
            SequentialAnimation {
                NumberAnimation { target: portrait; property: "scale"; to: 0.86; duration: 70 }
                NumberAnimation { target: portrait; property: "scale"; to: 1; duration: 240; easing.type: Easing.OutBack }
            }
            SequentialAnimation {
                PropertyAction { target: hitText; property: "y"; value: 18 }
                NumberAnimation { target: hitText; property: "opacity"; to: 1; duration: 80 }
                NumberAnimation { target: hitText; property: "y"; to: 0; duration: 600; easing.type: Easing.OutCubic }
                NumberAnimation { target: hitText; property: "opacity"; to: 0; duration: 250 }
            }
        }
    }

    // clicar abre o Bestiário na ficha dele
    MouseArea {
        id: minionMouse
        objectName: "minionCardMouse"
        anchors.fill: parent
        hoverEnabled: true
        enabled: card.has
        cursorShape: Qt.PointingHandCursor
        onClicked: card.bestiaryRequested(card.minion.key || "")
    }
}
