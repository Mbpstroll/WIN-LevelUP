import QtQuick
import QtQuick.Layouts
import "."

// Raio-x da skill: quanto cada missão dela foi feita no período
GameDialog {
    id: dlg
    property var skill: null
    property int days: 30
    property var data: ({})
    readonly property var items: data && data.items ? data.items : []
    readonly property var info: data && data.skill ? data.skill : skill
    readonly property color accent: info ? info.color : Theme.xp
    signal editRequested(var skill)

    title: "📊  Raio-x da skill"
    width: 660
    bodySpacing: 14

    function openFor(s) {
        skill = s
        days = 30
        reload()
        open()
    }
    function reload() {
        if (skill) data = backend.skillXray(skill.id, days)
    }
    onDaysChanged: reload()

    Connections {
        target: backend
        function onDataChanged() { if (dlg.opened) dlg.reload() }
    }

    function progressText(it) {
        if (it.recurrence === "daily") return it.doneDays + "/" + it.possible
        if (it.recurrence === "weekly") return it.doneWeeks + "/" + it.possible
        return String(it.times)
    }
    function progressUnit(it) {
        if (it.recurrence === "daily") return "dias"
        if (it.recurrence === "weekly") return "semanas"
        return it.times === 1 ? "vez" : "vezes"
    }

    // cabeçalho
    RowLayout {
        width: parent.width
        spacing: 14
        Rectangle {
            implicitWidth: 54; implicitHeight: 54
            radius: 14
            color: Qt.rgba(dlg.accent.r, dlg.accent.g, dlg.accent.b, 0.18)
            border.color: Qt.rgba(dlg.accent.r, dlg.accent.g, dlg.accent.b, 0.5)
            Text { anchors.centerIn: parent; text: dlg.info ? dlg.info.icon : ""; font.pixelSize: 26 }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Text {
                Layout.fillWidth: true
                text: dlg.info ? dlg.info.name : ""
                color: Theme.text
                font.pixelSize: 20; font.bold: true
                elide: Text.ElideRight
            }
            Text {
                // com fill + "…", um texto largo (fonte do Windows mais larga) nunca empurra o Editar pra fora
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: dlg.info ? "Nível " + dlg.info.level + "  ·  " + (dlg.info.doneCount === 1 ? "1 missão concluída" : dlg.info.doneCount + " missões concluídas") + " no total" : ""
                color: Theme.textMute
                font.pixelSize: 12
            }
        }
        GameButton {
            primary: false
            text: "✎  Editar"
            onClicked: {
                var s = dlg.info
                dlg.close()
                dlg.editRequested(s)
            }
        }
    }

    // período
    RowLayout {
        width: parent.width
        spacing: 8
        Repeater {
            model: [7, 30, 90]
            delegate: ChoiceChip {
                required property int modelData
                label: modelData + " dias"
                accent: dlg.accent
                selected: dlg.days === modelData
                onClicked: dlg.days = modelData
            }
        }
        Item { Layout.fillWidth: true }
        Text {
            text: dlg.data && dlg.data.totalXp !== undefined
                  ? "+" + dlg.data.totalXp + " XP  ·  " + dlg.data.activeDays + " de " + dlg.days + " dias com registro"
                  : ""
            color: Theme.textDim
            font.pixelSize: 13
        }
    }

    // aviso das paradas
    Rectangle {
        width: parent.width
        visible: dlg.data && dlg.data.idleCount > 0 && dlg.items.length > 0
        implicitHeight: 40
        radius: Theme.radiusSm
        color: Qt.rgba(0.95, 0.76, 0.31, 0.08)
        border.color: Qt.rgba(0.95, 0.76, 0.31, 0.35)
        Text {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.leftMargin: 14
            text: dlg.data && dlg.data.idleCount === 1
                  ? "⏳  1 missão sem registro nesse período"
                  : "⏳  " + (dlg.data ? dlg.data.idleCount : 0) + " missões sem registro nesse período"
            color: Theme.gold
            font.pixelSize: 13
            font.bold: true
        }
    }

    // vazio
    Text {
        width: parent.width
        visible: dlg.items.length === 0
        text: "Essa skill ainda não tem missões. Crie uma missão ligada a ela pra começar a ver o raio-x."
        color: Theme.textMute
        font.pixelSize: 14
        wrapMode: Text.WordWrap
        topPadding: 10
        bottomPadding: 10
    }

    // uma linha por missão
    Repeater {
        model: dlg.items
        delegate: Rectangle {
            id: row
            required property var modelData
            width: parent ? parent.width : 0
            implicitHeight: rowCol.implicitHeight + 26
            radius: Theme.radiusSm
            color: Theme.bgDeep
            border.color: Theme.border
            opacity: modelData.idle ? 0.82 : 1

            ColumnLayout {
                id: rowCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        Layout.fillWidth: true
                        text: row.modelData.title
                        color: Theme.text
                        font.pixelSize: 15
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    // selos
                    Repeater {
                        model: [row.modelData.recurrenceLabel,
                                row.modelData.extra ? "extra · ½ XP" : "",
                                row.modelData.moved ? "mudou de skill" : ""].filter(function (x) { return x !== "" })
                        delegate: Rectangle {
                            required property string modelData
                            implicitWidth: tagText.implicitWidth + 16
                            implicitHeight: 22
                            radius: 11
                            color: "transparent"
                            border.color: Theme.border
                            Text {
                                id: tagText
                                anchors.centerIn: parent
                                text: parent.modelData
                                color: Theme.textMute
                                font.pixelSize: 11
                                font.bold: true
                            }
                        }
                    }
                    // feita em X de Y
                    Row {
                        spacing: 4
                        Text {
                            text: dlg.progressText(row.modelData)
                            color: row.modelData.idle ? Theme.textMute : dlg.accent
                            font.pixelSize: 18
                            font.bold: true
                        }
                        Text {
                            anchors.baseline: parent.children[0].baseline
                            text: dlg.progressUnit(row.modelData)
                            color: Theme.textMute
                            font.pixelSize: 12
                        }
                    }
                }

                // fatia do XP da skill
                Item {
                    Layout.fillWidth: true
                    implicitHeight: 8
                    Rectangle {
                        anchors.fill: parent
                        radius: 4
                        color: Theme.surfaceHi
                    }
                    Rectangle {
                        height: parent.height
                        radius: 4
                        width: row.modelData.xp > 0 ? Math.max(8, parent.width * row.modelData.share) : 0
                        color: dlg.accent
                        Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: row.modelData.idle
                          ? "Nada nos últimos " + dlg.days + " dias"
                          : "+" + row.modelData.xp + " XP  ·  " + Math.round(row.modelData.share * 100)
                            + "% do XP da skill  ·  última vez " + row.modelData.lastLabel
                            + (row.modelData.partialDays > 0
                               ? "  ·  " + row.modelData.partialDays + (row.modelData.partialDays === 1 ? " dia" : " dias") + " com parte da meta"
                               : "")
                    color: row.modelData.idle ? Theme.gold : Theme.textDim
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }
        }
    }

    RowLayout {
        width: parent.width
        Item { Layout.fillWidth: true }
        GameButton { primary: false; text: "Fechar"; onClicked: dlg.close() }
    }
}
