import QtQuick
import QtQuick.Layouts
import "."

// Escolher o título que aparece embaixo do nome
GameDialog {
    id: dlg
    title: "Escolher título"
    width: 460
    bodySpacing: 10

    component Option: Rectangle {
        id: opt
        property string label: ""
        property string sub: ""
        property bool selected: false
        property bool diamond: false
        signal picked()
        width: parent ? parent.width : 300
        height: 54
        radius: Theme.radiusSm
        color: selected ? Qt.rgba(0.95, 0.76, 0.31, 0.12) : (m.containsMouse ? Theme.surfaceHi : Theme.bgDeep)
        border.color: selected ? Theme.gold : Theme.border
        border.width: selected ? 2 : 1
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text {
                    text: (opt.diamond ? "💎 " : "") + opt.label
                    color: opt.diamond ? "#c7d2fe" : Theme.text
                    font.pixelSize: 15
                    font.bold: true
                }
                Text { text: opt.sub; color: Theme.textMute; font.pixelSize: 11 }
            }
            Text { visible: opt.selected; text: "✓"; color: Theme.gold; font.pixelSize: 18; font.bold: true }
        }
        MouseArea {
            id: m
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: opt.picked()
        }
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        text: "Cada conquista libera um título no nível Ouro (as únicas, ao desbloquear). No Diamante, ele ganha brilho."
        color: Theme.textDim
        font.pixelSize: 13
    }

    Option {
        label: backend.profile.levelTitle || ""
        sub: "Título do seu nível"
        selected: (backend.profile.titleKey || "") === ""
        onPicked: backend.equipTitle("")
    }

    Repeater {
        model: backend.achievements ? backend.achievements.titles : []
        delegate: Option {
            required property var modelData
            label: modelData.title
            sub: "Conquista: " + modelData.from
            diamond: modelData.diamond
            selected: backend.profile.titleKey === modelData.key
            onPicked: backend.equipTitle(modelData.key)
        }
    }

    Text {
        visible: !backend.achievements || backend.achievements.titles.length === 0
        width: parent.width
        wrapMode: Text.WordWrap
        text: "Nenhum título liberado ainda. Leve uma conquista até o Ouro pra ganhar o primeiro."
        color: Theme.textMute
        font.pixelSize: 13
        font.italic: true
    }

    RowLayout {
        width: parent.width
        Item { Layout.fillWidth: true }
        GameButton { text: "Fechar"; onClicked: dlg.close() }
    }
}
