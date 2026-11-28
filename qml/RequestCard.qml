import QtQuick
import QtQuick.Layouts
import "."

// Pedido da vila: principal (grande) ou secundário (compacto)
Rectangle {
    id: card
    property var req
    property bool big: false
    property int balance: 0
    signal deliverRequested(var req)

    readonly property bool ready: req && req.canComplete
    readonly property color accent: big ? Theme.gold : Theme.xp

    implicitHeight: col.implicitHeight + (big ? 48 : 36)
    radius: Theme.radius
    color: Theme.surface
    border.color: ready ? Theme.gold : (big ? Qt.rgba(0.95, 0.76, 0.31, 0.4) : Theme.border)
    border.width: ready ? 2 : 1

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        visible: card.big
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(0.95, 0.76, 0.31, 0.12) }
            GradientStop { position: 0.6; color: "transparent" }
        }
    }

    // brilho pulsando quando já dá pra concluir
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: "transparent"
        border.color: Theme.gold
        border.width: 2
        visible: card.ready
        SequentialAnimation on opacity {
            loops: Animation.Infinite
            running: card.ready && card.visible
            NumberAnimation { from: 0.15; to: 0.8; duration: 900; easing.type: Easing.InOutSine }
            NumberAnimation { from: 0.8; to: 0.15; duration: 900; easing.type: Easing.InOutSine }
        }
    }

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: card.big ? 24 : 18
        spacing: card.big ? 12 : 9

        RowLayout {
            Layout.fillWidth: true
            spacing: card.big ? 16 : 12
            Rectangle {
                implicitWidth: card.big ? 64 : 44
                implicitHeight: implicitWidth
                radius: implicitWidth / 2
                color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.15)
                border.color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.6)
                border.width: 2
                Text {
                    anchors.centerIn: parent
                    text: card.req ? card.req.icon : ""
                    font.pixelSize: card.big ? 32 : 22
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: !card.req ? "" : card.big
                          ? (card.req.kind === "main" ? "MISSÃO PRINCIPAL  ·  CAPÍTULO " + card.req.chapter
                                                      : "PROJETO DA VILA")
                          : card.req.category.toUpperCase()
                    color: card.big ? Theme.gold : Theme.textMute
                    font.pixelSize: 10
                    font.bold: true
                    font.letterSpacing: card.big ? 1.5 : 1
                    wrapMode: card.big ? Text.NoWrap : Text.WordWrap
                    elide: Text.ElideRight
                }
                Text {
                    visible: card.big
                    Layout.fillWidth: true
                    text: card.req ? card.req.title : ""
                    color: Theme.text
                    font.pixelSize: 22
                    font.bold: true
                    wrapMode: Text.WordWrap
                }
                Text {
                    visible: card.big
                    Layout.fillWidth: true
                    text: card.req ? "pedido por " + card.req.giver : ""
                    color: Theme.textDim
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }
            Rectangle {
                visible: !card.big && card.req && card.req.sizeLabel !== ""
                Layout.alignment: Qt.AlignTop
                implicitWidth: sizeText.implicitWidth + 14
                implicitHeight: 20
                radius: 10
                color: Theme.bgDeep
                border.color: Theme.border
                Text {
                    id: sizeText
                    anchors.centerIn: parent
                    text: card.req ? card.req.sizeLabel : ""
                    color: Theme.textMute
                    font.pixelSize: 10
                    font.bold: true
                }
            }
        }

        ColumnLayout {
            visible: !card.big
            Layout.fillWidth: true
            spacing: 2
            Text {
                Layout.fillWidth: true
                text: card.req ? card.req.title : ""
                color: Theme.text
                font.pixelSize: 15
                font.bold: true
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                text: card.req ? "pedido por " + card.req.giver : ""
                color: Theme.textDim
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }

        Text {
            Layout.fillWidth: true
            text: card.req ? card.req.story : ""
            color: Theme.textDim
            font.pixelSize: card.big ? 14 : 12
            font.italic: true
            wrapMode: Text.WordWrap
            lineHeight: 1.15
            maximumLineCount: card.big ? 4 : 3
            elide: Text.ElideRight
        }

        // barra de ouro entregue
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 5
            Item {
                Layout.fillWidth: true
                implicitHeight: card.big ? 14 : 10
                Rectangle { anchors.fill: parent; radius: height / 2; color: Theme.bgDeep; border.color: Theme.border }
                Rectangle {
                    height: parent.height
                    radius: height / 2
                    width: Math.max(card.req && card.req.delivered > 0 ? height : 0, parent.width * (card.req ? card.req.progress : 0))
                    Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Theme.goldDeep }
                        GradientStop { position: 1.0; color: Theme.gold }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: card.req ? "🪙 " + card.req.delivered + " / " + card.req.cost : ""
                    color: Theme.text
                    font.pixelSize: 12
                    font.bold: true
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: !card.req ? "" : card.ready ? "dá pra concluir!" : "faltam " + card.req.remaining
                    color: card.ready ? Theme.gold : Theme.textMute
                    font.pixelSize: 12
                    font.bold: card.ready
                }
            }
        }

        GameButton {
            Layout.alignment: card.big ? Qt.AlignLeft : Qt.AlignHCenter
            Layout.fillWidth: !card.big
            text: card.ready ? "🪙  Concluir pedido" : "🪙  Entregar ouro"
            accent: card.ready ? Theme.goldDeep : Theme.xpGlow
            enabled: card.balance > 0
            opacity: enabled ? 1 : 0.4
            onClicked: card.deliverRequested(card.req)
        }
    }
}
