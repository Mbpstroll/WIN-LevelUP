import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Resumo semanal em etapas: Batalha → Destaques → Ver mais → Nova semana
Popup {
    id: dlg
    property var s: backend.weeklySummary
    property bool archive: false       // resumo antigo, aberto pelo arquivo
    property int step: 0               // 0 batalha, 1 destaques, 2 detalhes, 3 nova semana
    readonly property var battle: s && s.hasBattle ? s.battle : null
    readonly property var nb: backend.boss
    readonly property color battleAccent: battle ? (Theme.difficultyColors[battle.category] || Theme.xp) : Theme.xp

    function start() {
        archive = false
        s = Qt.binding(function () { return backend.weeklySummary })
        step = battle ? 0 : 1
        open()
    }

    function openArchive(weekStart) {
        archive = true
        s = backend.summaryFor(weekStart)
        step = battle ? 0 : 1
        open()
    }

    function finish() {
        if (archive || step === 3) close()
        else step = 3
    }

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: 660
    padding: 0
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    onClosed: if (!archive && backend.summaryPending) backend.dismissSummary()

    Overlay.modal: Rectangle { color: Qt.rgba(0.04, 0.03, 0.02, 0.88) }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 }
            NumberAnimation { property: "scale"; from: 0.9; to: 1; duration: 300; easing.type: Easing.OutBack }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 150 } }

    background: Parchment {}

    // ---------- peças ----------
    component Stat: Rectangle {
        property string label: ""
        property string value: ""
        property string sub: ""
        property color subColor: Theme.inkMute
        Layout.fillWidth: true
        implicitHeight: 82
        radius: Theme.radiusSm
        color: Theme.paperDeep
        border.color: Theme.paperLine
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 2
            Text { text: label; color: Theme.inkMute; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5 }
            Item { Layout.fillHeight: true }
            Text { text: value; color: Theme.ink; font.pixelSize: 22; font.bold: true }
            Text { text: sub; color: subColor; font.pixelSize: 11; font.bold: true; visible: sub !== "" }
        }
    }

    component SectionTitle: Text {
        color: Theme.inkSoft
        font.pixelSize: 11
        font.bold: true
        font.letterSpacing: 2
        Layout.topMargin: 6
    }

    component StepDots: Row {
        spacing: 6
        Repeater {
            model: dlg.archive ? 3 : 4
            delegate: Rectangle {
                required property int index
                width: index === dlg.step ? 18 : 6
                height: 6
                radius: 3
                color: index === dlg.step ? "#c47f12" : Theme.paperLine
                Behavior on width { NumberAnimation { duration: 150 } }
            }
        }
    }

    contentItem: Item {
        implicitHeight: Math.min(view.implicitHeight, (dlg.parent ? dlg.parent.height : 800) - 80) + 0

        Flickable {
            id: scroller
            anchors.fill: parent
            contentHeight: view.implicitHeight
            clip: true
            interactive: contentHeight > height
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: scroller.interactive ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }

            ColumnLayout {
                id: view
                width: scroller.width
                spacing: 0

                Item {
                    Layout.fillWidth: true
                    implicitHeight: page.implicitHeight + 56

                    ColumnLayout {
                        id: page
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 28
                        spacing: 14

                        // cabeçalho comum
                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                spacing: 2
                                Text {
                                    text: ["RESULTADO DA BATALHA", "DESTAQUES DA SEMANA", "VER MAIS", "NOVA SEMANA"][dlg.step]
                                    color: Theme.inkMute; font.pixelSize: 11; font.bold: true; font.letterSpacing: 3
                                }
                                Text {
                                    text: dlg.s ? "semana de " + dlg.s.weekLabel + (dlg.archive ? "  ·  arquivo" : "") : ""
                                    color: Theme.inkSoft; font.pixelSize: 13
                                }
                            }
                            Item { Layout.fillWidth: true }
                            StepDots {}
                        }

                        // ================= 0. BATALHA =================
                        ColumnLayout {
                            visible: dlg.step === 0
                            Layout.fillWidth: true
                            spacing: 12

                            Item {
                                Layout.alignment: Qt.AlignHCenter
                                implicitWidth: 120; implicitHeight: 120
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 60
                                    color: Qt.rgba(dlg.battleAccent.r, dlg.battleAccent.g, dlg.battleAccent.b, 0.15)
                                    border.color: dlg.battle && dlg.battle.defeated ? Theme.inkSuccess : Theme.inkDanger
                                    border.width: 3
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: dlg.battle ? dlg.battle.icon : ""
                                    font.pixelSize: 58
                                    opacity: dlg.battle && dlg.battle.defeated ? 0.4 : 1
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: dlg.battle && dlg.battle.defeated
                                    text: "✕"; color: Theme.inkDanger; font.pixelSize: 88; font.bold: true
                                }
                            }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: dlg.battle ? (dlg.battle.defeated ? "VITÓRIA!" : "ELE SOBREVIVEU") : ""
                                color: dlg.battle && dlg.battle.defeated ? Theme.inkSuccess : Theme.inkDanger
                                font.pixelSize: 36; font.bold: true; font.letterSpacing: 3
                            }
                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                text: !dlg.battle ? "" : dlg.battle.defeated
                                      ? "Você derrotou " + dlg.battle.name + " (" + dlg.battle.categoryLabel.toLowerCase() + ")."
                                      : dlg.battle.name + " aguentou firme e voltou com a vida cheia."
                                color: Theme.ink; font.pixelSize: 15
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.leftMargin: 40
                                Layout.rightMargin: 40
                                spacing: 6
                                Item {
                                    Layout.fillWidth: true
                                    implicitHeight: 14
                                    Rectangle { anchors.fill: parent; radius: 7; color: Theme.paperDeep; border.color: Theme.paperLine }
                                    Rectangle {
                                        height: parent.height; radius: 7
                                        width: dlg.battle && dlg.battle.maxHp ? parent.width * dlg.battle.damage / dlg.battle.maxHp : 0
                                        color: dlg.battle && dlg.battle.defeated ? Theme.inkSuccess : Theme.inkDanger
                                    }
                                }
                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: dlg.battle ? dlg.battle.damage + " de " + dlg.battle.maxHp + " de dano" : ""
                                    color: Theme.inkSoft; font.pixelSize: 13
                                }
                            }
                        }

                        // ================= 1. DESTAQUES =================
                        ColumnLayout {
                            visible: dlg.step === 1
                            Layout.fillWidth: true
                            spacing: 12

                            GridLayout {
                                Layout.fillWidth: true
                                columns: 2
                                rowSpacing: 12
                                columnSpacing: 12
                                Repeater {
                                    model: dlg.s && dlg.s.highlights ? dlg.s.highlights : []
                                    delegate: Rectangle {
                                        id: hl
                                        required property var modelData
                                        required property int index
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        implicitHeight: 132
                                        radius: Theme.radius
                                        readonly property color c: ["#1d5e63", "#8a4207", "#3f6420", "#24587a"][index % 4]
                                        color: Qt.rgba(c.r, c.g, c.b, 0.10)
                                        border.color: Qt.rgba(c.r, c.g, c.b, 0.5)
                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.margins: 16
                                            spacing: 2
                                            Text { text: modelData.icon; font.pixelSize: 26 }
                                            Item { Layout.fillHeight: true }
                                            Text {
                                                text: modelData.big
                                                color: hl.c
                                                font.pixelSize: 30; font.bold: true
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: modelData.text
                                                color: Theme.ink; font.pixelSize: 13
                                                wrapMode: Text.WordWrap
                                            }
                                        }
                                        // entrada em cascata
                                        opacity: 0
                                        scale: 0.9
                                        Component.onCompleted: appear.start()
                                        onVisibleChanged: if (visible) { opacity = 0; scale = 0.9; appear.restart() }
                                        SequentialAnimation {
                                            id: appear
                                            PauseAnimation { duration: 90 * hl.index }
                                            ParallelAnimation {
                                                NumberAnimation { target: hl; property: "opacity"; to: 1; duration: 220 }
                                                NumberAnimation { target: hl; property: "scale"; to: 1; duration: 320; easing.type: Easing.OutBack }
                                            }
                                        }
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10
                                Stat {
                                    label: "XP GANHO"
                                    value: dlg.s ? dlg.s.xp : 0
                                    sub: !dlg.s || !dlg.s.hasChange ? "" :
                                         (dlg.s.change > 0 ? "▲ " + dlg.s.change + "% vs anterior"
                                          : dlg.s.change < 0 ? "▼ " + Math.abs(dlg.s.change) + "% vs anterior" : "= semana anterior")
                                    subColor: dlg.s && dlg.s.change > 0 ? Theme.inkSuccess : (dlg.s && dlg.s.change < 0 ? Theme.inkDanger : Theme.inkMute)
                                }
                                Stat { label: "MISSÕES"; value: dlg.s ? dlg.s.quests : 0; sub: "concluídas" }
                                Stat { label: "DIAS ATIVOS"; value: dlg.s ? dlg.s.activeDays + "/7" : "0/7" }
                                Stat { label: "OURO"; value: dlg.s && dlg.s.village ? "+" + dlg.s.village.goldEarned : "0"; sub: "🪙 ganho" }
                            }
                        }

                        // ================= 2. VER MAIS =================
                        ColumnLayout {
                            visible: dlg.step === 2
                            Layout.fillWidth: true
                            spacing: 10

                            // missões
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 14
                                ColumnLayout {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: (page.width - 14) / 2
                                    Layout.maximumWidth: (page.width - 14) / 2
                                    Layout.alignment: Qt.AlignTop
                                    spacing: 6
                                    SectionTitle { text: "MAIS FEITAS" }
                                    Repeater {
                                        model: dlg.s && dlg.s.topMissions ? dlg.s.topMissions : []
                                        delegate: RowLayout {
                                            required property var modelData
                                            required property int index
                                            Layout.fillWidth: true
                                            Text { text: ["🥇", "🥈", "🥉"][index]; font.pixelSize: 14 }
                                            Text { Layout.fillWidth: true; text: modelData.title; color: Theme.ink; font.pixelSize: 13; elide: Text.ElideRight }
                                            Text { text: modelData.count + "×"; color: Theme.inkSuccess; font.pixelSize: 13; font.bold: true }
                                        }
                                    }
                                    Text {
                                        visible: !dlg.s || !dlg.s.topMissions || dlg.s.topMissions.length === 0
                                        text: "Nenhuma missão concluída."; color: Theme.inkMute; font.pixelSize: 12
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: (page.width - 14) / 2
                                    Layout.maximumWidth: (page.width - 14) / 2
                                    Layout.alignment: Qt.AlignTop
                                    spacing: 6
                                    SectionTitle { text: "DIÁRIAS MAIS PULADAS" }
                                    Repeater {
                                        model: dlg.s && dlg.s.skipped ? dlg.s.skipped : []
                                        delegate: ColumnLayout {
                                            required property var modelData
                                            Layout.fillWidth: true
                                            spacing: 3
                                            RowLayout {
                                                Layout.fillWidth: true
                                                Text { Layout.fillWidth: true; text: modelData.title; color: Theme.ink; font.pixelSize: 13; elide: Text.ElideRight }
                                                Text { text: modelData.done + " de " + modelData.possible + " dias"; color: Theme.inkSoft; font.pixelSize: 12 }
                                            }
                                            Item {
                                                Layout.fillWidth: true
                                                implicitHeight: 5
                                                Rectangle { anchors.fill: parent; radius: 3; color: Theme.paperDeep }
                                                Rectangle {
                                                    height: parent.height; radius: 3
                                                    width: parent.width * modelData.pct / 100
                                                    color: modelData.pct < 50 ? "#b8452a" : "#c47f12"
                                                }
                                            }
                                        }
                                    }
                                    Text {
                                        visible: !dlg.s || !dlg.s.skipped || dlg.s.skipped.length === 0
                                        text: "Nenhuma diária pulada. 👏"; color: Theme.inkSuccess; font.pixelSize: 12
                                    }
                                }
                            }

                            // ritmo
                            SectionTitle { text: "RITMO" }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 18
                                // por dia
                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 3
                                    spacing: 6
                                    Repeater {
                                        model: dlg.s && dlg.s.rhythmDays ? dlg.s.rhythmDays : []
                                        delegate: ColumnLayout {
                                            required property var modelData
                                            Layout.fillWidth: true
                                            spacing: 3
                                            Item {
                                                Layout.fillWidth: true
                                                implicitHeight: 70
                                                Rectangle {
                                                    anchors.bottom: parent.bottom
                                                    anchors.horizontalCenter: parent.horizontalCenter
                                                    width: Math.min(22, parent.width - 2)
                                                    height: Math.max(3, 70 * (dlg.s.rhythmMax ? modelData.xp / dlg.s.rhythmMax : 0))
                                                    radius: 4
                                                    color: modelData.xp > 0 ? "#2f8a8f" : Theme.paperLine
                                                }
                                            }
                                            Text { Layout.alignment: Qt.AlignHCenter; text: modelData.label; color: Theme.inkMute; font.pixelSize: 10 }
                                        }
                                    }
                                }
                                // por horário
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 2
                                    spacing: 5
                                    Repeater {
                                        model: dlg.s && dlg.s.rhythmPeriods ? dlg.s.rhythmPeriods : []
                                        delegate: RowLayout {
                                            required property var modelData
                                            Layout.fillWidth: true
                                            spacing: 6
                                            Text { text: modelData.label; color: Theme.inkSoft; font.pixelSize: 11; Layout.preferredWidth: 64 }
                                            Item {
                                                Layout.fillWidth: true
                                                implicitHeight: 8
                                                Rectangle { anchors.fill: parent; radius: 4; color: Theme.paperDeep }
                                                Rectangle {
                                                    height: parent.height; radius: 4
                                                    width: parent.width * modelData.pct / 100
                                                    color: "#c47f12"
                                                }
                                            }
                                            Text { text: modelData.pct + "%"; color: Theme.inkSoft; font.pixelSize: 11; Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight }
                                        }
                                    }
                                }
                            }

                            // skills x semana anterior
                            SectionTitle { text: "SKILLS  ·  COMPARADO COM A SEMANA ANTERIOR" }
                            Repeater {
                                model: dlg.s && dlg.s.skillsCompare ? dlg.s.skillsCompare : []
                                delegate: RowLayout {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Text { text: modelData.icon; font.pixelSize: 15; Layout.preferredWidth: 22 }
                                    Text { text: modelData.name; color: Theme.inkSoft; font.pixelSize: 13; Layout.preferredWidth: 110; elide: Text.ElideRight }
                                    Item {
                                        Layout.fillWidth: true
                                        implicitHeight: 8
                                        Rectangle { anchors.fill: parent; radius: 4; color: Theme.paperDeep }
                                        Rectangle {
                                            height: parent.height; radius: 4
                                            readonly property int mx: {
                                                var m = 1
                                                var l = dlg.s.skillsCompare
                                                for (var i = 0; i < l.length; i++) m = Math.max(m, l[i].xp, l[i].prev)
                                                return m
                                            }
                                            width: parent.width * modelData.xp / mx
                                            color: modelData.color
                                        }
                                    }
                                    Text {
                                        Layout.preferredWidth: 60
                                        horizontalAlignment: Text.AlignRight
                                        text: modelData.xp + " XP"
                                        color: modelData.xp > 0 ? Theme.ink : Theme.inkMute
                                        font.pixelSize: 12; font.bold: true
                                    }
                                    Text {
                                        Layout.preferredWidth: 52
                                        horizontalAlignment: Text.AlignRight
                                        text: modelData.delta > 0 ? "▲ " + modelData.delta : modelData.delta < 0 ? "▼ " + Math.abs(modelData.delta) : "="
                                        color: modelData.delta > 0 ? Theme.inkSuccess : modelData.delta < 0 ? Theme.inkDanger : Theme.inkMute
                                        font.pixelSize: 11; font.bold: true
                                    }
                                }
                            }

                            // vila + conquistas
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 14
                                ColumnLayout {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: (page.width - 14) / 2
                                    Layout.maximumWidth: (page.width - 14) / 2
                                    Layout.alignment: Qt.AlignTop
                                    spacing: 4
                                    SectionTitle { text: "PEDRAVALE" }
                                    Text { text: "🪙 " + (dlg.s && dlg.s.village ? dlg.s.village.goldEarned : 0) + " ganho  ·  " + (dlg.s && dlg.s.village ? dlg.s.village.goldDelivered : 0) + " entregue"; color: Theme.ink; font.pixelSize: 13 }
                                    Text { text: "🤝 " + (dlg.s && dlg.s.village ? dlg.s.village.sides : 0) + " pedidos dos moradores"; color: Theme.ink; font.pixelSize: 13 }
                                    Repeater {
                                        model: dlg.s && dlg.s.village ? dlg.s.village.chapters : []
                                        delegate: Text {
                                            required property string modelData
                                            Layout.fillWidth: true
                                            text: "📜 " + modelData
                                            color: Theme.inkGold; font.pixelSize: 13; elide: Text.ElideRight
                                        }
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: (page.width - 14) / 2
                                    Layout.maximumWidth: (page.width - 14) / 2
                                    Layout.alignment: Qt.AlignTop
                                    spacing: 4
                                    SectionTitle { text: "CONQUISTAS" }
                                    Repeater {
                                        model: dlg.s && dlg.s.achievementList ? dlg.s.achievementList : []
                                        delegate: RowLayout {
                                            required property var modelData
                                            Layout.fillWidth: true
                                            spacing: 7
                                            // bolinha com a cor do nível da medalha
                                            Rectangle {
                                                implicitWidth: 10; implicitHeight: 10; radius: 5
                                                color: modelData.color
                                                border.color: Theme.ink
                                                border.width: 1
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: modelData.icon + " " + modelData.name + (modelData.tier ? "  ·  " + modelData.tier : "")
                                                color: Theme.ink; font.pixelSize: 13; elide: Text.ElideRight
                                            }
                                        }
                                    }
                                    Text {
                                        visible: !dlg.s || !dlg.s.achievementList || dlg.s.achievementList.length === 0
                                        text: "Nenhuma nessa semana."; color: Theme.inkMute; font.pixelSize: 12
                                    }
                                }
                            }
                        }

                        // ================= 3. NOVA SEMANA =================
                        ColumnLayout {
                            visible: dlg.step === 3
                            Layout.fillWidth: true
                            spacing: 14

                            // sugestão de foco
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: focusRow.implicitHeight + 32
                                radius: Theme.radius
                                color: Qt.rgba(0.11, 0.37, 0.39, 0.08)
                                border.color: Qt.rgba(0.11, 0.37, 0.39, 0.45)
                                RowLayout {
                                    id: focusRow
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.margins: 18
                                    spacing: 14
                                    Text { text: dlg.s && dlg.s.focus ? dlg.s.focus.icon : ""; font.pixelSize: 32 }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 3
                                        Text { text: "FOCO SUGERIDO"; color: Theme.inkXp; font.pixelSize: 10; font.bold: true; font.letterSpacing: 2 }
                                        Text {
                                            Layout.fillWidth: true
                                            text: dlg.s && dlg.s.focus ? dlg.s.focus.text : ""
                                            color: Theme.ink; font.pixelSize: 15
                                            wrapMode: Text.WordWrap
                                        }
                                    }
                                }
                            }

                            // novo chefe
                            Rectangle {
                                id: nbCard
                                Layout.fillWidth: true
                                visible: dlg.nb && dlg.nb.id !== undefined
                                implicitHeight: 84
                                radius: Theme.radius
                                readonly property color c: visible ? (Theme.inkDifficulty[dlg.nb.category] || Theme.inkXp) : Theme.inkXp
                                color: Theme.paperDeep
                                border.color: Qt.rgba(c.r, c.g, c.b, 0.6)
                                Text {
                                    id: nbIcon
                                    anchors.left: parent.left
                                    anchors.leftMargin: 18
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: nbCard.visible ? dlg.nb.icon : ""
                                    font.pixelSize: 38
                                }
                                Column {
                                    anchors.left: nbIcon.right
                                    anchors.leftMargin: 14
                                    anchors.right: nbRight.left
                                    anchors.rightMargin: 12
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 2
                                    Text {
                                        text: !nbCard.visible ? "" : dlg.nb.attempt > 1
                                              ? "SEMANA " + dlg.nb.attempt + " CONTRA" : "CHEFE DESTA SEMANA"
                                        color: dlg.nb && dlg.nb.attempt > 1 ? Theme.inkDanger : Theme.inkMute
                                        font.pixelSize: 10; font.bold: true; font.letterSpacing: 1.5
                                    }
                                    Text {
                                        width: parent.width
                                        text: nbCard.visible ? dlg.nb.name : ""
                                        color: Theme.ink; font.pixelSize: 18; font.bold: true
                                        elide: Text.ElideRight
                                    }
                                }
                                Column {
                                    id: nbRight
                                    anchors.right: parent.right
                                    anchors.rightMargin: 18
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 0
                                    Text {
                                        anchors.right: parent.right
                                        text: nbCard.visible ? dlg.nb.categoryLabel : ""
                                        color: nbCard.c; font.pixelSize: 12; font.bold: true
                                    }
                                    Text {
                                        anchors.right: parent.right
                                        text: nbCard.visible ? dlg.nb.maxHp + " HP" : ""
                                        color: Theme.inkSoft; font.pixelSize: 13
                                    }
                                }
                            }
                        }

                        // ---------- botões ----------
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            spacing: 10
                            GameButton {
                                visible: dlg.step > 0 && !(dlg.step === 1 && !dlg.battle)
                                primary: false
                                paper: true
                                text: "←  Voltar"
                                onClicked: dlg.step = dlg.step === 3 ? 1 : dlg.step - 1
                            }
                            Item { Layout.fillWidth: true }
                            GameButton {
                                visible: dlg.step === 1
                                primary: false
                                paper: true
                                text: "Ver mais detalhes"
                                onClicked: dlg.step = 2
                            }
                            GameButton {
                                text: dlg.step === 0 ? "Ver destaques  →"
                                      : dlg.step === 3 ? "Bora pra semana!  ⚔️"
                                      : dlg.archive ? (dlg.step === 2 ? "Fechar" : "Fechar")
                                      : "Continuar  →"
                                onClicked: dlg.step === 0 ? dlg.step = 1 : dlg.finish()
                            }
                        }
                    }
                }
            }
        }
    }
}
