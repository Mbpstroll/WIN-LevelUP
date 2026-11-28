import QtQuick
import QtQuick.Layouts
import "."

// Resetar o progresso: lista o que some, pede pra digitar RESETAR e mostra onde ficou o backup
GameDialog {
    id: dlg
    title: done ? "Progresso resetado" : "Resetar progresso"
    width: 480

    readonly property string word: "RESETAR"
    readonly property color dangerDeep: "#a8321a"   // fundo do botão final (branco por cima passa no AA)
    property bool done: false
    property string backupPath: ""
    property string errorText: ""

    function start() {
        done = false
        backupPath = ""
        errorText = ""
        confirmField.text = ""
        open()
        confirmField.forceActiveFocus()
    }

    component Item2: RowLayout {
        property string icon: ""
        property string label: ""
        width: parent ? parent.width : 300
        spacing: 10
        Text { text: icon; font.pixelSize: 14; Layout.alignment: Qt.AlignTop }
        Text {
            text: label
            color: Theme.textDim
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
    }

    // ---------- antes: o que some e o que fica ----------
    Column {
        visible: !dlg.done
        width: parent.width
        spacing: 16

        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.text
            font.pixelSize: 14
            lineHeight: 1.15
            text: "O Level UP volta pro jeito que estava na instalação, com as 5 skills e as 15 missões padrão."
        }

        Rectangle {
            width: parent.width
            radius: Theme.radiusSm
            color: Theme.bgDeep
            border.color: Theme.danger
            implicitHeight: goneCol.implicitHeight + 24
            height: implicitHeight
            Column {
                id: goneCol
                x: 14; y: 12
                width: parent.width - 28
                spacing: 6
                Text { text: "SOME"; color: Theme.danger; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                Item2 { icon: "⭐"; label: "XP, níveis e todo o histórico" }
                Item2 { icon: "🎯"; label: "Skills e missões que você criou ou editou" }
                Item2 { icon: "🏆"; label: "Conquistas e títulos" }
                Item2 { icon: "🪙"; label: "Ouro, pedidos da vila e a história (volta pro capítulo 1)" }
                Item2 { icon: "📕"; label: "Chefes, capangas, Bestiário e resumos semanais" }
            }
        }

        Rectangle {
            width: parent.width
            radius: Theme.radiusSm
            color: Theme.bgDeep
            border.color: Theme.border
            implicitHeight: keepCol.implicitHeight + 24
            height: implicitHeight
            Column {
                id: keepCol
                x: 14; y: 12
                width: parent.width - 28
                spacing: 6
                Text { text: "FICA"; color: Theme.success; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                Item2 { icon: "⚙️"; label: "Seu nome, o som e as seções minimizadas" }
                Item2 { icon: "📱"; label: "A conexão com o bot do Telegram" }
                Item2 { icon: "💾"; label: "Uma cópia de tudo, salva antes de apagar" }
            }
        }

        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.textDim
            font.pixelSize: 13
            textFormat: Text.StyledText
            text: "Pra confirmar, digite <b>" + dlg.word + "</b>:"
        }
        GameField {
            id: confirmField
            objectName: "resetConfirmField"
            width: parent.width
            placeholderText: dlg.word
            onAccepted: if (resetBtn.enabled) resetBtn.clicked()
        }
        Text {
            visible: dlg.errorText !== ""
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.danger
            font.pixelSize: 12
            text: dlg.errorText
        }

        RowLayout {
            width: parent.width
            spacing: 10
            Item { Layout.fillWidth: true }
            GameButton { text: "Cancelar"; primary: false; onClicked: dlg.close() }
            GameButton {
                id: resetBtn
                objectName: "resetConfirmButton"
                text: "Resetar tudo"
                accent: dlg.dangerDeep
                enabled: confirmField.text.trim().toUpperCase() === dlg.word
                opacity: enabled ? 1 : 0.45
                onClicked: {
                    var path = backend.resetProgress()
                    if (path === "!erro") {
                        dlg.errorText = "Não deu pra resetar. Nada foi apagado."
                        return
                    }
                    dlg.backupPath = path
                    dlg.done = true
                }
            }
        }
    }

    // ---------- depois: onde ficou o backup ----------
    Column {
        visible: dlg.done
        width: parent.width
        spacing: 14

        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.text
            font.pixelSize: 14
            lineHeight: 1.15
            text: "Pronto, Pedravale recomeçou do zero. Bom jogo!"
        }
        Text {
            visible: dlg.backupPath !== ""
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.textDim
            font.pixelSize: 13
            text: "Se precisar voltar atrás, a cópia de antes do reset ficou aqui:"
        }
        Rectangle {
            visible: dlg.backupPath !== ""
            width: parent.width
            radius: Theme.radiusSm
            color: Theme.bgDeep
            border.color: Theme.border
            implicitHeight: pathText.implicitHeight + 20
            height: implicitHeight
            TextEdit {
                id: pathText
                x: 12; y: 10
                width: parent.width - 24
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.WrapAnywhere
                color: Theme.textDim
                selectionColor: Theme.xpGlow
                font.pixelSize: 12
                font.family: Theme.fontMono
                text: dlg.backupPath
            }
        }
        RowLayout {
            width: parent.width
            Item { Layout.fillWidth: true }
            GameButton { objectName: "resetDoneButton"; text: "Fechar"; onClicked: dlg.close() }
        }
    }
}
