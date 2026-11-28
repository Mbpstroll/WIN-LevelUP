import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    signal titleRequested()
    readonly property var ach: backend.achievements

    Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: 32
        anchors.rightMargin: 20
        contentHeight: content.implicitHeight + 10
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: content
            width: flick.width - 12
            spacing: 18

            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    spacing: 4
                    Text { text: "Conquistas"; color: Theme.text; font.pixelSize: 30; font.bold: true }
                    Text {
                        text: page.ach ? page.ach.unlocked + " de " + page.ach.total + " desbloqueadas"
                                          + (page.ach.diamonds > 0 ? "  ·  " + page.ach.diamonds + " 💎" : "") : ""
                        color: Theme.textDim
                        font.pixelSize: 14
                    }
                }
                Item { Layout.fillWidth: true }
                // título equipado
                Rectangle {
                    implicitWidth: titleRow.implicitWidth + 32
                    implicitHeight: 60
                    radius: Theme.radius
                    color: Theme.surface
                    border.color: titleMouse.containsMouse ? Theme.gold : Qt.rgba(0.95, 0.76, 0.31, 0.4)
                    RowLayout {
                        id: titleRow
                        anchors.centerIn: parent
                        spacing: 12
                        Text { text: "🏅"; font.pixelSize: 24 }
                        ColumnLayout {
                            spacing: 0
                            Text { text: "SEU TÍTULO"; color: Theme.textMute; font.pixelSize: 10; font.bold: true; font.letterSpacing: 2 }
                            Text {
                                text: backend.profile.title || ""
                                color: backend.profile.titleDiamond ? "#c7d2fe" : Theme.gold
                                font.pixelSize: 17
                                font.bold: true
                            }
                        }
                        Text { text: "trocar ›"; color: Theme.textDim; font.pixelSize: 12 }
                    }
                    MouseArea {
                        id: titleMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.titleRequested()
                    }
                }
            }

            // barra geral
            Item {
                Layout.fillWidth: true
                implicitHeight: 10
                Rectangle { anchors.fill: parent; radius: 5; color: Theme.bgDeep; border.color: Theme.border }
                Rectangle {
                    height: parent.height; radius: 5
                    width: page.ach && page.ach.total ? parent.width * page.ach.unlocked / page.ach.total : 0
                    Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Theme.goldDeep }
                        GradientStop { position: 1.0; color: Theme.gold }
                    }
                }
            }

            Repeater {
                model: page.ach ? page.ach.categories : []
                delegate: ColumnLayout {
                    id: section
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.topMargin: 8
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Text { text: section.modelData.icon; font.pixelSize: 16 }
                        Text {
                            text: section.modelData.label.toUpperCase()
                            color: Theme.textDim
                            font.pixelSize: 12
                            font.bold: true
                            font.letterSpacing: 2
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: section.modelData.unlocked + "/" + section.modelData.total
                            color: section.modelData.unlocked === section.modelData.total ? Theme.success : Theme.textMute
                            font.pixelSize: 13
                            font.bold: true
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: Math.max(1, Math.floor(width / 270))
                        columnSpacing: 12
                        rowSpacing: 12
                        Repeater {
                            model: section.modelData.items
                            delegate: AchievementCard {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                a: modelData
                            }
                        }
                    }
                }
            }
        }
    }
}
