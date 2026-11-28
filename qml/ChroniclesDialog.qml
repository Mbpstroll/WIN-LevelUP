import QtQuick
import QtQuick.Layouts
import "."

// Crônicas da vila: tudo que já foi reconstruído
GameDialog {
    id: dlg
    readonly property var list: backend.village ? backend.village.chronicles : []
    title: "📖  Crônicas da vila"
    width: 580
    bodySpacing: 8
    paper: true

    Text {
        width: parent.width
        text: dlg.list.length === 0
              ? "Nenhum pedido concluído ainda. A primeira página da história é sua."
              : dlg.list.length + (dlg.list.length === 1 ? " pedido atendido" : " pedidos atendidos") + "  ·  do mais recente pro mais antigo"
        color: Theme.inkSoft
        font.pixelSize: 13
        font.italic: dlg.list.length === 0
        wrapMode: Text.WordWrap
        bottomPadding: 6
    }

    Repeater {
        model: dlg.list
        delegate: Rectangle {
            required property var modelData
            width: parent ? parent.width : 0
            implicitHeight: chronRow.implicitHeight + 22
            radius: Theme.radiusSm
            color: Theme.paperDeep
            border.color: modelData.kind === "side" ? Theme.paperLine : Qt.rgba(0.54, 0.26, 0.03, 0.55)
            RowLayout {
                id: chronRow
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                spacing: 14
                Text { text: modelData.icon; font.pixelSize: 20 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        Layout.fillWidth: true
                        text: (modelData.kind === "main" ? "Capítulo " + modelData.chapter + ": " : "") + modelData.title
                        color: Theme.ink; font.pixelSize: 14; font.bold: true
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: modelData.change !== "" ? modelData.change : "Pedido de " + modelData.giver + " atendido"
                        color: Theme.inkSoft; font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                }
                Text { text: modelData.completedAt; color: Theme.inkMute; font.pixelSize: 12 }
            }
        }
    }

    RowLayout {
        width: parent.width
        Item { Layout.fillWidth: true }
        GameButton { primary: false; paper: true; text: "Fechar"; onClicked: dlg.close() }
    }
}
