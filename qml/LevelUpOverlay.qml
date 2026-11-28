import QtQuick
import "."

// Tela cheia de LEVEL UP com fila (se subir skill e geral ao mesmo tempo, mostra os dois)
Item {
    id: root
    anchors.fill: parent
    visible: opacity > 0
    opacity: 0
    z: 100

    property var queue: []
    property string kind: ""
    property string name: ""
    property string icon: ""
    property int level: 1
    readonly property bool general: kind === "geral"
    readonly property bool boss: kind === "boss"
    readonly property bool village: kind === "main" || kind === "post" || kind === "side"
    property string detail: ""
    readonly property color accent: boss ? Theme.success : ((general || village) ? Theme.gold : Theme.xp)
    // versão escura do destaque, pra ler bem em cima do pergaminho
    readonly property color ink: boss ? Theme.inkSuccess : ((general || village) ? Theme.inkGold : Theme.inkXp)

    function show(k, n, i, l, d) {
        queue.push({ kind: k, name: n, icon: i, level: l, detail: d || "" })
        if (hideAnim.running) {         // chegou enquanto a anterior sumia: mostra já
            hideAnim.stop()
            next()
        } else if (!running.running && opacity === 0) {
            next()
        }
    }

    function next() {
        if (queue.length === 0) { hideAnim.start(); return }
        var item = queue.shift()
        kind = item.kind; name = item.name; icon = item.icon; level = item.level; detail = item.detail
        running.restart()
    }

    function dismiss() {
        running.stop()
        autoClose.stop()
        if (queue.length) next(); else hideAnim.start()
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.04, 0.03, 0.02, 0.88)
    }

    MouseArea {
        anchors.fill: parent
        onClicked: root.dismiss()
    }

    // Raios girando atrás
    Item {
        id: rays
        anchors.centerIn: parent
        width: 700; height: 700
        opacity: 0.0
        Repeater {
            model: 12
            Rectangle {
                required property int index
                anchors.centerIn: parent
                width: 60; height: 700
                rotation: index * 15
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 0.5; color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.10) }
                    GradientStop { position: 1.0; color: "transparent" }
                }
            }
        }
        RotationAnimation on rotation {
            from: 0; to: 360; duration: 24000
            loops: Animation.Infinite
            running: root.visible
        }
    }

    // Partículas
    Repeater {
        id: sparks
        model: 26
        Rectangle {
            id: spark
            required property int index
            readonly property real angle: index * (360 / 26) * Math.PI / 180
            readonly property real dist: 300 + (index % 5) * 45
            width: 6 + (index % 3) * 3
            height: width
            radius: width / 2
            color: index % 2 ? root.accent : "white"
            x: root.width / 2 - width / 2
            y: root.height / 2 - height / 2
            opacity: 0
            property real t: 0
            transform: Translate {
                x: Math.cos(spark.angle) * spark.dist * spark.t
                y: Math.sin(spark.angle) * spark.dist * spark.t
            }
        }
    }

    Item {
        id: content
        anchors.centerIn: parent
        width: Math.max(460, Math.min(root.width - 80, col.implicitWidth + 112))
        height: col.implicitHeight + 72
        scale: 0.3
        opacity: 0

        Parchment { anchors.fill: parent }

    Column {
        id: col
        anchors.centerIn: parent
        spacing: 6

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.boss ? "🏆" : (root.village ? "🏘️" : root.icon)
            font.pixelSize: 64
        }
        Text {
            id: title
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.boss ? "VITÓRIA!"
                  : root.kind === "main" ? "CAPÍTULO CONCLUÍDO!"
                  : root.village ? "PEDIDO ATENDIDO!" : "LEVEL UP!"
            font.pixelSize: root.village ? 40 : 60
            color: root.ink
            font.bold: true
            font.letterSpacing: 5
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.boss ? "VOCÊ DERROTOU: " + root.name.toUpperCase()
                  : root.kind === "main" ? "CAPÍTULO " + root.level + ": " + root.name.toUpperCase()
                  : (root.general ? "NÍVEL GERAL" : root.name.toUpperCase())
            color: Theme.ink
            font.pixelSize: 18
            font.bold: true
            font.letterSpacing: 4
        }
        Item { width: 1; height: 14 }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 140; height: 140; radius: 70
            color: "transparent"
            border.color: root.ink
            border.width: 4
            Rectangle {
                anchors.fill: parent
                anchors.margins: 10
                radius: width / 2
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.lighter(root.ink, 1.35) }
                    GradientStop { position: 1.0; color: root.ink }
                }
                Text {
                    id: levelText
                    anchors.centerIn: parent
                    text: root.boss || root.village ? root.icon : root.level
                    color: "white"
                    font.pixelSize: root.boss || root.village ? 58 : 64
                    font.bold: true
                    style: Text.Raised
                    styleColor: Qt.rgba(0, 0, 0, 0.4)
                }
            }
        }
        Item { width: 1; height: 18 }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.detail !== ""
            width: Math.min(480, root.width - 120)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: root.detail !== "" ? "Na vila: " + root.detail.charAt(0).toLowerCase() + root.detail.slice(1) + "." : ""
            color: Theme.inkSoft
            font.pixelSize: 16
            font.italic: true
        }
        Item { width: 1; height: 10; visible: root.detail !== "" }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "clique pra continuar"
            color: Theme.inkMute
            font.pixelSize: 13
        }
    }
    }

    SequentialAnimation {
        id: running
        ScriptAction {
            script: {
                content.scale = 0.3; content.opacity = 0; rays.opacity = 0
                for (var i = 0; i < sparks.count; i++) { var s = sparks.itemAt(i); s.t = 0; s.opacity = 0 }
            }
        }
        NumberAnimation { target: root; property: "opacity"; to: 1; duration: 150 }
        ParallelAnimation {
            NumberAnimation { target: content; property: "scale"; to: 1; duration: 550; easing.type: Easing.OutBack; easing.overshoot: 2.2 }
            NumberAnimation { target: content; property: "opacity"; to: 1; duration: 250 }
            NumberAnimation { target: rays; property: "opacity"; to: 1; duration: 600 }
            ScriptAction {
                script: {
                    for (var i = 0; i < sparks.count; i++) sparkAnim.createObject(root, { target: sparks.itemAt(i) }).start()
                }
            }
        }
        SequentialAnimation {
            loops: 2
            NumberAnimation { target: levelText; property: "scale"; to: 1.18; duration: 260; easing.type: Easing.OutQuad }
            NumberAnimation { target: levelText; property: "scale"; to: 1.0; duration: 260; easing.type: Easing.InQuad }
        }
        ScriptAction { script: autoClose.restart() }
    }

    Component {
        id: sparkAnim
        SequentialAnimation {
            id: sa
            property Item target
            ParallelAnimation {
                NumberAnimation { target: sa.target; property: "t"; from: 0; to: 1; duration: 900 + Math.random() * 500; easing.type: Easing.OutCubic }
                SequentialAnimation {
                    NumberAnimation { target: sa.target; property: "opacity"; from: 0; to: 1; duration: 100 }
                    PauseAnimation { duration: 400 }
                    NumberAnimation { target: sa.target; property: "opacity"; to: 0; duration: 700 }
                }
            }
            ScriptAction { script: sa.destroy() }
        }
    }

    Timer {
        id: autoClose
        interval: 3200
        onTriggered: root.dismiss()
    }

    NumberAnimation {
        id: hideAnim
        target: root; property: "opacity"; to: 0; duration: 250
        onFinished: if (root.queue.length) root.next()
    }
}
