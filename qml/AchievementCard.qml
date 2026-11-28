import QtQuick
import QtQuick.Layouts
import "."

// Uma conquista na galeria
Rectangle {
    id: card
    property var a
    readonly property bool unlocked: a && a.tier > 0
    readonly property bool hidden: a && a.hidden
    readonly property color medal: a ? a.tierColor : Theme.border

    implicitHeight: 172
    radius: Theme.radius
    color: Theme.surface
    border.color: unlocked ? Qt.rgba(medal.r, medal.g, medal.b, 0.55) : Theme.border

    // brilho de fundo na cor da medalha
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        visible: card.unlocked
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(card.medal.r, card.medal.g, card.medal.b, 0.14) }
            GradientStop { position: 0.7; color: "transparent" }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            // medalha
            Item {
                implicitWidth: 52; implicitHeight: 52
                Rectangle {
                    anchors.fill: parent
                    radius: 26
                    color: card.unlocked ? Qt.rgba(card.medal.r, card.medal.g, card.medal.b, 0.2) : Theme.bgDeep
                    border.color: card.unlocked ? card.medal : Theme.border
                    border.width: card.unlocked ? 3 : 1
                }
                Text {
                    anchors.centerIn: parent
                    text: card.hidden ? "🔒" : (card.a ? card.a.icon : "")
                    font.pixelSize: 24
                    opacity: card.unlocked ? 1 : 0.3
                }
                // brilho girando no Diamante
                Rectangle {
                    visible: card.a && card.a.diamond
                    anchors.fill: parent
                    anchors.margins: -4
                    radius: width / 2
                    color: "transparent"
                    border.color: "#e0e7ff"
                    border.width: 2
                    SequentialAnimation on opacity {
                        loops: Animation.Infinite
                        running: card.visible && card.a && card.a.diamond
                        NumberAnimation { from: 0.2; to: 0.9; duration: 900; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 0.9; to: 0.2; duration: 900; easing.type: Easing.InOutSine }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: card.hidden ? "???" : (card.a ? card.a.name : "")
                    color: card.unlocked ? Theme.text : Theme.textDim
                    font.pixelSize: 15
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: card.hidden ? "Conquista secreta" : (card.a ? card.a.desc : "")
                    color: Theme.textMute
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }
            }
        }

        // níveis (7 pontinhos) ou selo de única
        RowLayout {
            Layout.fillWidth: true
            spacing: 5
            visible: card.a && card.a.tiered
            Repeater {
                model: 7
                delegate: Rectangle {
                    required property int index
                    implicitWidth: 14; implicitHeight: 14
                    radius: 7
                    readonly property color c: ["#9ca3af", "#cd7f32", "#d1d5db", "#fbbf24", "#a5f3fc", "#34d399", "#93c5fd"][index]
                    color: card.a && index < card.a.tier ? c : "transparent"
                    border.color: card.a && index < card.a.tier ? c : Theme.border
                    border.width: 1.5
                }
            }
            Item { Layout.fillWidth: true }
            Text {
                text: card.a && card.a.tier > 0 ? card.a.tierName : "bloqueada"
                color: card.unlocked ? card.medal : Theme.textMute
                font.pixelSize: 11
                font.bold: true
            }
        }

        Item { Layout.fillHeight: true }

        // progresso até o próximo nível
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            visible: card.a && card.a.tiered && card.a.hasNext
            Item {
                Layout.fillWidth: true
                implicitHeight: 6
                Rectangle { anchors.fill: parent; radius: 3; color: Theme.bgDeep }
                Rectangle {
                    height: parent.height; radius: 3
                    width: parent.width * (card.a ? card.a.progress : 0)
                    color: card.a && card.a.tier < 7 ? ["#9ca3af", "#cd7f32", "#d1d5db", "#fbbf24", "#a5f3fc", "#34d399", "#93c5fd"][card.a.tier] : Theme.xp
                }
            }
            Text {
                text: card.a && card.a.hasNext
                      ? card.a.value.toLocaleString(Qt.locale("pt_BR"), "f", 0) + " / "
                        + card.a.next.toLocaleString(Qt.locale("pt_BR"), "f", 0) + "  →  " + card.a.nextTierName
                      : ""
                color: Theme.textDim
                font.pixelSize: 11
            }
        }

        Text {
            Layout.fillWidth: true
            visible: card.a && (!card.a.tiered || !card.a.hasNext)
            text: !card.a ? "" : card.a.diamond ? "💎 Nível máximo"
                  : card.unlocked ? "✓ Desbloqueada" + (card.a.unlockedAt && !card.a.retro ? " em " + card.a.unlockedAt : "")
                  : card.hidden ? "Continue jogando pra descobrir" : "Conquista única"
            color: card.unlocked ? Theme.success : Theme.textMute
            font.pixelSize: 11
            font.bold: card.unlocked
        }

        Text {
            Layout.fillWidth: true
            visible: !card.hidden
            text: card.a ? (card.a.titleUnlocked ? "🏅 Título: " + card.a.title
                                                 : "🏅 Título " + (card.a.tiered ? "no Ouro" : "ao desbloquear")) : ""
            color: card.a && card.a.titleUnlocked ? Theme.gold : Theme.textMute
            font.pixelSize: 11
            elide: Text.ElideRight
        }
    }
}
