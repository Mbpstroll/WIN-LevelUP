import QtQuick

// Um vagalume: passeia devagar dentro da sua área e pisca de vez em quando.
// A área (zx, zy, zw, zh) está em pixels da imagem da vila; s é a escala do mapa.
Item {
    id: fly
    property real zx: 0
    property real zy: 0
    property real zw: 100
    property real zh: 100
    property real s: 1
    property bool running: true

    // posição em coordenadas da imagem
    property real ix: zx + Math.random() * zw
    property real iy: zy + Math.random() * zh
    property int moveTime: 4000

    readonly property real size: 4 + Math.random() * 2.5

    width: 1
    height: 1
    x: ix * s
    y: iy * s

    Behavior on ix { NumberAnimation { duration: fly.moveTime; easing.type: Easing.InOutSine } }
    Behavior on iy { NumberAnimation { duration: fly.moveTime; easing.type: Easing.InOutSine } }

    function wander() {
        moveTime = 3000 + Math.random() * 4000
        // passinhos curtos, sem sair da área
        var nx = ix + (Math.random() - 0.5) * 90
        var ny = iy + (Math.random() - 0.5) * 60
        ix = Math.max(zx, Math.min(zx + zw, nx))
        iy = Math.max(zy, Math.min(zy + zh, ny))
        moveTimer.interval = moveTime
    }

    Timer {
        id: moveTimer
        interval: 500 + Math.random() * 3000
        running: fly.running
        repeat: true
        onTriggered: fly.wander()
    }

    Item {
        id: glow
        anchors.centerIn: parent
        opacity: 0

        // halo em camadas
        Repeater {
            model: [[7, 0.08], [4.5, 0.16], [2.6, 0.35]]
            delegate: Rectangle {
                required property var modelData
                anchors.centerIn: parent
                width: fly.size * modelData[0]
                height: width
                radius: width / 2
                color: Qt.rgba(0.85, 1.0, 0.45, modelData[1])
            }
        }
        // miolo
        Rectangle {
            anchors.centerIn: parent
            width: fly.size
            height: width
            radius: width / 2
            color: "#f4ffb0"
        }

        SequentialAnimation on opacity {
            running: fly.running
            loops: Animation.Infinite
            PauseAnimation { duration: Math.random() * 3000 }
            NumberAnimation { to: 1; duration: 600 + Math.random() * 500; easing.type: Easing.InOutSine }
            PauseAnimation { duration: 400 + Math.random() * 1500 }
            NumberAnimation { to: 0.08; duration: 700 + Math.random() * 600; easing.type: Easing.InOutSine }
            PauseAnimation { duration: 300 + Math.random() * 1800 }
        }
    }
}
