import QtQuick
import QtQuick.Controls.Basic
import "."

// Mapa de calor estilo GitHub: colunas = semanas, linhas = seg..dom
Item {
    id: root
    property var weeks: []
    property int maxDay: 0
    property real fitWidth: 0
    property int cell: fitWidth > 0 && weeks.length > 0
                       ? Math.max(12, Math.min(22, Math.floor((fitWidth - labelW) / weeks.length) - gap))
                       : 15
    property int gap: 4

    readonly property var levels: ["#30271c", "#1f4f52", "#2b6e70", "#46a0a3", "#8fdbdc"]
    readonly property int labelW: 30

    implicitWidth: labelW + weeks.length * (cell + gap)
    implicitHeight: 18 + 7 * (cell + gap) + 26

    function levelFor(xp) {
        if (xp <= 0 || maxDay <= 0) return 0
        var r = xp / maxDay
        if (r <= 0.25) return 1
        if (r <= 0.5) return 2
        if (r <= 0.75) return 3
        return 4
    }

    // meses no topo
    Repeater {
        model: root.weeks
        delegate: Text {
            required property var modelData
            required property int index
            x: root.labelW + index * (root.cell + root.gap)
            y: 0
            text: modelData.month
            color: Theme.textMute
            font.pixelSize: 11
        }
    }

    // dias da semana à esquerda
    Repeater {
        model: [{ r: 0, t: "Seg" }, { r: 2, t: "Qua" }, { r: 4, t: "Sex" }]
        delegate: Text {
            required property var modelData
            x: 0
            y: 18 + modelData.r * (root.cell + root.gap) + (root.cell - height) / 2
            text: modelData.t
            color: Theme.textMute
            font.pixelSize: 11
        }
    }

    Repeater {
        model: root.weeks
        delegate: Column {
            id: col
            required property var modelData
            required property int index
            x: root.labelW + index * (root.cell + root.gap)
            y: 18
            spacing: root.gap
            Repeater {
                model: col.modelData.days
                delegate: Rectangle {
                    id: sq
                    required property var modelData
                    width: root.cell; height: root.cell
                    radius: 3
                    color: modelData.future ? "transparent" : root.levels[root.levelFor(modelData.xp)]
                    border.color: modelData.future ? "#3b2f22" : (tip.containsMouse ? "white" : "transparent")
                    border.width: 1
                    MouseArea {
                        id: tip
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: !sq.modelData.future
                    }
                    ToolTip.visible: tip.containsMouse
                    ToolTip.delay: 150
                    ToolTip.text: modelData.date + "  ·  " + (modelData.xp > 0 ? modelData.xp + " XP" : "nada")
                }
            }
        }
    }

    // legenda
    Row {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        spacing: 4
        Text { text: "menos"; color: Theme.textMute; font.pixelSize: 11; anchors.verticalCenter: parent.verticalCenter }
        Repeater {
            model: root.levels
            delegate: Rectangle {
                required property string modelData
                width: 12; height: 12; radius: 3
                color: modelData
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        Text { text: "mais"; color: Theme.textMute; font.pixelSize: 11; anchors.verticalCenter: parent.verticalCenter }
    }
}
