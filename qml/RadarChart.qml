import QtQuick
import "."

// Gráfico de teia (radar) com o nível de cada skill
Item {
    id: root
    property var skills: []
    readonly property int count: skills.length
    readonly property int maxLevel: {
        var m = 1
        for (var i = 0; i < skills.length; i++) m = Math.max(m, skills[i].level)
        return Math.max(5, Math.ceil((m + 1) / 5) * 5)
    }
    readonly property real cx: width / 2
    readonly property real cy: height / 2
    readonly property real radius: Math.min(width, height) / 2 - 56

    // animação de entrada / atualização
    property real grow: 0
    NumberAnimation on grow { id: growAnim; from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
    onSkillsChanged: canvas.requestPaint()
    onGrowChanged: canvas.requestPaint()
    onVisibleChanged: if (visible) growAnim.restart()

    function angle(i) { return -Math.PI / 2 + i * 2 * Math.PI / Math.max(1, count) }
    function valueOf(i) { return (skills[i].level - 1 + skills[i].progress) / maxLevel }

    Canvas {
        id: canvas
        anchors.fill: parent
        visible: root.count >= 3
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var n = root.count
            if (n < 3) return
            var r = root.radius
            if (r <= 4) return          // card ainda sem tamanho (a tela está se arrumando)

            // anéis
            for (var ring = 1; ring <= 4; ring++) {
                ctx.beginPath()
                for (var i = 0; i <= n; i++) {
                    var a = root.angle(i % n)
                    var rr = r * ring / 4
                    var x = root.cx + Math.cos(a) * rr, y = root.cy + Math.sin(a) * rr
                    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                }
                ctx.strokeStyle = ring === 4 ? "#5a4731" : "#33291e"
                ctx.lineWidth = 1
                ctx.stroke()
            }
            // eixos
            for (i = 0; i < n; i++) {
                a = root.angle(i)
                ctx.beginPath()
                ctx.moveTo(root.cx, root.cy)
                ctx.lineTo(root.cx + Math.cos(a) * r, root.cy + Math.sin(a) * r)
                ctx.strokeStyle = "#33291e"
                ctx.stroke()
            }
            // forma das skills
            var pts = []
            for (i = 0; i < n; i++) {
                a = root.angle(i)
                var v = Math.max(0.04, root.valueOf(i)) * root.grow
                pts.push({ x: root.cx + Math.cos(a) * r * v, y: root.cy + Math.sin(a) * r * v })
            }
            ctx.beginPath()
            for (i = 0; i < n; i++) { if (i === 0) ctx.moveTo(pts[i].x, pts[i].y); else ctx.lineTo(pts[i].x, pts[i].y) }
            ctx.closePath()
            var grad = ctx.createRadialGradient(root.cx, root.cy, 0, root.cx, root.cy, r)
            grad.addColorStop(0, "rgba(167,139,250,0.15)")
            grad.addColorStop(1, "rgba(124,58,237,0.45)")
            ctx.fillStyle = grad
            ctx.fill()
            ctx.strokeStyle = "#6cc4cc"
            ctx.lineWidth = 2
            ctx.stroke()
            // pontos na cor de cada skill
            for (i = 0; i < n; i++) {
                ctx.beginPath()
                ctx.arc(pts[i].x, pts[i].y, 5, 0, 2 * Math.PI)
                ctx.fillStyle = root.skills[i].color
                ctx.fill()
                ctx.strokeStyle = "#16110c"
                ctx.lineWidth = 2
                ctx.stroke()
            }
        }
    }

    // rótulos (fora do canvas pra emoji aparecer colorido)
    Repeater {
        model: root.count >= 3 ? root.skills : []
        delegate: Column {
            required property var modelData
            required property int index
            readonly property real a: root.angle(index)
            readonly property real dist: root.radius + 30
            x: Math.max(0, Math.min(root.width - width, root.cx + Math.cos(a) * dist - width / 2))
            y: Math.max(0, Math.min(root.height - height, root.cy + Math.sin(a) * dist - height / 2))
            spacing: 0
            Text {
                id: nameLabel
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(implicitWidth, 120)
                text: modelData.icon + " " + modelData.name
                color: Theme.text
                font.pixelSize: 12
                font.bold: true
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Nv " + modelData.level
                color: modelData.color
                font.pixelSize: 12
                font.bold: true
            }
        }
    }

    Text {
        anchors.centerIn: parent
        visible: root.count < 3
        width: parent.width - 40
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: "O radar aparece quando você tiver pelo menos 3 skills."
        color: Theme.textDim
        font.pixelSize: 14
    }

    Text {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        visible: root.count >= 3
        text: "borda = nível " + root.maxLevel
        color: Theme.textMute
        font.pixelSize: 11
    }
}
