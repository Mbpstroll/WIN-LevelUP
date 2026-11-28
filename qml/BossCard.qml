import QtQuick
import QtQuick.Layouts
import "."

// Chefe da semana no topo das missões
Rectangle {
    id: card
    property var boss: backend.boss
    signal bestiaryRequested(string key)
    readonly property bool has: boss && boss.id !== undefined
    readonly property bool defeated: has && boss.defeated
    readonly property color accent: has ? (Theme.difficultyColors[boss.category] || Theme.xp) : Theme.xp
    readonly property real hpRatio: has && boss.maxHp > 0 ? boss.hp / boss.maxHp : 0
    // janela estreita: some o rótulo "CHEFE DA SEMANA" e o tempo encurta, pro lado direito caber
    readonly property bool compact: width < 760

    visible: has
    implicitHeight: 116
    radius: Theme.radius
    color: Theme.surface
    border.color: bossMouse.containsMouse ? "#a8804c" : "#7a5a33"
    border.width: 2
    clip: true

    // contador até a virada da semana (segunda, 00h)
    property string timeLeft: ""
    function updateTimeLeft() {
        var now = new Date()
        var next = new Date(now.getFullYear(), now.getMonth(), now.getDate())
        var daysToMonday = (8 - now.getDay()) % 7
        if (daysToMonday === 0) daysToMonday = 7
        next.setDate(next.getDate() + daysToMonday)
        var mins = Math.max(0, Math.floor((next - now) / 60000))
        var d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60
        timeLeft = d > 0 ? d + "d " + h + "h" : (h > 0 ? h + "h " + m + "min" : m + "min")
    }
    Timer {
        interval: 30000
        running: card.visible
        repeat: true
        triggeredOnStart: true
        onTriggered: card.updateTimeLeft()
    }

    function hit(amount) {
        dmgText.text = "-" + amount
        hitAnim.restart()
    }

    // brilho de fundo da categoria
    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.22) }
            GradientStop { position: 0.55; color: "transparent" }
        }
    }

    // flash vermelho no golpe
    Rectangle {
        id: flash
        anchors.fill: parent
        radius: parent.radius
        color: Theme.danger
        opacity: 0
    }

    Item {
        id: body
        anchors.fill: parent

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 22
            spacing: 18

            // retrato do chefe
            Item {
                implicitWidth: 80; implicitHeight: 80
                Rectangle {
                    anchors.centerIn: parent
                    width: 80; height: 80; radius: 40
                    color: "transparent"
                    border.color: card.accent
                    border.width: 2
                    opacity: card.defeated ? 0.2 : 0.4
                    SequentialAnimation on scale {
                        loops: Animation.Infinite
                        running: card.visible && !card.defeated
                        NumberAnimation { from: 1; to: 1.08; duration: 1100; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 1.08; to: 1; duration: 1100; easing.type: Easing.InOutSine }
                    }
                }
                Rectangle {
                    id: portrait
                    anchors.centerIn: parent
                    width: 68; height: 68; radius: 34
                    color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.18)
                    border.color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.7)
                    border.width: 2
                    Text {
                        anchors.centerIn: parent
                        text: card.has ? card.boss.icon : ""
                        font.pixelSize: 36
                        opacity: card.defeated ? 0.35 : 1
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: card.defeated
                        text: "✕"
                        color: Theme.danger
                        font.pixelSize: 54
                        font.bold: true
                        opacity: 0.85
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 6
                // selos: o que não couber some no fim, em vez de empurrar o dano pra fora do card
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    clip: true
                    spacing: 8
                    // rótulo que vira "ver no Bestiário" ao passar o mouse (mesmo lugar, não empurra nada)
                    Item {
                        visible: !card.compact
                        implicitWidth: Math.max(titleTxt.implicitWidth, hintTxt.implicitWidth)
                        implicitHeight: titleTxt.implicitHeight
                        Text {
                            id: titleTxt
                            text: "CHEFE DA SEMANA"
                            color: Theme.textMute
                            font.pixelSize: 11
                            font.bold: true
                            font.letterSpacing: 2
                            opacity: bossMouse.containsMouse ? 0 : 1
                            Behavior on opacity { NumberAnimation { duration: 140 } }
                        }
                        Text {
                            id: hintTxt
                            objectName: "bossBestiaryHint"
                            text: "📕 VER NO BESTIÁRIO"
                            color: Theme.textDim
                            font.pixelSize: 11
                            font.bold: true
                            font.letterSpacing: 2
                            opacity: bossMouse.containsMouse ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 140 } }
                        }
                    }
                    Rectangle {
                        // selo que não cabe inteiro some (em vez de aparecer cortado)
                        opacity: x + width <= parent.width + 0.5 ? 1 : 0
                        implicitWidth: catLabel.implicitWidth + 14
                        implicitHeight: 18
                        radius: 9
                        color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.16)
                        Text {
                            id: catLabel
                            anchors.centerIn: parent
                            text: card.has ? card.boss.categoryLabel : ""
                            color: card.accent
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }
                    Rectangle {
                        // selo que não cabe inteiro some (em vez de aparecer cortado)
                        opacity: x + width <= parent.width + 0.5 ? 1 : 0
                        visible: card.has && (card.boss.captain || card.boss.isLord)
                        implicitWidth: capLabel.implicitWidth + 14
                        implicitHeight: 18
                        radius: 9
                        color: "#3b0a0a"
                        border.color: "#7f1d1d"
                        Text {
                            id: capLabel
                            anchors.centerIn: parent
                            text: card.has && card.boss.isLord ? "🦹 O PRÓPRIO LORDE" : "Capitão do Lorde"
                            color: "#fca5a5"
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }
                    Rectangle {
                        // selo que não cabe inteiro some (em vez de aparecer cortado)
                        opacity: x + width <= parent.width + 0.5 ? 1 : 0
                        visible: card.has && card.boss.attempt > 1
                        implicitWidth: attemptLabel.implicitWidth + 14
                        implicitHeight: 18
                        radius: 9
                        color: Qt.rgba(0.94, 0.52, 0.4, 0.15)
                        Text {
                            id: attemptLabel
                            anchors.centerIn: parent
                            text: card.has ? "Semana " + card.boss.attempt + " de batalha" : ""
                            color: Theme.danger
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: card.has ? card.boss.name : ""
                    color: card.defeated ? Theme.textDim : Theme.text
                    font.pixelSize: 21
                    font.bold: true
                    elide: Text.ElideRight
                }
                // barra de vida
                Item {
                    Layout.fillWidth: true
                    Layout.maximumWidth: 520
                    implicitHeight: 22
                    Rectangle {
                        anchors.fill: parent
                        radius: 11
                        color: Theme.bgDeep
                        border.color: Theme.border
                    }
                    Rectangle {
                        id: hpFill
                        height: parent.height
                        radius: 11
                        width: Math.max(card.hpRatio > 0 ? 22 : 0, parent.width * card.hpRatio)
                        Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            // vermelho sangue; com pouca vida a ponta fica mais viva
                            // (texto branco passa no AA em toda a barra: 5.0 a 11)
                            GradientStop { position: 0.0; color: "#7a1010" }
                            GradientStop { position: 1.0; color: card.hpRatio > 0.3 ? "#c62828" : "#d32f2f" }
                        }
                        Rectangle {
                            x: 4; y: 3
                            width: Math.max(0, parent.width - 8); height: 5
                            radius: 3
                            color: Qt.rgba(1, 1, 1, 0.16)
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: card.has ? (card.defeated ? "DERROTADO" : card.boss.hp + " / " + card.boss.maxHp + " HP") : ""
                        objectName: "bossHpText"
                        color: "white"
                        font.pixelSize: 13
                        font.bold: true
                        style: Text.Outline
                        styleColor: Qt.rgba(0, 0, 0, 0.6)
                    }
                }
            }

            ColumnLayout {
                spacing: 2
                Layout.alignment: Qt.AlignVCenter
                Text {
                    objectName: "bossDamageLabel"
                    Layout.alignment: Qt.AlignRight
                    text: card.defeated ? "VITÓRIA" : "DANO CAUSADO"
                    color: card.defeated ? Theme.success : Theme.textMute
                    font.pixelSize: 11
                    font.bold: true
                    font.letterSpacing: 1.5
                }
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: card.defeated ? "🏆" : (card.has ? card.boss.damage : 0)
                    color: Theme.text
                    font.pixelSize: 30
                    font.bold: true
                }
                Text {
                    objectName: "bossTimeLeft"
                    Layout.alignment: Qt.AlignRight
                    text: "⏳ " + (card.compact ? "" : (card.defeated ? "novo chefe em " : "fim do combate em ")) + card.timeLeft
                    color: Theme.textMute
                    font.pixelSize: 14
                }
            }
        }
    }

    // número de dano subindo
    Text {
        id: dmgText
        x: 92
        y: 20
        color: Theme.danger
        font.pixelSize: 26
        font.bold: true
        style: Text.Outline
        styleColor: "#3b0a0a"
        opacity: 0
    }

    // moldura de bronze com rebites, tipo cartaz pregado
    Rectangle {
        anchors.fill: parent
        anchors.margins: 6
        radius: card.radius - 5
        color: "transparent"
        border.color: card.defeated ? Qt.rgba(0.59, 0.79, 0.42, 0.45) : Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.45)
        border.width: 1
    }
    Repeater {
        model: 4
        delegate: Rectangle {
            required property int index
            width: 9
            height: 9
            radius: 4.5
            x: index % 2 === 0 ? 10 : card.width - width - 10
            y: index < 2 ? 10 : card.height - height - 10
            border.color: "#3d2a14"
            border.width: 1
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#e0b878" }
                GradientStop { position: 1.0; color: "#7a5a33" }
            }
        }
    }

    SequentialAnimation {
        id: hitAnim
        ParallelAnimation {
            SequentialAnimation {
                NumberAnimation { target: body; property: "x"; to: -7; duration: 45 }
                NumberAnimation { target: body; property: "x"; to: 7; duration: 70 }
                NumberAnimation { target: body; property: "x"; to: -4; duration: 60 }
                NumberAnimation { target: body; property: "x"; to: 0; duration: 60 }
            }
            SequentialAnimation {
                NumberAnimation { target: flash; property: "opacity"; to: 0.22; duration: 60 }
                NumberAnimation { target: flash; property: "opacity"; to: 0; duration: 300 }
            }
            SequentialAnimation {
                NumberAnimation { target: portrait; property: "scale"; to: 0.88; duration: 70 }
                NumberAnimation { target: portrait; property: "scale"; to: 1; duration: 260; easing.type: Easing.OutBack }
            }
            SequentialAnimation {
                PropertyAction { target: dmgText; property: "y"; value: 30 }
                NumberAnimation { target: dmgText; property: "opacity"; to: 1; duration: 80 }
                NumberAnimation { target: dmgText; property: "y"; to: 0; duration: 700; easing.type: Easing.OutCubic }
                NumberAnimation { target: dmgText; property: "opacity"; to: 0; duration: 300 }
            }
        }
    }

    // clicar no card abre o Bestiário já na ficha deste chefe
    MouseArea {
        id: bossMouse
        objectName: "bossCardMouse"
        anchors.fill: parent
        hoverEnabled: true
        enabled: card.has
        cursorShape: Qt.PointingHandCursor
        onClicked: card.bestiaryRequested(card.boss.key || "")
    }
}
