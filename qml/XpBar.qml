import QtQuick
import "."

// Barra de XP com preenchimento animado e brilho passando
Item {
    id: root
    property real progress: 0
    property color colorA: Theme.xpGlow
    property color colorB: Theme.xp
    property int barHeight: 10
    implicitHeight: barHeight

    property real shown: 0
    Behavior on shown { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
    onProgressChanged: shown = Math.max(0, Math.min(1, progress))
    Component.onCompleted: shown = Math.max(0, Math.min(1, progress))

    Rectangle {
        id: track
        anchors.fill: parent
        radius: height / 2
        color: Theme.bgDeep
        border.color: Theme.border
        border.width: 1
    }

    Item {
        id: fillClip
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Math.max(root.shown > 0 ? root.height : 0, parent.width * root.shown)
        clip: true

        Rectangle {
            width: root.width
            height: parent.height
            radius: height / 2
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: root.colorA }
                GradientStop { position: 1.0; color: root.colorB }
            }
        }

        // reflexo no topo
        Rectangle {
            x: 2; y: 1
            width: parent.width - 4
            height: Math.max(1, parent.height * 0.35)
            radius: height / 2
            color: Qt.rgba(1, 1, 1, 0.18)
        }

        // brilho que passa de tempos em tempos
        Rectangle {
            id: shine
            width: 40
            height: parent.height
            rotation: 0
            x: -width
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.35) }
                GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
            }
            SequentialAnimation on x {
                loops: Animation.Infinite
                running: root.visible && root.shown > 0.02
                PauseAnimation { duration: 2600 }
                NumberAnimation { from: -40; to: root.width + 40; duration: 1100; easing.type: Easing.InOutQuad }
            }
        }
    }
}
