import QtQuick
import QtQuick.Layouts
import "."

GameDialog {
    id: dlg
    property int skillId: 0
    property string icon: "⭐"
    property string color: "#5f9fd1"
    property bool confirmDelete: false

    title: skillId ? "Editar skill" : "Nova skill"

    function openNew() {
        skillId = 0
        nameField.text = ""
        icon = Theme.skillIcons[backend.skills.length % Theme.skillIcons.length]
        color = Theme.skillPalette[(backend.skills.length * 3) % Theme.skillPalette.length]
        confirmDelete = false
        open()
        nameField.forceActiveFocus()
    }

    function openEdit(s) {
        skillId = s.id
        nameField.text = s.name
        icon = s.icon
        color = s.color
        confirmDelete = false
        open()
        nameField.forceActiveFocus()
    }

    function save() {
        if (!nameField.text.trim()) return
        if (skillId) backend.updateSkill(skillId, nameField.text, icon, color)
        else backend.addSkill(nameField.text, icon, color)
        close()
    }

    // prévia
    Rectangle {
        width: parent.width
        height: 72
        radius: Theme.radius
        color: Theme.bgDeep
        border.color: Qt.rgba(Qt.color(dlg.color).r, Qt.color(dlg.color).g, Qt.color(dlg.color).b, 0.5)
        RowLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 14
            Rectangle {
                implicitWidth: 46; implicitHeight: 46; radius: 12
                color: Qt.rgba(Qt.color(dlg.color).r, Qt.color(dlg.color).g, Qt.color(dlg.color).b, 0.2)
                Text { anchors.centerIn: parent; text: dlg.icon; font.pixelSize: 24 }
            }
            Text {
                Layout.fillWidth: true
                text: nameField.text || "Nome da skill"
                color: nameField.text ? Theme.text : Theme.textMute
                font.pixelSize: 18
                font.bold: true
                elide: Text.ElideRight
            }
        }
    }

    Label2 { text: "NOME" }
    GameField {
        id: nameField
        width: parent.width
        placeholderText: "Ex: Leitura, Culinária, Programação"
        onAccepted: dlg.save()
    }

    Label2 { text: "ÍCONE" }
    Grid {
        columns: 8
        spacing: 8
        Repeater {
            model: Theme.skillIcons
            delegate: Rectangle {
                required property string modelData
                width: 50; height: 42; radius: 10
                color: dlg.icon === modelData ? Theme.surfaceHi : Theme.bgDeep
                border.color: dlg.icon === modelData ? dlg.color : Theme.border
                border.width: dlg.icon === modelData ? 2 : 1
                Text { anchors.centerIn: parent; text: modelData; font.pixelSize: 20 }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dlg.icon = modelData
                }
            }
        }
    }

    Label2 { text: "COR" }
    Row {
        spacing: 10
        Repeater {
            model: Theme.skillPalette
            delegate: Rectangle {
                required property string modelData
                width: 32; height: 32; radius: 16
                color: modelData
                border.color: "white"
                border.width: dlg.color === modelData ? 3 : 0
                scale: dlg.color === modelData ? 1.1 : 1
                Behavior on scale { NumberAnimation { duration: 100 } }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dlg.color = modelData
                }
            }
        }
    }

    Item { width: 1; height: 4 }

    Text {
        visible: dlg.confirmDelete
        width: parent.width
        wrapMode: Text.WordWrap
        text: "As missões dessa skill também vão sumir. O XP já ganho continua no seu nível geral e no histórico."
        color: Theme.danger
        font.pixelSize: 13
    }

    RowLayout {
        width: parent.width
        spacing: 10
        GameButton {
            visible: dlg.skillId !== 0
            primary: dlg.confirmDelete
            danger: true
            text: dlg.confirmDelete ? "Confirmar exclusão" : "Excluir"
            onClicked: {
                if (dlg.confirmDelete) { backend.deleteSkill(dlg.skillId); dlg.close() }
                else dlg.confirmDelete = true
            }
        }
        Item { Layout.fillWidth: true }
        GameButton { primary: false; text: "Cancelar"; onClicked: dlg.close() }
        GameButton {
            text: "Salvar"
            enabled: nameField.text.trim().length > 0
            opacity: enabled ? 1 : 0.4
            onClicked: dlg.save()
        }
    }
}
