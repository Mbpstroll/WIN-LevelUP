import QtQuick
import QtQuick.Layouts
import "."

Rectangle {
    id: root
    property int currentPage: 0
    signal pageRequested(int index)
    signal editNameRequested()
    signal settingsRequested()
    signal titleRequested()

    color: Theme.bgDeep
    width: 270

    // tábuas de madeira escura
    Image {
        anchors.fill: parent
        source: "../assets/textures/wood.png"
        fillMode: Image.Tile
        smooth: false
    }
    // sombra suave na borda, como uma prateleira encostada
    Rectangle {
        anchors.right: parent.right
        width: 18
        height: parent.height
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.35) }
        }
    }

    Rectangle {
        anchors.right: parent.right
        width: 1; height: parent.height
        color: Theme.border
    }

    // em janelas baixas tudo fica mais compacto pra caber
    readonly property bool compact: height < 720
    // versão Windows: abaixo de 600 (notebook com escala alta) aperta mais um pouco
    readonly property bool tiny: height < 600

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        anchors.topMargin: root.tiny ? 10 : (root.compact ? 14 : 18)
        anchors.bottomMargin: root.tiny ? 10 : (root.compact ? 12 : 18)
        spacing: root.tiny ? 8 : (root.compact ? 10 : 18)

        // Logo
        RowLayout {
            spacing: 10
            Text { text: "⚔️"; font.pixelSize: 22 }
            Text {
                text: "LEVEL UP"
                color: Theme.text
                font.pixelSize: 18
                font.bold: true
                font.letterSpacing: 3
            }
        }

        // Card do jogador
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: playerCol.implicitHeight + (root.tiny ? 20 : 32)
            radius: Theme.radius
            color: Theme.surface
            border.color: Theme.border

            gradient: Gradient {
                GradientStop { position: 0.0; color: "#2e2216" }
                GradientStop { position: 1.0; color: Theme.surface }
            }

            ColumnLayout {
                id: playerCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: root.tiny ? 10 : 16
                spacing: root.tiny ? 8 : 12

                RowLayout {
                    spacing: 12
                    // Emblema do nível
                    Item {
                        implicitWidth: 64; implicitHeight: root.tiny ? 58 : 64
                        Rectangle {
                            id: glow
                            anchors.centerIn: parent
                            width: 64; height: 64; radius: 32
                            color: "transparent"
                            border.color: Theme.gold
                            border.width: 2
                            opacity: 0.35
                            SequentialAnimation on scale {
                                loops: Animation.Infinite
                                NumberAnimation { from: 1; to: 1.12; duration: 1400; easing.type: Easing.InOutSine }
                                NumberAnimation { from: 1.12; to: 1; duration: 1400; easing.type: Easing.InOutSine }
                            }
                        }
                        Rectangle {
                            anchors.centerIn: parent
                            width: 56; height: 56; radius: 28
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Theme.gold }
                                GradientStop { position: 1.0; color: Theme.goldDeep }
                            }
                            Column {
                                anchors.centerIn: parent
                                spacing: -2
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: "NV"
                                    color: "#3b1d02"
                                    font.pixelSize: 9
                                    font.bold: true
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: backend.profile.level || 1
                                    color: "#1c0f00"
                                    font.pixelSize: 22
                                    font.bold: true
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            Layout.fillWidth: true
                            text: backend.profile.name || ""
                            color: Theme.text
                            font.pixelSize: 17
                            font.bold: true
                            elide: Text.ElideRight
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.editNameRequested()
                            }
                        }
                        Text {
                            id: titleText
                            Layout.fillWidth: true
                            text: (backend.profile.titleDiamond ? "💎 " : "") + (backend.profile.title || "")
                            color: Theme.gold
                            font.pixelSize: 12
                            font.bold: true
                            font.letterSpacing: 1
                            elide: Text.ElideRight
                            SequentialAnimation on color {
                                loops: Animation.Infinite
                                running: backend.profile.titleDiamond === true
                                ColorAnimation { to: "#c7d2fe"; duration: 900 }
                                ColorAnimation { to: "#a5f3fc"; duration: 900 }
                                ColorAnimation { to: "#f0abfc"; duration: 900 }
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.titleRequested()
                            }
                        }
                    }
                }

                XpBar {
                    Layout.fillWidth: true
                    barHeight: 12
                    progress: backend.profile.progress || 0
                    colorA: Theme.goldDeep
                    colorB: Theme.gold
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: (backend.profile.xpInto || 0) + " / " + (backend.profile.xpNeeded || 0) + " XP"
                        color: Theme.textDim
                        font.pixelSize: 12
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "🪙 " + Math.max(0, backend.village.balance || 0)
                        color: Theme.gold
                        font.pixelSize: 13
                        font.bold: true
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.pageRequested(1)
                        }
                    }
                }
            }
        }

        // Navegação
        ColumnLayout {
            Layout.fillWidth: true
            spacing: root.tiny ? 2 : 6

            Repeater {
                model: [
                    { icon: "📜", label: "Missões" },
                    { icon: "🏘️", label: "Vila" },
                    { icon: "🛡️", label: "Skills" },
                    { icon: "📊", label: "Evolução" },
                    { icon: "🏆", label: "Conquistas" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    readonly property bool active: root.currentPage === index
                    Layout.fillWidth: true
                    implicitHeight: root.tiny ? 34 : (root.compact ? 38 : 44)
                    radius: Theme.radiusSm
                    color: active ? Theme.surfaceHi : (navMouse.containsMouse ? Theme.surface : "transparent")
                    border.color: active ? Theme.borderHi : "transparent"
                    Behavior on color { ColorAnimation { duration: 120 } }

                    Rectangle {
                        visible: parent.active
                        width: 3; height: 20; radius: 2
                        anchors.left: parent.left
                        anchors.leftMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        color: Theme.xp
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 18
                        spacing: 12
                        Text { text: modelData.icon; font.pixelSize: 17 }
                        Text {
                            text: modelData.label
                            color: active ? Theme.text : Theme.textDim
                            font.pixelSize: 15
                            font.bold: active
                            Layout.fillWidth: true
                        }
                    }
                    Rectangle {
                        visible: index === 1 && (backend.village.readyCount || 0) > 0
                        anchors.right: parent.right
                        anchors.rightMargin: 14
                        anchors.verticalCenter: parent.verticalCenter
                        width: badgeText.implicitWidth + 14
                        height: 20
                        radius: 10
                        color: Theme.gold
                        Text {
                            id: badgeText
                            anchors.centerIn: parent
                            text: (backend.village.readyCount || 0) + " pronto" + ((backend.village.readyCount || 0) > 1 ? "s" : "")
                            color: "#3b1d02"
                            font.pixelSize: 10
                            font.bold: true
                        }
                        SequentialAnimation on scale {
                            loops: Animation.Infinite
                            running: parent.visible
                            NumberAnimation { from: 1; to: 1.1; duration: 700; easing.type: Easing.InOutSine }
                            NumberAnimation { from: 1.1; to: 1; duration: 700; easing.type: Easing.InOutSine }
                        }
                    }
                    MouseArea {
                        id: navMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.pageRequested(index)
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 40
            radius: Theme.radiusSm
            color: gearMouse.containsMouse ? Theme.surface : "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                spacing: 12
                Text { text: "⚙️"; font.pixelSize: 16 }
                Text { text: "Configurações"; color: Theme.textDim; font.pixelSize: 14; Layout.fillWidth: true }
            }
            MouseArea {
                id: gearMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.settingsRequested()
            }
        }

        // versão que está rodando, sempre visível, logo abaixo de Configurações
        Text {
            objectName: "versionLabel"
            Layout.leftMargin: 18
            Layout.topMargin: -4
            text: "Versão " + backend.appVersion
            color: Theme.textMute
            font.pixelSize: 12
        }

        // Resumo do dia
        Rectangle {
            objectName: "todayCard"
            Layout.fillWidth: true
            implicitHeight: root.tiny ? 58 : 74
            radius: Theme.radius
            color: Theme.surface
            border.color: Theme.border
            RowLayout {
                anchors.fill: parent
                anchors.margins: root.tiny ? 10 : 14
                ColumnLayout {
                    spacing: root.tiny ? 0 : 2
                    Text { text: "XP HOJE"; color: Theme.textMute; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                    Text { text: "+" + (backend.profile.todayXp || 0); color: Theme.xp; font.pixelSize: root.tiny ? 19 : 22; font.bold: true }
                }
                Item { Layout.fillWidth: true }
                ColumnLayout {
                    spacing: root.tiny ? 0 : 2
                    Text { Layout.alignment: Qt.AlignRight; text: "MISSÕES"; color: Theme.textMute; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                    Text { Layout.alignment: Qt.AlignRight; text: backend.profile.questsDone || 0; color: Theme.text; font.pixelSize: root.tiny ? 19 : 22; font.bold: true }
                }
            }
        }
    }
}
