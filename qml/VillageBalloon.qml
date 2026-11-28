import QtQuick
import "."

// Balão com o ícone de um pedido da vila. A ponta (base do rabinho) fica em (tipX, tipY).
Item {
    id: root
    property var req: null
    property bool big: false
    property bool locked: false
    property real tipX: 0
    property real tipY: 0
    property real phase: 0
    signal clicked()

    readonly property bool ready: !locked && req && req.canComplete
    readonly property int bubble: big ? 62 : 48
    readonly property color ink: "#4a2e17"
    readonly property color paper: "#f6ead0"
    readonly property color fill: locked ? "#7f1d1d" : (ready ? "#fbbf24" : paper)
    readonly property real progress: req ? req.progress : 0

    width: bubble + 24
    height: bubble + 34
    x: tipX - width / 2
    y: tipY - height + 4
    z: hover.containsMouse ? 20 : (big ? 6 : 5)

    // balanço suave
    property real t: 0
    NumberAnimation on t {
        from: 0; to: Math.PI * 2
        duration: 2600
        loops: Animation.Infinite
        running: root.visible
    }

    Item {
        id: body
        width: root.bubble
        height: root.bubble + 12
        anchors.horizontalCenter: parent.horizontalCenter
        y: 6 + Math.sin(root.t + root.phase) * 3.5
        scale: hover.containsMouse ? 1.12 : 1
        transformOrigin: Item.Bottom
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutBack } }

        // brilho quando dá pra concluir
        Rectangle {
            anchors.centerIn: circle
            width: circle.width + 18
            height: width
            radius: width / 2
            color: "transparent"
            border.color: "#fde68a"
            border.width: 3
            visible: root.ready
            SequentialAnimation on opacity {
                loops: Animation.Infinite
                running: root.ready && root.visible
                NumberAnimation { from: 0.1; to: 0.9; duration: 800; easing.type: Easing.InOutSine }
                NumberAnimation { from: 0.9; to: 0.1; duration: 800; easing.type: Easing.InOutSine }
            }
            SequentialAnimation on scale {
                loops: Animation.Infinite
                running: root.ready && root.visible
                NumberAnimation { from: 0.92; to: 1.08; duration: 800; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.08; to: 0.92; duration: 800; easing.type: Easing.InOutSine }
            }
        }

        // rabinho do balão
        Rectangle {
            width: root.big ? 18 : 15
            height: width
            rotation: 45
            anchors.horizontalCenter: parent.horizontalCenter
            y: circle.height - height / 2 - 2
            color: root.fill
            border.color: root.ink
            border.width: 3
        }

        Rectangle {
            id: circle
            width: root.bubble
            height: width
            radius: width / 2
            color: root.fill
            border.color: root.ink
            border.width: 3

            // anel de progresso do ouro
            Canvas {
                id: ring
                anchors.fill: parent
                anchors.margins: 5
                visible: !root.locked && !root.ready
                property real p: root.progress
                onPChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    var r = width / 2 - 2.5
                    ctx.lineWidth = 4
                    ctx.lineCap = "round"
                    ctx.strokeStyle = "rgba(74,46,23,0.18)"
                    ctx.beginPath()
                    ctx.arc(width / 2, height / 2, r, 0, Math.PI * 2)
                    ctx.stroke()
                    if (p > 0) {
                        ctx.strokeStyle = "#d97706"
                        ctx.beginPath()
                        ctx.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, p))
                        ctx.stroke()
                    }
                }
            }

            Text {
                anchors.centerIn: parent
                text: root.locked ? "🔒" : (root.req ? root.req.icon : "")
                font.pixelSize: root.bubble * 0.46
            }
        }

    }

    // nome do pedido ao passar o mouse
    Rectangle {
        visible: hover.containsMouse
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.bottom
        anchors.topMargin: 6
        width: tipText.implicitWidth + 22
        height: 28
        radius: 14
        color: Theme.shade
        border.color: root.ready ? Theme.gold : Theme.borderHi
        Text {
            id: tipText
            anchors.centerIn: parent
            text: root.locked ? "O Lorde Cinzento ainda resiste"
                  : !root.req ? "" : root.req.title + (root.ready ? "  ·  dá pra concluir!" : "")
            color: root.ready ? Theme.gold : Theme.text
            font.pixelSize: 13
            font.bold: true
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        anchors.bottomMargin: 8
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
