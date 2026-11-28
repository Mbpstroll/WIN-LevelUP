import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    property bool embedded: false   // dentro da tela Evolução (sem título próprio)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: page.embedded ? 0 : 32
        spacing: 20

        ColumnLayout {
            visible: !page.embedded
            spacing: 4
            Text { text: "Histórico"; color: Theme.text; font.pixelSize: 30; font.bold: true }
            Text { text: "Todo XP que você já conquistou"; color: Theme.textDim; font.pixelSize: 14 }
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 8
            model: backend.history
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: Item {
                id: entry
                required property var modelData
                required property int index
                readonly property bool showDate: index === 0 || backend.history[index - 1].date !== modelData.date
                width: list.width - 12
                height: card.height + (showDate ? 36 : 0)

                Text {
                    visible: entry.showDate
                    y: entry.index === 0 ? 4 : 14
                    text: entry.modelData.date
                    color: Theme.textDim
                    font.pixelSize: 12
                    font.bold: true
                    font.letterSpacing: 2
                }

              Rectangle {
                id: card
                anchors.bottom: parent.bottom
                width: parent.width
                height: 54
                radius: Theme.radiusSm
                color: Theme.surface
                border.color: Theme.border

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 14
                    Text { text: modelData.skillIcon; font.pixelSize: 20 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            Layout.fillWidth: true
                            text: modelData.title
                            color: Theme.text
                            font.pixelSize: 14
                            font.bold: true
                            elide: Text.ElideRight
                        }
                        Text {
                            text: modelData.skillName + "  ·  " + modelData.time
                                  + (modelData.detail ? "  ·  " + modelData.detail : "")
                            color: Theme.textMute
                            font.pixelSize: 12
                        }
                    }
                    Text {
                        text: "+" + modelData.xp + " XP"
                        color: modelData.skillColor
                        font.pixelSize: 14
                        font.bold: true
                    }
                }
            }

            }
            ColumnLayout {
                anchors.centerIn: parent
                visible: list.count === 0
                spacing: 10
                Text { Layout.alignment: Qt.AlignHCenter; text: "📖"; font.pixelSize: 48 }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Sua jornada começa agora"
                    color: Theme.text; font.pixelSize: 18; font.bold: true
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Conclua uma missão e ela aparece aqui."
                    color: Theme.textDim; font.pixelSize: 14
                }
            }
        }
    }
}
