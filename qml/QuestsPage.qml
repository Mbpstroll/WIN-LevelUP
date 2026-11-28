import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    signal newTaskRequested()
    signal editTaskRequested(var task)
    signal progressRequested(var task)
    signal summaryRequested()
    signal bestiaryRequested(string key)
    function bossHit(n) { bossCard.hit(n) }
    function minionHit(n) { minionCard.hit(n) }

    property int skillFilter: 0   // 0 = todas

    function tasksFor(key) {
        var list = backend.tasks.filter(function (t) {
            if (!page.matches(t)) return false
            // diárias que não são do dia de hoje vão pra "Fora do dia"
            if (key === "offday") return t.recurrence === "daily" && !t.scheduledToday
            if (key === "daily") return t.recurrence === "daily" && t.scheduledToday
            return t.recurrence === key
        })
        // pendentes primeiro
        return list.sort(function (a, b) { return ((a.done ? 1 : 0) - (b.done ? 1 : 0)) || (a.id - b.id) })
    }

    function matches(t) {
        return page.skillFilter === 0 || t.skillId === page.skillFilter
               || t.extraSkillIds.indexOf(page.skillFilter) >= 0
    }

    readonly property var sections: [
        { key: "daily", label: "Diárias", hint: "resetam todo dia" },
        { key: "weekly", label: "Semanais", hint: "resetam toda segunda" },
        { key: "once", label: "Únicas", hint: "uma vez só" },
        { key: "offday", label: "Fora do dia", hint: "hoje não é dia delas, mas dá pra fazer" }
    ]

    // "Fora do dia" começa minimizada; as outras começam abertas
    function isCollapsed(key) {
        var keys = backend.collapsedSections
        return key === "offday" ? keys.indexOf("offday:open") < 0 : keys.indexOf(key) >= 0
    }
    function toggleSection(key, collapsed) {
        if (key === "offday") backend.setSectionCollapsed("offday:open", collapsed)
        else backend.setSectionCollapsed(key, !collapsed)
    }

    function todayLabel() {
        var d = new Date()
        var dias = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]
        var meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
        return dias[d.getDay()] + ", " + d.getDate() + " de " + meses[d.getMonth()]
    }

    // versão Windows: em janela baixa (notebook com escala alta) as margens apertam
    readonly property bool tiny: height < 560

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: page.tiny ? 20 : 32
        spacing: page.tiny ? 12 : 20

        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                spacing: 4
                Text { text: "Missões"; color: Theme.text; font.pixelSize: 30; font.bold: true }
                Text { text: page.todayLabel(); color: Theme.textDim; font.pixelSize: 14 }
            }
            Item { Layout.fillWidth: true }
            GameButton {
                primary: false
                text: "📋  Resumo da semana"
                visible: !backend.weeklySummary.empty
                onClicked: page.summaryRequested()
            }
            GameButton {
                text: "+  Nova missão"
                onClicked: page.newTaskRequested()
            }
        }

        BossCard {
            id: bossCard
            objectName: "bossCard"
            Layout.fillWidth: true
            onBestiaryRequested: function (key) { page.bestiaryRequested(key) }
        }

        // capanga do dia, colado no chefe (some no fim de semana)
        MinionCard {
            id: minionCard
            objectName: "minionCard"
            Layout.fillWidth: true
            Layout.topMargin: visible ? (page.tiny ? -4 : -10) : 0
            onBestiaryRequested: function (key) { page.bestiaryRequested(key) }
        }

        // Filtro por skill
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: [{ id: 0, name: "Todas", icon: "✨", color: Theme.xp }].concat(backend.skills)
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool active: page.skillFilter === modelData.id
                    implicitWidth: chipRow.implicitWidth + 24
                    implicitHeight: 32
                    radius: 16
                    color: active ? Qt.rgba(Qt.color(modelData.color).r, Qt.color(modelData.color).g, Qt.color(modelData.color).b, 0.18)
                                  : (chipMouse.containsMouse ? Theme.surfaceHi : Theme.surface)
                    border.color: active ? modelData.color : Theme.border
                    Row {
                        id: chipRow
                        anchors.centerIn: parent
                        spacing: 6
                        Text { text: modelData.icon; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                        Text {
                            text: modelData.name
                            color: active ? Theme.text : Theme.textDim
                            font.pixelSize: 13
                            font.bold: active
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                    MouseArea {
                        id: chipMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.skillFilter = modelData.id
                    }
                }
            }
        }

        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentHeight: content.implicitHeight + 20
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            ColumnLayout {
                id: content
                width: flick.width - 12
                spacing: 26

                Repeater {
                    model: page.sections
                    delegate: ColumnLayout {
                        id: section
                        required property var modelData
                        readonly property var items: { backend.tasks; page.skillFilter; return page.tasksFor(modelData.key) }
                        readonly property int doneCount: items.filter(function (t) { return t.done }).length
                        readonly property bool collapsed: { backend.collapsedSections; return page.isCollapsed(modelData.key) }
                        visible: items.length > 0
                        Layout.fillWidth: true
                        spacing: 10

                        // cabeçalho clicável: minimiza e expande a seção
                        Item {
                            Layout.fillWidth: true
                            implicitHeight: headerRow.implicitHeight + 12
                            Rectangle {
                                anchors.fill: parent
                                anchors.leftMargin: -8
                                anchors.rightMargin: -8
                                radius: Theme.radiusSm
                                color: headerMouse.containsMouse ? Theme.surface : "transparent"
                                Behavior on color { ColorAnimation { duration: 120 } }
                            }
                            MouseArea {
                                id: headerMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: page.toggleSection(section.modelData.key, section.collapsed)
                            }
                        RowLayout {
                            id: headerRow
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 10
                            Text {
                                text: "▾"
                                color: headerMouse.containsMouse ? Theme.text : Theme.textDim
                                font.pixelSize: 14
                                rotation: section.collapsed ? -90 : 0
                                Behavior on rotation { NumberAnimation { duration: 150 } }
                            }
                            Text {
                                text: section.modelData.label.toUpperCase()
                                color: Theme.textDim
                                font.pixelSize: 12
                                font.bold: true
                                font.letterSpacing: 2
                            }
                            Text {
                                text: section.modelData.hint
                                color: Theme.textMute
                                font.pixelSize: 12
                            }
                            Item { Layout.fillWidth: true }
                            Text {
                                text: section.doneCount + "/" + section.items.length
                                color: section.doneCount === section.items.length ? Theme.success : Theme.textDim
                                font.pixelSize: 13
                                font.bold: true
                            }
                        }
                        }

                        Repeater {
                            model: section.items
                            delegate: TaskRow {
                                required property var modelData
                                Layout.fillWidth: true
                                visible: !section.collapsed
                                task: modelData
                                onEditRequested: function (t) { page.editTaskRequested(t) }
                                onProgressRequested: function (t) { page.progressRequested(t) }
                            }
                        }
                    }
                }

                // Estado vazio
                ColumnLayout {
                    visible: backend.tasks.filter(page.matches).length === 0
                    Layout.fillWidth: true
                    Layout.topMargin: 60
                    spacing: 10
                    Text { Layout.alignment: Qt.AlignHCenter; text: "🗺️"; font.pixelSize: 48 }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "Nenhuma missão por aqui"
                        color: Theme.text; font.pixelSize: 18; font.bold: true
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "Crie uma missão pra começar a ganhar XP."
                        color: Theme.textDim; font.pixelSize: 14
                    }
                }
            }
        }
    }
}
