import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Modal de pergaminho que abre ao clicar num balão da vila
Popup {
    id: dlg
    property var req: null
    property bool locked: false
    signal deliverRequested(var req)

    readonly property int balance: backend.village && backend.village.balance > 0 ? backend.village.balance : 0
    readonly property bool ready: !locked && req && req.canComplete
    readonly property bool big: locked || (req && req.kind !== "side")
    readonly property color ink: "#3b2614"
    readonly property color inkSoft: "#6b4a2b"
    readonly property color inkMute: "#6b4c2c"

    function openFor(r) { locked = false; req = r; open() }
    function openLocked() { locked = true; req = null; open() }

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: 520
    padding: 34
    topPadding: 30
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    Overlay.modal: Rectangle { color: Theme.overlay }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 180 }
            NumberAnimation { property: "scale"; from: 0.9; to: 1; duration: 240; easing.type: Easing.OutBack }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 } }

    background: Parchment {}

    contentItem: ColumnLayout {
        spacing: 16

        // cabeçalho
        RowLayout {
            Layout.fillWidth: true
            spacing: 16
            Rectangle {
                implicitWidth: dlg.big ? 64 : 54
                implicitHeight: implicitWidth
                radius: implicitWidth / 2
                color: dlg.locked ? "#7f1d1d" : "#3b2614"
                border.color: dlg.ready ? "#d97706" : "#c9a86a"
                border.width: 3
                Text {
                    anchors.centerIn: parent
                    text: dlg.locked ? "🦹" : (dlg.req ? dlg.req.icon : "")
                    font.pixelSize: dlg.big ? 30 : 25
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                Text {
                    Layout.fillWidth: true
                    text: dlg.locked ? "FESTIVAL ADIADO"
                          : !dlg.req ? ""
                          : dlg.req.kind === "main" ? "MISSÃO PRINCIPAL  ·  CAPÍTULO " + dlg.req.chapter
                          : dlg.req.kind === "post" ? "PROJETO DA VILA"
                          : dlg.req.category.toUpperCase() + (dlg.req.sizeLabel !== "" ? "  ·  " + dlg.req.sizeLabel : "")
                    color: dlg.locked ? "#7a1a1a" : (dlg.big ? "#8a4207" : dlg.inkMute)
                    font.pixelSize: 11
                    font.bold: true
                    font.letterSpacing: 1.5
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: dlg.locked ? "O Lorde Cinzento ainda resiste" : (dlg.req ? dlg.req.title : "")
                    color: dlg.ink
                    font.pixelSize: 24
                    font.bold: true
                    font.family: "serif"
                    wrapMode: Text.WordWrap
                }
                Text {
                    Layout.fillWidth: true
                    visible: !dlg.locked
                    text: dlg.req ? "pedido por " + dlg.req.giver : ""
                    color: dlg.inkSoft
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
        }

        // divisória
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 1
            color: Qt.rgba(0.29, 0.18, 0.09, 0.3)
        }

        // a história
        Text {
            Layout.fillWidth: true
            text: dlg.locked
                  ? "Ninguém tem cabeça pra festa enquanto ele estiver por aí. Derrote o Lorde no chefe semanal pra liberar o último capítulo."
                  : (dlg.req ? "“" + dlg.req.story + (dlg.req.story.endsWith(".") ? "" : ".") + "”" : "")
            color: dlg.ink
            font.pixelSize: 16
            font.italic: !dlg.locked
            font.family: "serif"
            wrapMode: Text.WordWrap
            lineHeight: 1.25
        }

        // ouro entregue
        ColumnLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            visible: !dlg.locked
            spacing: 6
            Item {
                Layout.fillWidth: true
                implicitHeight: 14
                Rectangle {
                    anchors.fill: parent
                    radius: height / 2
                    color: Qt.rgba(0.29, 0.18, 0.09, 0.15)
                    border.color: Qt.rgba(0.29, 0.18, 0.09, 0.45)
                }
                Rectangle {
                    height: parent.height
                    radius: height / 2
                    width: Math.max(dlg.req && dlg.req.delivered > 0 ? height : 0, parent.width * (dlg.req ? dlg.req.progress : 0))
                    Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "#b45309" }
                        GradientStop { position: 1.0; color: "#f59e0b" }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: dlg.req ? "🪙 " + dlg.req.delivered + " / " + dlg.req.cost : ""
                    color: dlg.ink
                    font.pixelSize: 13
                    font.bold: true
                }
                Item { Layout.fillWidth: true }
                Text {
                    text: !dlg.req ? "" : dlg.ready ? "dá pra concluir!" : "faltam " + dlg.req.remaining
                    color: dlg.ready ? "#8a4207" : dlg.inkSoft
                    font.pixelSize: 13
                    font.bold: true
                }
            }
            Text {
                text: "No cofre: 🪙 " + dlg.balance
                color: dlg.inkMute
                font.pixelSize: 12
            }
        }

        // botões
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6
            spacing: 10
            Item { Layout.fillWidth: true }
            GameButton {
                primary: false
                paper: true
                text: "Fechar"
                onClicked: dlg.close()
            }
            GameButton {
                visible: !dlg.locked
                text: dlg.ready ? "🪙  Concluir pedido" : "🪙  Entregar ouro"
                accent: dlg.ready ? Theme.goldDeep : "#7c4a1e"
                enabled: dlg.balance > 0
                opacity: enabled ? 1 : 0.45
                onClicked: {
                    var r = dlg.req
                    dlg.close()
                    dlg.deliverRequested(r)
                }
            }
        }
    }
}
