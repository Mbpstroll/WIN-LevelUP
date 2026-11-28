import QtQuick
import QtQuick.Layouts
import "."

// XP por semana (últimas 12)
Item {
    id: root
    property var weeks: []
    property int maxValue: 0

    property real grow: 0
    NumberAnimation on grow { id: anim; from: 0; to: 1; duration: 650; easing.type: Easing.OutCubic }
    onVisibleChanged: if (visible) anim.restart()

    RowLayout {
        anchors.fill: parent
        spacing: 8
        Repeater {
            model: root.weeks
            delegate: Item {
                id: bar
                required property var modelData
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property real ratio: root.maxValue > 0 ? modelData.xp / root.maxValue : 0

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: fill.top
                    anchors.bottomMargin: 4
                    text: bar.modelData.xp > 0 ? bar.modelData.xp : ""
                    color: bar.modelData.current ? Theme.gold : Theme.textDim
                    font.pixelSize: 11
                    font.bold: bar.modelData.current
                }
                Rectangle {
                    id: fill
                    anchors.bottom: label.top
                    anchors.bottomMargin: 6
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(34, parent.width - 4)
                    height: Math.max(3, (parent.height - label.height - 26) * bar.ratio * root.grow)
                    radius: 5
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: bar.modelData.current ? Theme.gold : Theme.xp }
                        GradientStop { position: 1.0; color: bar.modelData.current ? Theme.goldDeep : Theme.xpGlow }
                    }
                    opacity: bar.modelData.xp > 0 ? 1 : 0.25
                }
                Text {
                    id: label
                    anchors.bottom: parent.bottom
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: bar.modelData.current ? "agora" : bar.modelData.label
                    color: bar.modelData.current ? Theme.gold : Theme.textMute
                    font.pixelSize: 10
                }
            }
        }
    }
}
