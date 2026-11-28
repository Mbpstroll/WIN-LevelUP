import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    signal archiveRequested(string start)

    component Card: Rectangle {
        default property alias inner: cardBody.data
        property string heading: ""
        property string hint: ""
        radius: Theme.radius
        color: Theme.surface
        border.color: Theme.border
        Text {
            id: cardTitle
            x: 20; y: 18
            text: parent.heading
            color: Theme.textDim
            font.pixelSize: 12
            font.bold: true
            font.letterSpacing: 2
        }
        Text {
            anchors.right: parent.right
            anchors.rightMargin: 20
            y: 18
            text: parent.hint
            color: Theme.textMute
            font.pixelSize: 12
        }
        Item {
            id: cardBody
            anchors.fill: parent
            anchors.margins: 20
            anchors.topMargin: 48
        }
    }

    component Tile: Rectangle {
        property string label: ""
        property string value: ""
        property string sub: ""
        property color accent: Theme.text
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: Theme.radius
        color: Theme.surface
        border.color: Theme.border
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            spacing: 2
            Text { text: label; color: Theme.textMute; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.5 }
            Item { Layout.fillHeight: true }
            Text { text: value; color: accent; font.pixelSize: 30; font.bold: true }
            Text { text: sub; color: Theme.textMute; font.pixelSize: 12 }
        }
    }

    property int tab: 0   // 0 visão geral, 1 histórico

    component Tab: Rectangle {
        id: tabItem
        property string label: ""
        property int index: 0
        implicitWidth: tabText.implicitWidth + 28
        implicitHeight: 34
        radius: 17
        color: page.tab === index ? Theme.surfaceHi : (tabMouse.containsMouse ? Theme.surface : "transparent")
        border.color: page.tab === index ? Theme.borderHi : "transparent"
        Text {
            id: tabText
            anchors.centerIn: parent
            text: tabItem.label
            color: page.tab === tabItem.index ? Theme.text : Theme.textDim
            font.pixelSize: 13
            font.bold: page.tab === tabItem.index
        }
        MouseArea {
            id: tabMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: page.tab = tabItem.index
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 32
        anchors.rightMargin: 20
        spacing: 18

        RowLayout {
            Layout.fillWidth: true
            Layout.rightMargin: 12
            ColumnLayout {
                spacing: 4
                Text { text: "Evolução"; color: Theme.text; font.pixelSize: 30; font.bold: true }
                Text {
                    text: page.tab === 0 ? "Como seu personagem vem crescendo" : "Todo XP que você já conquistou"
                    color: Theme.textDim; font.pixelSize: 14
                }
            }
            Item { Layout.fillWidth: true }
            Rectangle {
                implicitWidth: tabsRow.implicitWidth + 8
                implicitHeight: 42
                radius: 21
                color: Theme.bgDeep
                border.color: Theme.border
                Row {
                    id: tabsRow
                    anchors.centerIn: parent
                    spacing: 4
                    Tab { label: "📊  Visão geral"; index: 0 }
                    Tab { label: "📖  Histórico"; index: 1 }
                }
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: page.tab

    Flickable {
        id: flick
        contentHeight: content.implicitHeight + 10
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: content
            width: flick.width - 12
            spacing: 18

            GridLayout {
                id: topRow
                objectName: "statsTopRow"
                readonly property bool wide: content.width >= 800
                Layout.fillWidth: true
                columns: wide ? 2 : 1
                rowSpacing: 18
                columnSpacing: 18

                Card {
                    heading: "ATRIBUTOS"
                    Layout.preferredWidth: topRow.wide ? 420 : -1
                    Layout.fillWidth: !topRow.wide
                    Layout.preferredHeight: 380
                    RadarChart {
                        anchors.fill: parent
                        skills: backend.skills
                        visible: page.visible
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: topRow.wide ? 380 : 300
                    columns: 2
                    rowSpacing: 18
                    columnSpacing: 18
                    Tile {
                        label: "XP ESTA SEMANA"
                        value: backend.stats.thisWeek || 0
                        sub: "melhor das últimas 12: " + (backend.stats.bestWeek || 0)
                        accent: Theme.gold
                    }
                    Tile {
                        label: "SEQUÊNCIA"
                        value: (backend.stats.streak || 0) + (backend.stats.streak === 1 ? " dia" : " dias")
                        sub: "dias seguidos com XP"
                        accent: Theme.xp
                    }
                    Tile {
                        label: "DIAS ATIVOS"
                        value: (backend.stats.activeDays30 || 0) + "/30"
                        sub: "nos últimos 30 dias"
                    }
                    Tile {
                        label: "XP TOTAL"
                        value: backend.profile.totalXp || 0
                        sub: (backend.profile.questsDone || 0) === 1 ? "1 missão concluída" : (backend.profile.questsDone || 0) + " missões concluídas"
                    }
                }
            }

            Card {
                heading: "DIAS ATIVOS"
                hint: "últimos 6 meses"
                Layout.fillWidth: true
                Layout.preferredHeight: heat.implicitHeight + 68
                Flickable {
                    anchors.fill: parent
                    contentWidth: heat.implicitWidth
                    clip: true
                    interactive: contentWidth > width
                    boundsBehavior: Flickable.StopAtBounds
                    contentX: Math.max(0, contentWidth - width)
                    Heatmap {
                        id: heat
                        width: implicitWidth
                        height: implicitHeight
                        fitWidth: parent.parent ? parent.parent.width : 0
                        weeks: backend.stats.heatmap || []
                        maxDay: backend.stats.maxDay || 0
                    }
                }
            }

            Card {
                heading: "RESUMOS SEMANAIS"
                hint: "clique numa semana pra rever"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(archiveList.contentHeight, 330) + 68
                ListView {
                    id: archiveList
                    anchors.fill: parent
                    clip: true
                    spacing: 6
                    model: backend.summaryArchive
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: Rectangle {
                        required property var modelData
                        width: archiveList.width - 10
                        height: 44
                        radius: Theme.radiusSm
                        color: rowMouse.containsMouse ? Theme.surfaceHi : Theme.bgDeep
                        border.color: Theme.border
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 14
                            spacing: 12
                            Text { text: "📋"; font.pixelSize: 15 }
                            Text { text: "Semana de " + modelData.label; color: Theme.text; font.pixelSize: 13; font.bold: true; Layout.fillWidth: true }
                            Text {
                                visible: modelData.hasBoss
                                text: modelData.bossIcon + (modelData.bossDefeated ? " ✓ vencido" : " ✕ sobreviveu")
                                color: modelData.bossDefeated ? Theme.success : Theme.textMute
                                font.pixelSize: 12
                            }
                            Text { text: modelData.xp + " XP"; color: Theme.xp; font.pixelSize: 13; font.bold: true; Layout.preferredWidth: 70; horizontalAlignment: Text.AlignRight }
                            Text { text: "›"; color: Theme.textDim; font.pixelSize: 18 }
                        }
                        MouseArea {
                            id: rowMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: page.archiveRequested(modelData.start)
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: archiveList.count === 0
                        text: "Os resumos aparecem aqui a partir da sua primeira semana completa."
                        color: Theme.textMute
                        font.pixelSize: 13
                    }
                }
            }

            Card {
                heading: "XP POR SEMANA"
                hint: "últimas 12 semanas"
                Layout.fillWidth: true
                Layout.preferredHeight: 250
                WeeklyBars {
                    anchors.fill: parent
                    weeks: backend.stats.weeks || []
                    maxValue: backend.stats.maxWeek || 0
                    visible: page.visible
                }
            }
        }
    }

            HistoryPage { embedded: true }
        }
    }
}
