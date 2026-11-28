import QtQuick
import QtQuick.Layouts
import "."

GameDialog {
    id: dlg
    title: "Configurações"
    width: 460

    component Toggle: Rectangle {
        id: tg
        property string label: ""
        property string hint: ""
        property bool checked: false
        signal toggled(bool on)
        width: parent ? parent.width : 300
        height: 64
        radius: Theme.radiusSm
        color: area.containsMouse ? Theme.surfaceHi : Theme.bgDeep
        border.color: Theme.border
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text { text: tg.label; color: Theme.text; font.pixelSize: 15; font.bold: true }
                // a fonte do Windows (Segoe UI) é mais larga: texto longo encolhe com "…"
                // em vez de empurrar a chave pra fora do card
                Text { Layout.fillWidth: true; text: tg.hint; color: Theme.textMute; font.pixelSize: 12; elide: Text.ElideRight }
            }
            Rectangle {
                implicitWidth: 46; implicitHeight: 26; radius: 13
                color: tg.checked ? Theme.xpGlow : Theme.border
                Behavior on color { ColorAnimation { duration: 150 } }
                Rectangle {
                    width: 20; height: 20; radius: 10
                    y: 3
                    x: tg.checked ? parent.width - width - 3 : 3
                    color: "white"
                    Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                }
            }
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: tg.toggled(!tg.checked)
        }
    }

    Toggle {
        label: "🔊  Sons"
        hint: "Plim ao completar e fanfarra no level up"
        checked: backend.soundEnabled
        onToggled: function (on) { backend.setSoundEnabled(on) }
    }

    Toggle {
        label: "🚀  Abrir ao ligar o PC"
        hint: "Abre sozinho quando você entra no Windows"
        checked: backend.autostartEnabled
        onToggled: function (on) { backend.setAutostartEnabled(on) }
    }

    // bot do Telegram: marcar missões pelo celular
    Rectangle {
        id: tgCard
        width: parent.width
        radius: Theme.radiusSm
        color: Theme.bgDeep
        border.color: Theme.border
        implicitHeight: tgCol.implicitHeight + 28
        height: implicitHeight
        readonly property string st: backend.telegramState
        readonly property bool needsToken: st === "off" || st === "error"

        Column {
            id: tgCol
            x: 16; y: 14
            width: parent.width - 32
            spacing: 10

            RowLayout {
                width: parent.width
                spacing: 10
                Text {
                    text: "📱  Bot do Telegram"
                    color: Theme.text; font.pixelSize: 15; font.bold: true
                    Layout.fillWidth: true
                }
                Rectangle {
                    visible: !tgCard.needsToken
                    implicitWidth: stLabel.implicitWidth + 18
                    implicitHeight: 22
                    radius: 11
                    color: tgCard.st === "on" ? Qt.rgba(0.59, 0.79, 0.42, 0.16) : Theme.surfaceHi
                    border.color: tgCard.st === "on" ? Theme.success : Theme.borderHi
                    Text {
                        id: stLabel
                        anchors.centerIn: parent
                        text: tgCard.st === "on" ? "● Ligado"
                              : tgCard.st === "waiting" ? "Falta o /start"
                              : tgCard.st === "offline" ? "Sem conexão"
                              : tgCard.st === "checking" ? "Conferindo…" : "Ligando…"
                        color: tgCard.st === "on" ? Theme.success : Theme.textDim
                        font.pixelSize: 11; font.bold: true
                    }
                }
            }

            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.textMute
                font.pixelSize: 12
                lineHeight: 1.15
                text: tgCard.needsToken
                      ? "Marque missões pelo celular. Crie o bot no @BotFather do Telegram, copie o código que ele mandar e cole aqui."
                      : tgCard.st === "checking" ? "Conferindo o código com o Telegram…"
                      : tgCard.st === "waiting" ? "Quase lá! Abra @" + backend.telegramBot + " no celular e mande /start. O bot fica preso ao seu chat e ignora qualquer outra pessoa."
                      : tgCard.st === "on" ? "Funcionando pelo @" + backend.telegramBot + ". Enquanto o Level UP está aberto, ele responde na hora. Com o PC desligado, as mensagens esperam até 24 horas."
                      : tgCard.st === "offline" ? backend.telegramDetail
                      : "Ligando o bot @" + backend.telegramBot + "…"
            }

            RowLayout {
                visible: tgCard.needsToken
                width: parent.width
                spacing: 8
                GameField {
                    id: tokenField
                    Layout.fillWidth: true
                    echoMode: TextInput.Password
                    placeholderText: "Cole aqui o código do bot"
                    onAccepted: backend.connectTelegram(text)
                }
                GameButton {
                    text: "Conectar"
                    enabled: tokenField.text.trim().length > 0
                    onClicked: backend.connectTelegram(tokenField.text)
                }
            }

            Text {
                visible: tgCard.st === "error" && backend.telegramDetail !== ""
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.danger
                font.pixelSize: 12
                text: backend.telegramDetail
            }

            GameButton {
                visible: !tgCard.needsToken && tgCard.st !== "checking"
                primary: false
                danger: true
                text: "Desconectar"
                onClicked: { tokenField.text = ""; backend.disconnectTelegram() }
            }
        }
    }

    // relatório pro Claude (v1.21.0): o retrato do jogo pra pedir missões novas
    Rectangle {
        id: reportCard
        objectName: "reportCard"
        width: parent.width
        radius: Theme.radiusSm
        color: Theme.bgDeep
        border.color: Theme.border
        implicitHeight: reportCol.implicitHeight + 28
        height: implicitHeight

        Column {
            id: reportCol
            x: 16; y: 14
            width: parent.width - 32
            spacing: 10

            Text {
                text: "🧭  Relatório pro Claude"
                color: Theme.text; font.pixelSize: 15; font.bold: true
            }

            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.textMute
                font.pixelSize: 12
                lineHeight: 1.15
                text: "Um arquivo com o seu progresso das últimas 4 semanas. Anexe no chat com o Claude quando quiser sugestões de missões pra uma rotina nova. Ele se atualiza sozinho ao abrir o app, na virada do dia e ao fechar."
            }

            Rectangle {
                width: parent.width
                implicitHeight: pathText.implicitHeight + 14
                height: implicitHeight
                radius: 6
                color: Theme.surface
                border.color: Theme.border
                TextEdit {
                    id: pathText
                    objectName: "reportPathText"
                    x: 10; y: 7
                    width: parent.width - 20
                    text: backend.reportPath
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.WrapAnywhere
                    color: Theme.textDim
                    selectionColor: Theme.borderHi
                    selectedTextColor: Theme.text
                    font.family: Theme.fontMono
                    font.pixelSize: 12
                }
            }

            Text {
                objectName: "reportStatus"
                width: parent.width
                wrapMode: Text.WordWrap
                font.pixelSize: 12
                color: backend.reportError !== "" ? Theme.danger : Theme.textMute
                text: backend.reportError !== "" ? backend.reportError
                      : backend.reportUpdated !== "" ? "Atualizado " + backend.reportUpdated
                      : "Ainda não foi gerado"
            }

            Row {
                spacing: 8
                GameButton {
                    objectName: "reportOpenButton"
                    text: "Abrir pasta"
                    onClicked: backend.openReportFolder()
                }
                GameButton {
                    objectName: "reportUpdateButton"
                    primary: false
                    text: "Atualizar agora"
                    onClicked: backend.updateReport()
                }
            }
        }
    }

    // zona de perigo: separada do resto, no fim
    Rectangle {
        width: parent.width
        radius: Theme.radiusSm
        color: Theme.bgDeep
        border.color: Theme.danger
        implicitHeight: dangerRow.implicitHeight + 28
        height: implicitHeight
        RowLayout {
            id: dangerRow
            x: 16; y: 14
            width: parent.width - 32
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text { text: "⚠️  Zona de perigo"; color: Theme.danger; font.pixelSize: 15; font.bold: true }
                Text {
                    text: "Volta o app pro estado da instalação. Faz um backup antes."
                    color: Theme.textMute; font.pixelSize: 12
                    wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
            GameButton {
                objectName: "resetOpenButton"
                primary: false
                danger: true
                text: "Resetar progresso"
                onClicked: { dlg.close(); resetDialog.start() }
            }
        }
    }

    ResetDialog { id: resetDialog; objectName: "resetDialog" }

    RowLayout {
        width: parent.width
        Text {
            text: "Level Up v" + backend.appVersion
            color: Theme.textMute
            font.pixelSize: 12
            Layout.alignment: Qt.AlignVCenter
        }
        Item { Layout.fillWidth: true }
        GameButton { text: "Fechar"; onClicked: dlg.close() }
    }
}
