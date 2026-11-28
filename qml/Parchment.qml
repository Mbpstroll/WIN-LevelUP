import QtQuick
import "."

// Folha de pergaminho: papel com textura, bordas envelhecidas e moldura.
// Use como background de modais (ou atrás de qualquer conteúdo).
Item {
    Image {
        anchors.fill: parent
        anchors.margins: 2
        source: "../assets/textures/parchment.png"
        fillMode: Image.Tile
    }
    // laterais um pouco mais escuras, como papel envelhecido
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(0.45, 0.28, 0.1, 0.16) }
            GradientStop { position: 0.06; color: "transparent" }
            GradientStop { position: 0.94; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0.45, 0.28, 0.1, 0.16) }
        }
    }
    // topo e base envelhecidos
    Rectangle {
        anchors.fill: parent
        anchors.margins: 3
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.45, 0.28, 0.1, 0.10) }
            GradientStop { position: 0.12; color: "transparent" }
            GradientStop { position: 0.88; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0.45, 0.28, 0.1, 0.16) }
        }
    }
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        radius: 3
        border.color: "#4a2e17"
        border.width: 3
    }
    // moldura interna
    Rectangle {
        anchors.fill: parent
        anchors.margins: 8
        radius: 2
        color: "transparent"
        border.color: Qt.rgba(0.42, 0.29, 0.17, 0.45)
        border.width: 1
    }
}
