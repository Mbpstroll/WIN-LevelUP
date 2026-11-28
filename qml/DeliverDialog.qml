import QtQuick
import QtQuick.Layouts
import "."

// Entregar ouro do cofre num pedido da vila
GameDialog {
    id: dlg
    property var req: null
    readonly property int balance: backend.village && backend.village.balance > 0 ? backend.village.balance : 0
    readonly property int maxGive: req ? Math.min(balance, req.remaining) : 0
    readonly property int amount: Math.max(0, Math.min(maxGive, parseInt(amountField.text) || 0))

    title: "Entregar ouro"
    paper: true
    width: 480
    bodySpacing: 14

    function openFor(r) {
        req = r
        amountField.text = String(Math.min(balance, r.remaining))
        open()
        amountField.forceActiveFocus()
        amountField.selectAll()
    }

    function save() {
        if (amount <= 0) return
        backend.deliverGold(req.id, amount)
        close()
    }

    RowLayout {
        width: parent.width
        spacing: 12
        Text { text: dlg.req ? dlg.req.icon : ""; font.pixelSize: 30 }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                Layout.fillWidth: true
                text: dlg.req ? dlg.req.title : ""
                color: Theme.ink; font.pixelSize: 16; font.bold: true
                elide: Text.ElideRight
            }
            Text {
                text: dlg.req ? "faltam " + dlg.req.remaining + " de " + dlg.req.cost + " 🪙" : ""
                color: Theme.inkSoft; font.pixelSize: 13
            }
        }
    }

    Rectangle {
        width: parent.width
        height: 52
        radius: Theme.radiusSm
        color: Theme.paperDeep
        border.color: Theme.paperLine
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            Text { text: "No cofre"; color: Theme.inkSoft; font.pixelSize: 14 }
            Item { Layout.fillWidth: true }
            Text { text: "🪙 " + dlg.balance; color: Theme.inkGold; font.pixelSize: 18; font.bold: true }
        }
    }

    Label2 { text: "QUANTO ENTREGAR"; paper: true }

    RowLayout {
        width: parent.width
        spacing: 8
        GameField {
            id: amountField
            paper: true
            Layout.preferredWidth: 110
            inputMethodHints: Qt.ImhDigitsOnly
            validator: IntValidator { bottom: 0; top: 1000000 }
            onAccepted: dlg.save()
        }
        ChoiceChip {
            Layout.fillWidth: true
            label: "Metade"
            paper: true
            onClicked: amountField.text = String(Math.max(1, Math.floor(dlg.maxGive / 2)))
        }
        ChoiceChip {
            Layout.fillWidth: true
            label: dlg.req && dlg.balance >= dlg.req.remaining ? "Tudo que falta" : "Tudo que tenho"
            accent: Theme.inkGold
            paper: true
            selected: dlg.amount === dlg.maxGive && dlg.maxGive > 0
            onClicked: amountField.text = String(dlg.maxGive)
        }
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        text: !dlg.req || dlg.amount <= 0 ? " "
              : dlg.amount >= dlg.req.remaining ? "Com isso o pedido fica completo! 🎉"
              : "Depois da entrega ainda vão faltar " + (dlg.req.remaining - dlg.amount) + " 🪙."
        color: dlg.req && dlg.amount >= dlg.req.remaining ? Theme.inkGold : Theme.inkSoft
        font.pixelSize: 14
        font.bold: dlg.req && dlg.amount >= dlg.req.remaining
    }

    RowLayout {
        width: parent.width
        spacing: 10
        Item { Layout.fillWidth: true }
        GameButton { primary: false; paper: true; text: "Cancelar"; onClicked: dlg.close() }
        GameButton {
            text: "Entregar 🪙 " + dlg.amount
            accent: Theme.goldDeep
            enabled: dlg.amount > 0
            opacity: enabled ? 1 : 0.4
            onClicked: dlg.save()
        }
    }
}
