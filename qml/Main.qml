import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

ApplicationWindow {
    id: win
    width: 1180
    height: 760
    minimumWidth: 900
    // versão Windows: 520 (no Mint era 600) pra caber em notebook 1366x768 com a
    // escala do Windows em 125%, que deixa uns 545px de altura útil
    minimumHeight: 520
    visible: true
    title: "Level Up"
    color: Theme.bg

    property int currentPage: 0

    // selo "Enferrujando": vai pras Missões já filtradas pela skill
    function showSkillMissions(s) {
        questsPage.skillFilter = s.id
        win.currentPage = 0
        infoNotice.show("🔎", "Mostrando as missões de " + s.icon + " " + s.name)
    }

    // granulado leve no fundo (só aparece onde não tem card por cima)
    Image {
        anchors.fill: parent
        source: "../assets/textures/grain.png"
        fillMode: Image.Tile
        opacity: 0.09
        smooth: false
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            Layout.fillHeight: true
            currentPage: win.currentPage
            onPageRequested: function (i) { win.currentPage = i }
            onEditNameRequested: nameDialog.openWith(backend.profile.name)
            onSettingsRequested: settingsDialog.open()
            onTitleRequested: titleDialog.open()
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: win.currentPage

            QuestsPage {
                id: questsPage
                objectName: "questsPage"
                onNewTaskRequested: taskDialog.openNew(skillFilter)
                onEditTaskRequested: function (t) { taskDialog.openEdit(t) }
                onProgressRequested: function (t) { progressDialog.openFor(t) }
                onSummaryRequested: summaryDialog.start()
                onBestiaryRequested: function (key) { bestiaryDialog.openAt(key) }
            }
            VillagePage {
                onDeliverRequested: function (r) { deliverDialog.openFor(r) }
                onBestiaryRequested: bestiaryDialog.openAt("", "all")
            }
            SkillsPage {
                onNewSkillRequested: skillDialog.openNew()
                onEditSkillRequested: function (s) { skillDialog.openEdit(s) }
                onXraySkillRequested: function (s) { xrayDialog.openFor(s) }
                onMissionsSkillRequested: function (s) { win.showSkillMissions(s) }
            }
            StatsPage {
                objectName: "statsPage"
                onArchiveRequested: function (start) { summaryDialog.openArchive(start) }
            }
            AchievementsPage {
                onTitleRequested: titleDialog.open()
            }
        }
    }

    TaskDialog { id: taskDialog; objectName: "taskDialog" }
    SkillDialog { id: skillDialog; objectName: "skillDialog" }
    SkillXrayDialog {
        id: xrayDialog
        objectName: "xrayDialog"
        onEditRequested: function (s) { skillDialog.openEdit(s) }
    }
    ProgressDialog { id: progressDialog; objectName: "progressDialog" }
    BestiaryDialog { id: bestiaryDialog; objectName: "bestiaryDialog" }
    SettingsDialog { id: settingsDialog; objectName: "settingsDialog" }
    WeeklySummaryDialog { id: summaryDialog; objectName: "summaryDialog" }
    DeliverDialog { id: deliverDialog; objectName: "deliverDialog" }
    TitleDialog { id: titleDialog; objectName: "titleDialog" }

    // resumo de segunda abre sozinho
    Timer {
        id: summaryTimer
        interval: 700
        onTriggered: if (backend.summaryPending && !summaryDialog.opened) summaryDialog.start()
    }
    Component.onCompleted: { summaryTimer.start(); noticeTimer.start() }

    // avisos que chegaram na abertura (ex: capanga que fugiu com o app fechado)
    Timer {
        id: noticeTimer
        interval: 1200
        onTriggered: backend.flushNotices()
    }

    GameDialog {
        id: nameDialog
        title: "Nome do personagem"
        width: 420
        function openWith(n) { nameField.text = n; open(); nameField.forceActiveFocus() }
        function save() { backend.setPlayerName(nameField.text); close() }
        GameField { id: nameField; width: parent.width; onAccepted: nameDialog.save() }
        RowLayout {
            width: parent.width
            spacing: 10
            Item { Layout.fillWidth: true }
            GameButton { primary: false; text: "Cancelar"; onClicked: nameDialog.close() }
            GameButton { text: "Salvar"; onClicked: nameDialog.save() }
        }
    }

    // Toasts de XP
    Item {
        id: toastLayer
        anchors.fill: parent
        z: 50
    }
    Component { id: toastComp; XpToast {} }

    // aviso: já dá pra concluir um pedido da vila
    Rectangle {
        id: readyNotice
        property string title: ""
        function show(t) { title = t; noticeAnim.restart() }
        z: 60
        anchors.horizontalCenter: parent.horizontalCenter
        y: -height
        width: noticeRow.implicitWidth + 36
        height: 48
        radius: 24
        color: Theme.surfaceHi
        border.color: Theme.gold
        border.width: 2
        RowLayout {
            id: noticeRow
            anchors.centerIn: parent
            spacing: 10
            Text { text: "🏘️"; font.pixelSize: 18 }
            Text {
                text: "Você já tem ouro pra: <b>" + readyNotice.title + "</b>"
                textFormat: Text.StyledText
                color: Theme.text
                font.pixelSize: 14
            }
            Text {
                text: "Ir pra vila →"
                color: Theme.gold
                font.pixelSize: 13
                font.bold: true
                MouseArea {
                    anchors.fill: parent
                    anchors.margins: -6
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { win.currentPage = 1; noticeAnim.stop(); readyNotice.y = -readyNotice.height }
                }
            }
        }
        SequentialAnimation {
            id: noticeAnim
            NumberAnimation { target: readyNotice; property: "y"; to: 18; duration: 350; easing.type: Easing.OutBack }
            PauseAnimation { duration: 4500 }
            NumberAnimation { target: readyNotice; property: "y"; to: -readyNotice.height; duration: 300; easing.type: Easing.InQuad }
        }
    }

    // aviso rápido (ex: quando não dá pra desfazer uma missão)
    Rectangle {
        id: infoNotice
        property string icon: ""
        property string message: ""
        function show(i, m) { icon = i; message = m; infoAnim.restart() }
        z: 65
        anchors.horizontalCenter: parent.horizontalCenter
        y: -height
        width: Math.min(infoRow.implicitWidth + 40, parent.width - 48)
        height: 48
        radius: 24
        color: Theme.surfaceHi
        border.color: Theme.borderHi
        border.width: 2
        RowLayout {
            id: infoRow
            anchors.centerIn: parent
            width: Math.min(implicitWidth, infoNotice.width - 40)
            spacing: 10
            Text { text: infoNotice.icon; font.pixelSize: 18 }
            Text {
                Layout.fillWidth: true
                text: infoNotice.message
                color: Theme.text
                font.pixelSize: 14
                elide: Text.ElideRight
            }
        }
        MouseArea {
            anchors.fill: parent
            onClicked: { infoAnim.stop(); infoNotice.y = -infoNotice.height }
        }
        SequentialAnimation {
            id: infoAnim
            NumberAnimation { target: infoNotice; property: "y"; to: 18; duration: 350; easing.type: Easing.OutBack }
            PauseAnimation { duration: 4000 }
            NumberAnimation { target: infoNotice; property: "y"; to: -infoNotice.height; duration: 300; easing.type: Easing.InQuad }
        }
    }

    // medalha de conquista (fila, uma de cada vez)
    Rectangle {
        id: medalToast
        property var queue: []
        property var cur: ({})
        function push(m) { queue.push(m); if (!medalAnim.running) next() }
        function next() {
            if (queue.length === 0) return
            cur = queue.shift()
            medalAnim.restart()
        }
        z: 70
        anchors.horizontalCenter: parent.horizontalCenter
        y: -height - 20
        width: medalRow.implicitWidth + 44
        height: 76
        radius: 20
        color: Theme.surfaceHi
        border.color: cur.color || Theme.gold
        border.width: 2
        RowLayout {
            id: medalRow
            anchors.centerIn: parent
            spacing: 14
            Rectangle {
                implicitWidth: 50; implicitHeight: 50; radius: 25
                color: Qt.rgba(Qt.color(medalToast.cur.color || "#fbbf24").r, Qt.color(medalToast.cur.color || "#fbbf24").g, Qt.color(medalToast.cur.color || "#fbbf24").b, 0.22)
                border.color: medalToast.cur.color || Theme.gold
                border.width: 3
                Text { anchors.centerIn: parent; text: medalToast.cur.icon || ""; font.pixelSize: 24 }
                SequentialAnimation on rotation {
                    running: medalAnim.running
                    NumberAnimation { from: -12; to: 12; duration: 220 }
                    NumberAnimation { from: 12; to: 0; duration: 300; easing.type: Easing.OutBack }
                }
            }
            ColumnLayout {
                spacing: 1
                Text {
                    text: medalToast.cur.secret ? "CONQUISTA SECRETA DESBLOQUEADA!" : "CONQUISTA DESBLOQUEADA!"
                    color: Theme.textMute; font.pixelSize: 10; font.bold: true; font.letterSpacing: 2
                }
                Text {
                    text: (medalToast.cur.name || "") + (medalToast.cur.tier && medalToast.cur.tier !== "Desbloqueada" ? "  ·  " + medalToast.cur.tier : "")
                    color: Theme.text; font.pixelSize: 17; font.bold: true
                }
                Text {
                    visible: (medalToast.cur.title || "") !== ""
                    text: "🏅 Título liberado: " + (medalToast.cur.title || "")
                    color: Theme.gold; font.pixelSize: 12; font.bold: true
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: { win.currentPage = 4; medalAnim.stop(); medalToast.y = -medalToast.height - 20; medalToast.next() }
        }
        SequentialAnimation {
            id: medalAnim
            NumberAnimation { target: medalToast; property: "y"; to: 24; duration: 420; easing.type: Easing.OutBack }
            PauseAnimation { duration: 3200 }
            NumberAnimation { target: medalToast; property: "y"; to: -medalToast.height - 20; duration: 300; easing.type: Easing.InQuad }
            ScriptAction { script: medalToast.next() }
        }
    }

    LevelUpOverlay { id: levelUp; objectName: "levelOverlay" }

    Connections {
        target: backend
        function onXpGained(amount, skillName, skillIcon, detail, gold, damage) {
            var t = toastComp.createObject(toastLayer, {
                amount: amount, skillName: skillName, skillIcon: skillIcon, detail: detail,
                gold: gold, damage: damage
            })
            t.x = Qt.binding(function () { return toastLayer.width - t.width - 32 })
            t.y = toastLayer.height - 110
        }
        function onLevelUp(kind, name, icon, level) {
            levelUp.show(kind, name, icon, level)
        }
        function onBossHit(amount) {
            questsPage.bossHit(amount)
        }
        function onMinionHit(amount) {
            questsPage.minionHit(amount)
        }
        function onBossDefeated(name, icon) {
            levelUp.show("boss", name, icon, 0)
        }
        function onVillageReady(title) {
            readyNotice.show(title)
        }
        function onNotice(icon, message) {
            infoNotice.show(icon, message)
        }
        function onVillageCompleted(kind, title, icon, change, chapter) {
            levelUp.show(kind, title, icon, chapter, change)
        }
        function onAchievementUnlocked(name, tierName, color, icon, newTitle, secret) {
            medalToast.push({ name: name, tier: tierName, color: color, icon: icon, title: newTitle, secret: secret })
        }
        function onSummaryChanged() {
            if (backend.summaryPending) summaryTimer.restart()
        }
    }

    // Atalhos
    Shortcut { sequence: "Ctrl+N"; onActivated: win.currentPage === 2 ? skillDialog.openNew() : taskDialog.openNew(0) }
    Shortcut { sequence: "Ctrl+1"; onActivated: win.currentPage = 0 }
    Shortcut { sequence: "Ctrl+2"; onActivated: win.currentPage = 1 }
    Shortcut { sequence: "Ctrl+3"; onActivated: win.currentPage = 2 }
    Shortcut { sequence: "Ctrl+4"; onActivated: win.currentPage = 3 }
    Shortcut { sequence: "Ctrl+5"; onActivated: win.currentPage = 4 }
}
