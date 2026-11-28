import QtQuick
import QtQuick.Layouts
import "."

GameDialog {
    id: dlg
    property int taskId: 0
    property int skillId: 0
    property var extras: []
    property string difficulty: "medium"
    property string recurrence: "daily"
    property int weekdays: 127          // bit 0 = segunda ... bit 6 = domingo
    readonly property var weekdayNames: ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
    property bool withProgress: false
    property bool confirmDelete: false

    title: taskId ? "Editar missão" : "Nova missão"
    width: 560
    bodySpacing: 14

    readonly property var diffInfo: {
        var list = backend.difficulties
        for (var i = 0; i < list.length; i++) if (list[i].key === difficulty) return list[i]
        return { xp: 0, extraXp: 0 }
    }

    function skillById(id) {
        var list = backend.skills
        for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]
        return null
    }

    function toggleExtra(id) {
        var copy = extras.slice()
        var i = copy.indexOf(id)
        if (i >= 0) copy.splice(i, 1); else copy.push(id)
        extras = copy
    }

    function setPrimary(id) {
        skillId = id
        extras = extras.filter(function (x) { return x !== id })
    }

    function reset() {
        titleField.text = ""
        difficulty = "medium"
        recurrence = "daily"
        weekdays = 127
        withProgress = false
        targetField.text = ""
        unitField.text = ""
        extras = []
        confirmDelete = false
    }

    function openNew(defaultSkill) {
        reset()
        taskId = 0
        skillId = defaultSkill || (backend.skills.length ? backend.skills[0].id : 0)
        open()
        titleField.forceActiveFocus()
    }

    function openEdit(t) {
        reset()
        taskId = t.id
        titleField.text = t.title
        skillId = t.skillId
        extras = t.extraSkillIds.slice()
        difficulty = t.difficulty
        recurrence = t.recurrence
        weekdays = t.weekdays || 127
        withProgress = t.target > 0
        targetField.text = t.target > 0 ? String(t.target) : ""
        unitField.text = t.unit
        open()
        titleField.forceActiveFocus()
    }

    readonly property int targetValue: withProgress ? (parseInt(targetField.text) || 0) : 0
    readonly property bool valid: titleField.text.trim().length > 0 && skillId !== 0
                                  && (!withProgress || targetValue > 0)
                                  && (recurrence !== "daily" || weekdays !== 0)

    function toggleDay(i) { weekdays = weekdays ^ (1 << i) }

    function save() {
        if (!valid) return
        var unit = withProgress ? unitField.text : ""
        var days = recurrence === "daily" ? weekdays : 127
        if (taskId) backend.updateTask(taskId, titleField.text, skillId, difficulty, recurrence, targetValue, unit, extras, days)
        else backend.addTask(titleField.text, skillId, difficulty, recurrence, targetValue, unit, extras, days)
        close()
    }

    Label2 { text: "O QUE VOCÊ VAI FAZER" }
    GameField {
        id: titleField
        width: parent.width
        placeholderText: "Ex: Treinar 45 minutos"
        onAccepted: dlg.save()
    }

    Label2 { text: "SKILL PRINCIPAL  ·  XP INTEIRO" }
    Flow {
        width: parent.width
        spacing: 8
        Repeater {
            model: backend.skills
            delegate: ChoiceChip {
                required property var modelData
                label: modelData.icon + "  " + modelData.name
                accent: modelData.color
                selected: dlg.skillId === modelData.id
                onClicked: dlg.setPrimary(modelData.id)
            }
        }
    }

    Label2 {
        text: "SKILLS EXTRAS  ·  METADE DO XP  ·  OPCIONAL"
        visible: backend.skills.length > 1
    }
    Flow {
        width: parent.width
        spacing: 8
        visible: backend.skills.length > 1
        Repeater {
            model: backend.skills.filter(function (s) { return s.id !== dlg.skillId })
            delegate: ChoiceChip {
                required property var modelData
                label: (dlg.extras.indexOf(modelData.id) >= 0 ? "✓  " : "+  ") + modelData.icon + "  " + modelData.name
                accent: modelData.color
                selected: dlg.extras.indexOf(modelData.id) >= 0
                onClicked: dlg.toggleExtra(modelData.id)
            }
        }
    }

    Label2 { text: "DIFICULDADE" }
    Row {
        width: parent.width
        spacing: 8
        Repeater {
            model: backend.difficulties
            delegate: ChoiceChip {
                required property var modelData
                width: (parent.width - 24) / 4
                label: modelData.label
                sublabel: "+" + modelData.xp + " XP"
                accent: Theme.difficultyColors[modelData.key]
                selected: dlg.difficulty === modelData.key
                onClicked: dlg.difficulty = modelData.key
            }
        }
    }

    RowLayout {
        width: parent.width
        spacing: 16
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 3
            spacing: 8
            Label2 { text: "FREQUÊNCIA" }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: backend.recurrences
                    delegate: ChoiceChip {
                        required property var modelData
                        Layout.fillWidth: true
                        label: modelData.label
                        selected: dlg.recurrence === modelData.key
                        onClicked: dlg.recurrence = modelData.key
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 2
            spacing: 8
            Label2 { text: "TIPO" }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                ChoiceChip {
                    Layout.fillWidth: true
                    label: "Simples"
                    selected: !dlg.withProgress
                    onClicked: dlg.withProgress = false
                }
                ChoiceChip {
                    Layout.fillWidth: true
                    label: "Com progresso"
                    selected: dlg.withProgress
                    onClicked: { dlg.withProgress = true; targetField.forceActiveFocus() }
                }
            }
        }
    }

    // Dias da semana em que a diária vale (todos marcados = todo dia)
    Label2 {
        text: "DIAS DA SEMANA"
        visible: dlg.recurrence === "daily"
    }
    Row {
        id: daysRow
        width: parent.width
        spacing: 6
        visible: dlg.recurrence === "daily"
        Repeater {
            model: 7
            delegate: ChoiceChip {
                required property int index
                objectName: "dia" + index
                width: (daysRow.width - 6 * 6) / 7
                label: dlg.weekdayNames[index]
                selected: (dlg.weekdays >> index) & 1
                onClicked: dlg.toggleDay(index)
            }
        }
    }
    Text {
        width: parent.width
        visible: dlg.recurrence === "daily" && dlg.weekdays !== 127
        wrapMode: Text.WordWrap
        color: dlg.weekdays === 0 ? Theme.gold : Theme.textMute
        font.pixelSize: 12
        text: dlg.weekdays === 0
              ? "Marque pelo menos um dia."
              : "Nos outros dias ela fica em \"Fora do dia\", e ainda dá pra fazer se precisar."
    }

    // Meta da missão com progresso
    RowLayout {
        width: parent.width
        spacing: 12
        visible: dlg.withProgress
        ColumnLayout {
            Layout.preferredWidth: 130
            spacing: 8
            Label2 { text: "META" }
            GameField {
                id: targetField
                Layout.fillWidth: true
                placeholderText: "30"
                inputMethodHints: Qt.ImhDigitsOnly
                validator: IntValidator { bottom: 1; top: 100000 }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 8
            Label2 { text: "UNIDADE" }
            GameField {
                id: unitField
                Layout.fillWidth: true
                placeholderText: "páginas, minutos, km..."
                onAccepted: dlg.save()
            }
        }
    }

    // Resumo do XP que a missão vai dar
    Rectangle {
        width: parent.width
        height: summary.implicitHeight + 20
        radius: Theme.radiusSm
        color: Theme.bgDeep
        border.color: Theme.border
        Text {
            id: summary
            anchors.fill: parent
            anchors.margins: 10
            wrapMode: Text.WordWrap
            textFormat: Text.StyledText
            color: Theme.textDim
            font.pixelSize: 13
            text: {
                var main = dlg.skillById(dlg.skillId)
                if (!main) return "Escolha uma skill principal."
                var parts = ["<b>" + main.icon + " " + main.name + " +" + dlg.diffInfo.xp + "</b>"]
                for (var i = 0; i < dlg.extras.length; i++) {
                    var s = dlg.skillById(dlg.extras[i])
                    if (s) parts.push(s.icon + " " + s.name + " +" + dlg.diffInfo.extraXp)
                }
                var line = parts.join("  ·  ") + "  ·  👑 Geral +" + dlg.diffInfo.xp
                if (dlg.withProgress && dlg.targetValue > 0)
                    line += "<br><font color='" + Theme.textMute + "'>XP dividido proporcionalmente ao longo de "
                            + dlg.targetValue + " " + (unitField.text || "unidades") + "</font>"
                return line
            }
        }
    }

    Item { width: 1; height: 2 }

    RowLayout {
        width: parent.width
        spacing: 10
        GameButton {
            visible: dlg.taskId !== 0
            primary: dlg.confirmDelete
            danger: true
            text: dlg.confirmDelete ? "Confirmar exclusão" : "Excluir"
            onClicked: {
                if (dlg.confirmDelete) { backend.deleteTask(dlg.taskId); dlg.close() }
                else dlg.confirmDelete = true
            }
        }
        Item { Layout.fillWidth: true }
        GameButton { primary: false; text: "Cancelar"; onClicked: dlg.close() }
        GameButton {
            text: "Salvar"
            enabled: dlg.valid
            opacity: enabled ? 1 : 0.4
            onClicked: dlg.save()
        }
    }
}
