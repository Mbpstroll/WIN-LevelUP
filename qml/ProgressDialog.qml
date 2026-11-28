import QtQuick
import QtQuick.Layouts
import "."

// Registro parcial de missões com progresso
GameDialog {
    id: dlg
    property var task: null
    readonly property int remaining: task ? task.target - task.progress : 0
    readonly property int amount: Math.min(remaining, parseInt(amountField.text) || 0)

    title: "Registrar progresso"
    width: 460
    bodySpacing: 14

    function openFor(t) {
        task = t
        amountField.text = ""
        open()
        amountField.forceActiveFocus()
    }

    function xpFor(n) {
        if (!task || task.target <= 0) return 0
        var oldP = task.progress, newP = Math.min(task.target, task.progress + n)
        return Math.floor(task.xp * newP / task.target) - Math.floor(task.xp * oldP / task.target)
    }

    function save() {
        if (amount <= 0) return
        backend.addProgress(task.id, amount)
        close()
    }

    Text {
        width: parent.width
        text: dlg.task ? dlg.task.title : ""
        color: Theme.text
        font.pixelSize: 16
        font.bold: true
        wrapMode: Text.WordWrap
    }

    ColumnLayout {
        width: parent.width
        spacing: 6
        XpBar {
            Layout.fillWidth: true
            barHeight: 12
            progress: dlg.task && dlg.task.target ? dlg.task.progress / dlg.task.target : 0
            colorA: Qt.darker(dlg.task ? dlg.task.skillColor : Theme.xp, 1.4)
            colorB: dlg.task ? dlg.task.skillColor : Theme.xp
        }
        Text {
            text: dlg.task ? dlg.task.progress + " de " + dlg.task.target + " " + dlg.task.unit
                             + "  ·  faltam " + dlg.remaining : ""
            color: Theme.textDim
            font.pixelSize: 13
        }
    }

    Label2 { text: dlg.task && dlg.task.unit ? "QUANTAS " + dlg.task.unit.toUpperCase() + " VOCÊ FEZ?" : "QUANTO VOCÊ FEZ?" }

    RowLayout {
        width: parent.width
        spacing: 8
        GameField {
            id: amountField
            Layout.preferredWidth: 110
            placeholderText: "0"
            inputMethodHints: Qt.ImhDigitsOnly
            validator: IntValidator { bottom: 1; top: 100000 }
            onAccepted: dlg.save()
        }
        Repeater {
            model: [1, 5, 10]
            delegate: ChoiceChip {
                required property int modelData
                Layout.fillWidth: true
                visible: modelData < dlg.remaining
                label: "+" + modelData
                onClicked: amountField.text = String((parseInt(amountField.text) || 0) + modelData)
            }
        }
        ChoiceChip {
            Layout.fillWidth: true
            label: "Tudo"
            accent: Theme.success
            selected: dlg.amount === dlg.remaining && dlg.remaining > 0
            onClicked: amountField.text = String(dlg.remaining)
        }
    }

    Text {
        width: parent.width
        text: dlg.amount > 0
              ? "+" + dlg.xpFor(dlg.amount) + " XP" + (dlg.amount >= dlg.remaining ? "  ·  missão concluída! 🎉" : "")
              : " "
        color: dlg.amount >= dlg.remaining ? Theme.success : Theme.xp
        font.pixelSize: 15
        font.bold: true
    }

    RowLayout {
        width: parent.width
        spacing: 10
        Item { Layout.fillWidth: true }
        GameButton { primary: false; text: "Cancelar"; onClicked: dlg.close() }
        GameButton {
            text: "Registrar"
            enabled: dlg.amount > 0
            opacity: enabled ? 1 : 0.4
            onClicked: dlg.save()
        }
    }
}
