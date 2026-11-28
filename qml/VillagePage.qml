import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    objectName: "villagePage"
    signal deliverRequested(var req)
    signal bestiaryRequested()
    readonly property var v: backend.village
    readonly property int balance: v && v.balance > 0 ? v.balance : 0

    // "map" = vila com balões, "list" = cards
    property string mode: "map"
    readonly property bool compact: width < 800

    // ---------- dia e noite pelo relógio ----------
    property real nightOverride: -1   // pra testes: 0 = dia, 1 = noite
    property real nightLevel: 0
    function computeNight() {
        if (nightOverride >= 0) return nightOverride
        var d = new Date()
        var m = d.getHours() * 60 + d.getMinutes()
        if (m < 330) return 1                       // até 5h30: noite
        if (m < 390) return 1 - (m - 330) / 60      // 5h30 às 6h30: amanhecendo
        if (m < 1080) return 0                      // dia
        if (m < 1140) return (m - 1080) / 60        // 18h às 19h: anoitecendo
        return 1
    }
    Timer {
        interval: 60000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: page.nightLevel = page.computeNight()
    }
    onNightOverrideChanged: nightLevel = computeNight()

    readonly property string subtitle: !v ? "" : v.campaignDone
        ? "Campanha concluída  ·  a vila continua crescendo"
        : (v.hasMain && v.main.kind === "main" ? v.main.category + "  ·  " : "")
          + "capítulo " + Math.min(v.chaptersDone + 1, v.chaptersTotal) + " de " + v.chaptersTotal

    // ---------- onde cada pedido aparece no mapa (pixels da imagem 1376x768) ----------
    readonly property var spotsByCategory: ({
        "Comércio e ofícios":    [[532, 575], [378, 378]],
        "Cuidados e saúde":      [[745, 250], [660, 548]],
        "Natureza e animais":    [[370, 165], [1150, 330]],
        "Festas e cultura":      [[412, 445], [905, 318]],
        "Defesa e segurança":    [[805, 100], [250, 545]],
        "Mistérios e viajantes": [[1060, 580], [490, 322]]
    })
    readonly property var spareSpots: [[560, 480], [790, 520], [990, 250]]
    readonly property var mainSpot: [668, 418]

    // áreas onde os vagalumes passeiam à noite (x, y, largura, altura, quantos)
    readonly property var fireflyZones: [
        [0, 300, 300, 140, 6], [420, 140, 170, 100, 4], [960, 280, 250, 130, 5],
        [1080, 370, 280, 120, 5], [30, 400, 120, 100, 3], [0, 600, 300, 150, 6],
        [500, 120, 200, 230, 4], [1200, 180, 170, 150, 4], [740, 120, 150, 80, 3],
        [700, 640, 250, 100, 4], [1150, 520, 220, 120, 4]
    ]
    readonly property var fireflies: {
        var out = []
        for (var i = 0; i < fireflyZones.length; i++)
            for (var k = 0; k < fireflyZones[i][4]; k++) out.push(fireflyZones[i])
        return out
    }

    readonly property var balloons: {
        var out = []
        if (!v) return out
        if (v.hasMain)
            out.push({ req: v.main, big: true, locked: false, x: mainSpot[0], y: mainSpot[1] })
        else if (v.mainLocked)
            out.push({ req: null, big: true, locked: true, x: mainSpot[0], y: mainSpot[1] })
        var used = {}
        var spare = 0
        for (var i = 0; i < v.sides.length; i++) {
            var r = v.sides[i]
            var list = spotsByCategory[r.category] || []
            var n = used[r.category] || 0
            used[r.category] = n + 1
            var p = n < list.length ? list[n] : spareSpots[spare++ % spareSpots.length]
            out.push({ req: r, big: false, locked: false, x: p[0], y: p[1] })
        }
        return out
    }

    function openBalloon(b) {
        if (b.locked) reqDialog.openLocked()
        else reqDialog.openFor(b.req)
    }

    // ---------- peças reaproveitadas nos dois modos ----------
    component ModeSwitch: Rectangle {
        implicitWidth: switchRow.implicitWidth + 8
        implicitHeight: 40
        radius: 20
        color: Theme.shade
        border.color: Theme.border
        Row {
            id: switchRow
            anchors.centerIn: parent
            spacing: 4
            Repeater {
                model: [{ key: "map", label: page.compact ? "🗺️" : "🗺️  Vila" },
                        { key: "list", label: page.compact ? "☰" : "☰  Lista" }]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool on: page.mode === modelData.key
                    width: segText.implicitWidth + 28
                    height: 32
                    radius: 16
                    color: on ? Theme.xpGlow : (segMouse.containsMouse ? Theme.surfaceHi : "transparent")
                    Behavior on color { ColorAnimation { duration: 120 } }
                    Text {
                        id: segText
                        anchors.centerIn: parent
                        text: modelData.label
                        color: parent.on ? "white" : Theme.textDim
                        font.pixelSize: 13
                        font.bold: true
                    }
                    MouseArea {
                        id: segMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: page.mode = modelData.key
                    }
                }
            }
        }
    }

    component PillButton: Rectangle {
        id: pill
        property string label: ""
        signal clicked()
        implicitWidth: pillText.implicitWidth + 32
        implicitHeight: 40
        radius: 20
        color: pillMouse.containsMouse ? Theme.surfaceHi : Theme.shade
        border.color: Theme.border
        Behavior on color { ColorAnimation { duration: 120 } }
        Text {
            id: pillText
            anchors.centerIn: parent
            text: pill.label
            color: Theme.text
            font.pixelSize: 13
            font.bold: true
        }
        MouseArea {
            id: pillMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: pill.clicked()
        }
    }

    component Vault: Rectangle {
        implicitWidth: vaultRow.implicitWidth + 30
        implicitHeight: 48
        radius: 24
        color: Theme.shade
        border.color: Qt.rgba(0.95, 0.76, 0.31, 0.55)
        RowLayout {
            id: vaultRow
            anchors.centerIn: parent
            spacing: 10
            Text { text: "🪙"; font.pixelSize: 22 }
            ColumnLayout {
                spacing: -2
                Text { text: "COFRE"; color: Theme.textMute; font.pixelSize: 9; font.bold: true; font.letterSpacing: 2 }
                Text { text: page.balance; color: Theme.gold; font.pixelSize: 19; font.bold: true }
            }
        }
    }

    // =====================================================
    // MODO VILA
    // =====================================================
    Item {
        id: mapMode
        anchors.fill: parent
        visible: page.mode === "map"

        Flickable {
            id: map
            readonly property real s: Math.max(width / 1376, height / 768)
            anchors.fill: parent
            contentWidth: 1376 * s
            contentHeight: 768 * s
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            function recenter() {
                contentX = Math.max(0, (contentWidth - width) / 2)
                contentY = Math.max(0, (contentHeight - height) / 2)
            }
            onWidthChanged: recenter()
            onHeightChanged: recenter()

            Item {
                id: world
                width: map.contentWidth
                height: map.contentHeight

                Image {
                    anchors.fill: parent
                    source: "../assets/village/village_day.png"
                    smooth: true
                    mipmap: true
                    asynchronous: true
                }
                Image {
                    anchors.fill: parent
                    source: "../assets/village/village_night.png"
                    smooth: true
                    mipmap: true
                    asynchronous: true
                    opacity: page.nightLevel
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: 2000; easing.type: Easing.InOutQuad } }
                }

                // vagalumes, só à noite
                Item {
                    id: fireflyLayer
                    anchors.fill: parent
                    opacity: page.nightLevel
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: 2000; easing.type: Easing.InOutQuad } }
                    readonly property bool active: visible && mapMode.visible && page.visible
                    Repeater {
                        model: page.fireflies
                        delegate: Firefly {
                            required property var modelData
                            zx: modelData[0]
                            zy: modelData[1]
                            zw: modelData[2]
                            zh: modelData[3]
                            s: map.s
                            running: fireflyLayer.active
                        }
                    }
                }

                Repeater {
                    model: page.balloons
                    delegate: VillageBalloon {
                        required property var modelData
                        required property int index
                        req: modelData.req
                        big: modelData.big
                        locked: modelData.locked
                        tipX: modelData.x * map.s
                        tipY: modelData.y * map.s
                        phase: index * 1.7
                        onClicked: page.openBalloon(modelData)
                    }
                }
            }
        }

        // HUD de baixo
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 120
            gradient: Gradient {
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 0.55; color: Qt.rgba(0.086, 0.067, 0.047, 0.78) }
                GradientStop { position: 1.0; color: Qt.rgba(0.086, 0.067, 0.047, 0.95) }
            }
        }
        RowLayout {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 22
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                Text {
                    text: "Pedravale"
                    color: Theme.text
                    font.pixelSize: 26
                    font.bold: true
                    style: Text.Raised
                    styleColor: Qt.rgba(0, 0, 0, 0.6)
                }
                Text {
                    Layout.fillWidth: true
                    text: page.subtitle
                    color: Theme.textDim
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }
            ModeSwitch {}
            PillButton { label: page.compact ? "📖" : "📖  Crônicas"; onClicked: chronDialog.open() }
            PillButton { objectName: "bestiaryButton"; label: page.compact ? "📕" : "📕  Bestiário"; onClicked: page.bestiaryRequested() }
            Vault {}
        }
    }

    // =====================================================
    // MODO LISTA
    // =====================================================
    Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: 32
        anchors.rightMargin: 20
        visible: page.mode === "list"
        contentHeight: content.implicitHeight + 10
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: content
            width: flick.width - 12
            spacing: 20

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                ColumnLayout {
                    spacing: 4
                    Text { text: "Pedravale"; color: Theme.text; font.pixelSize: 30; font.bold: true }
                    Text { text: page.subtitle; color: Theme.textDim; font.pixelSize: 14 }
                }
                Item { Layout.fillWidth: true }
                ModeSwitch {}
                PillButton { label: page.compact ? "📖" : "📖  Crônicas"; onClicked: chronDialog.open() }
                PillButton { label: page.compact ? "📕" : "📕  Bestiário"; onClicked: page.bestiaryRequested() }
                Vault {}
            }

            RequestCard {
                Layout.fillWidth: true
                visible: page.v && page.v.hasMain
                big: true
                req: page.v && page.v.hasMain ? page.v.main : null
                balance: page.balance
                onDeliverRequested: function (r) { page.deliverRequested(r) }
            }

            // festival travado até o Lorde cair
            Rectangle {
                Layout.fillWidth: true
                visible: page.v && page.v.mainLocked
                implicitHeight: 96
                radius: Theme.radius
                color: Theme.surface
                border.color: Qt.rgba(0.94, 0.52, 0.4, 0.5)
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 22
                    spacing: 16
                    Text { text: "🦹"; font.pixelSize: 40 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text { text: "O LORDE CINZENTO AINDA RESISTE"; color: Theme.danger; font.pixelSize: 11; font.bold: true; font.letterSpacing: 2 }
                        Text {
                            Layout.fillWidth: true
                            text: "Derrote o Lorde no chefe semanal pra liberar o último capítulo."
                            color: Theme.text; font.pixelSize: 15; wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6
                Text { text: "PEDIDOS DOS MORADORES"; color: Theme.textDim; font.pixelSize: 12; font.bold: true; font.letterSpacing: 2 }
                Text { text: "um novo chega quando você conclui um"; color: Theme.textMute; font.pixelSize: 12 }
                Item { Layout.fillWidth: true }
                Text {
                    text: page.v ? page.v.sidesDone + " concluídos" : ""
                    color: Theme.textMute; font.pixelSize: 12
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: width > 820 ? 3 : (width > 520 ? 2 : 1)
                columnSpacing: 14
                rowSpacing: 14
                Repeater {
                    model: page.v ? page.v.sides : []
                    delegate: RequestCard {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.alignment: Qt.AlignTop
                        req: modelData
                        balance: page.balance
                        onDeliverRequested: function (r) { page.deliverRequested(r) }
                    }
                }
            }
        }
    }

    RequestDialog {
        id: reqDialog
        objectName: "requestDialog"
        onDeliverRequested: function (r) { page.deliverRequested(r) }
    }
    ChroniclesDialog { id: chronDialog; objectName: "chroniclesDialog" }
}
