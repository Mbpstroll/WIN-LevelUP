import QtQuick
import QtQuick.Layouts
import "."

// Bestiário: todos os monstros que podem ameaçar Pedravale e o que aconteceu com cada um.
// Os grupos (abas) vêm do backend, então um tipo novo de inimigo entra como mais uma aba.
GameDialog {
    id: dlg
    title: "📕  Bestiário"
    width: 740
    bodySpacing: 12
    paper: true

    property var info: ({ groups: [], defeated: 0, total: 0, captainsDefeated: 0, captainsTotal: 0, currentKey: "" })
    property string groupKey: "all"
    property string selectedKey: ""

    readonly property var group: {
        var gs = info.groups || []
        for (var i = 0; i < gs.length; i++) if (gs[i].key === groupKey) return gs[i]
        return gs.length ? gs[0] : null
    }
    readonly property var selected: {
        if (!group || !selectedKey) return null
        for (var i = 0; i < group.items.length; i++) if (group.items[i].key === selectedKey) return group.items[i]
        return null
    }

    function load() { info = backend.bestiary() }

    // Abre já na ficha do monstro pedido (ou do chefe atual). Sem grupo definido, vai pra
    // categoria do monstro; pela Vila abre em "Todos os inimigos".
    function openAt(key, group) {
        load()
        var target = key || info.currentKey || ""
        var g = group || "all"
        var gs = info.groups || []
        for (var i = 0; i < gs.length && target && !group; i++) {
            if (gs[i].key === "all") continue
            if (gs[i].key === "lord" && target !== "lorde") continue
            if (gs[i].key === "minions" && !key) continue
            for (var j = 0; j < gs[i].items.length; j++)
                if (gs[i].items[j].key === target) { g = gs[i].key; break }
        }
        groupKey = g
        selectedKey = target
        open()
        // aberto por um card (chefe ou capanga): desce até a ficha se ela ficou fora da vista
        if (key) fichaTimer.restart()
    }

    Timer {
        id: fichaTimer
        interval: 80
        onTriggered: dlg.scrollTo(ficha)
    }

    function plural(n, one, many) { return n + " " + (n === 1 ? one : many) }
    function statusColor(s) {
        return s === "defeated" ? Theme.inkSuccess
             : s === "fighting" ? Theme.inkDanger
             : s === "escaped" ? Theme.inkGold : Theme.inkMute
    }

    Connections {
        target: backend
        function onDataChanged() { if (dlg.opened) dlg.load() }
    }

    Text {
        width: parent.width
        text: dlg.info.defeated + " de " + dlg.info.total + " chefes derrotados  ·  "
              + dlg.info.captainsDefeated + " de " + dlg.info.captainsTotal + " capitães do Lorde  ·  "
              + (dlg.info.minionsDefeated || 0) + " de " + (dlg.info.minionsTotal || 0) + " capangas"
        color: Theme.inkSoft
        font.pixelSize: 13
        wrapMode: Text.WordWrap
    }

    // abas
    Flow {
        width: parent.width
        spacing: 8
        Repeater {
            model: dlg.info.groups || []
            delegate: ChoiceChip {
                required property var modelData
                objectName: "bestiaryTab_" + modelData.key
                paper: true
                accent: Theme.inkGold
                label: modelData.label
                sublabel: modelData.defeated + " de " + modelData.total
                selected: dlg.groupKey === modelData.key
                onClicked: { dlg.groupKey = modelData.key; dlg.selectedKey = "" }
            }
        }
    }

    // grade de monstros
    Flow {
        id: grid
        width: parent.width
        spacing: 8
        readonly property real cardW: (width - 3 * spacing) / 4
        Repeater {
            model: dlg.group ? dlg.group.items : []
            delegate: Rectangle {
                id: card
                required property var modelData
                readonly property bool known: modelData.revealed
                readonly property bool isSel: dlg.selectedKey === modelData.key
                objectName: "bestiaryCard_" + modelData.key
                width: grid.cardW
                height: 108
                radius: Theme.radiusSm
                // fundos claros o bastante pro verde de "Derrotado" passar no AA (≥ 4.5)
                color: isSel ? Qt.rgba(0.54, 0.26, 0.03, 0.11)
                             : (cardMouse.containsMouse ? Qt.rgba(0.36, 0.23, 0.1, 0.11) : Theme.paperDeep)
                border.color: isSel ? Theme.inkGold : Theme.paperLine
                border.width: isSel ? 2 : 1

                Column {
                    anchors.centerIn: parent
                    width: parent.width - 16
                    spacing: 4
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 44; height: 44; radius: 22
                        color: card.known ? Qt.rgba(0.36, 0.23, 0.1, 0.10) : "transparent"
                        border.color: Theme.paperLine
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: card.known ? card.modelData.icon : "?"
                            color: Theme.inkMute
                            font.pixelSize: card.known ? 24 : 22
                            font.bold: !card.known
                        }
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: card.known ? card.modelData.name : "???"
                        color: Theme.ink
                        font.pixelSize: 12
                        font.bold: true
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: card.modelData.fightingNow ? "Em combate" : card.modelData.statusLabel
                        color: dlg.statusColor(card.modelData.fightingNow ? "fighting" : card.modelData.status)
                        font.pixelSize: 11
                        font.bold: true
                        elide: Text.ElideRight
                    }
                }
                // marca de capitão do Lorde
                Text {
                    visible: card.modelData.captain && card.known
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.margins: 6
                    text: "⚑"
                    color: Theme.inkDanger
                    font.pixelSize: 13
                }
                MouseArea {
                    id: cardMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        dlg.selectedKey = card.modelData.key
                        // a ficha fica embaixo da grade: rola até ela
                        Qt.callLater(function () { dlg.scrollTo(ficha) })
                    }
                }
            }
        }
    }

    // ficha do monstro escolhido
    Rectangle {
        id: ficha
        objectName: "bestiaryDetail"
        width: parent.width
        implicitHeight: detail.implicitHeight + 24
        radius: Theme.radiusSm
        color: Theme.paperDeep
        border.color: Theme.paperLine

        ColumnLayout {
            id: detail
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.margins: 14
            spacing: 6

            Text {
                visible: !dlg.selected
                Layout.fillWidth: true
                text: "Clique num monstro pra ver a ficha dele.  ⚑ = capitão do Lorde Cinzento."
                color: Theme.inkSoft
                font.pixelSize: 13
                font.italic: true
                wrapMode: Text.WordWrap
            }

            RowLayout {
                visible: !!dlg.selected
                Layout.fillWidth: true
                spacing: 12
                Text {
                    text: dlg.selected && dlg.selected.revealed ? dlg.selected.icon : "?"
                    color: Theme.inkMute
                    font.pixelSize: 34
                    font.bold: true
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        objectName: "bestiaryName"
                        Layout.fillWidth: true
                        text: dlg.selected ? (dlg.selected.revealed ? dlg.selected.name : "???") : ""
                        color: Theme.ink
                        font.pixelSize: 16
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: !dlg.selected ? ""
                              : dlg.selected.categoryLabel
                                + (dlg.selected.captain ? "  ·  Capitão do Lorde Cinzento" : "")
                        color: Theme.inkSoft
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Repeater {
                model: {
                    var e = dlg.selected
                    if (!e) return []
                    if (e.lines) return e.lines          // capangas: o backend já manda as linhas
                    if (!e.known) {
                        if (e.isLord) return ["Ele chega quando a campanha da vila alcança o cerco (capítulo 15)."]
                        if (e.captain) return ["Você ainda não enfrentou essa criatura. Ela serve ao Lorde Cinzento: derrotar enfraquece o Lorde em 5%."]
                        return ["Você ainda não enfrentou essa criatura."]
                    }
                    var lines = []
                    if (e.timesDefeated > 0) {
                        lines.push("Derrotado " + (e.timesDefeated === 1 ? "1 vez" : e.timesDefeated + " vezes")
                                   + "  ·  primeira vitória em " + e.firstDefeated)
                        lines.push("Vitória mais rápida: " + (e.fastestWeeks === 1 ? "na primeira semana" : "na semana " + e.fastestWeeks + " de combate"))
                    }
                    if (e.fightingNow) lines.push("Em combate agora" + (e.timesDefeated > 0 ? ", de novo" : ""))
                    else if (e.status === "escaped") lines.push("Recuou sem ser derrotado")
                    lines.push(dlg.plural(e.weeks, "semana", "semanas") + " de combate  ·  " + e.damage + " de dano no total")
                    if (e.captain && e.timesDefeated > 0) lines.push("Capitão abatido: o Lorde Cinzento ficou mais fraco.")
                    return lines
                }
                delegate: Text {
                    required property var modelData
                    Layout.fillWidth: true
                    text: modelData
                    color: Theme.inkSoft
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                }
            }
        }
    }

    RowLayout {
        width: parent.width
        Item { Layout.fillWidth: true }
        GameButton { primary: false; paper: true; text: "Fechar"; onClicked: dlg.close() }
    }
}
