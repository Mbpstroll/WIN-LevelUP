import QtQuick
import QtQuick.Controls.Basic
import "."

// Base de todos os modais
Popup {
    id: dlg

    // Rola o corpo do diálogo até o item ficar inteiro à vista (quando o conteúdo é mais alto que a tela)
    function scrollTo(item) {
        if (!item || !scroller.interactive) return
        var top = item.mapToItem(scroller.contentItem, 0, 0).y
        var bottom = top + item.height
        var y = scroller.contentY
        if (bottom > y + scroller.height) y = bottom - scroller.height + 8
        if (top < y) y = top - 8
        scroller.contentY = Math.max(0, Math.min(y, scroller.contentHeight - scroller.height))
    }
    property string title: ""
    property int bodySpacing: 18
    property bool paper: false      // pergaminho no lugar do fundo escuro
    default property alias content: body.data

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: 520
    padding: 26
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    Overlay.modal: Rectangle { color: Theme.overlay }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160 }
            NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 200; easing.type: Easing.OutBack }
        }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 120 }
    }

    background: Item {
        Rectangle {
            anchors.fill: parent
            visible: !dlg.paper
            radius: 18
            color: Theme.surface
            border.color: Theme.borderHi
        }
        Parchment { anchors.fill: parent; visible: dlg.paper }
    }

    contentItem: Column {
        spacing: 20
        Text {
            text: dlg.title
            color: dlg.paper ? Theme.ink : Theme.text
            font.pixelSize: 22
            font.bold: true
        }
        // Corpo rolável. Em janela baixa o conteúdo passa da altura: a barra
        // de rolagem fica sempre visível e um esmaecido no pé avisa que tem mais.
        Item {
            width: dlg.availableWidth
            height: Math.min(body.implicitHeight, (dlg.parent ? dlg.parent.height : 800) - 150)
            Flickable {
                id: scroller
                anchors.fill: parent
                contentHeight: body.implicitHeight
                clip: true
                interactive: contentHeight > height + 1
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: scroller.interactive ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
                Column {
                    id: body
                    width: scroller.width - (scroller.interactive ? 14 : 0)
                    spacing: dlg.bodySpacing
                }
            }
            Rectangle {
                objectName: "dialogMoreFade"
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.rightMargin: 14
                anchors.bottom: parent.bottom
                height: 40
                visible: scroller.interactive && !scroller.atYEnd
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 1.0; color: dlg.paper ? "#f2e4c5" : Theme.surface }
                }
            }
        }
    }
}
