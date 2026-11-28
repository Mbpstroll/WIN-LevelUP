import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

Item {
    id: page
    signal newSkillRequested()
    signal editSkillRequested(var skill)
    signal xraySkillRequested(var skill)
    signal missionsSkillRequested(var skill)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 32
        spacing: 20

        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                spacing: 4
                Text { text: "Skills"; color: Theme.text; font.pixelSize: 30; font.bold: true }
                Text {
                    text: backend.skills.length + " atributos em evolução"
                    color: Theme.textDim; font.pixelSize: 14
                }
            }
            Item { Layout.fillWidth: true }
            GameButton {
                text: "+  Nova skill"
                onClicked: page.newSkillRequested()
            }
        }

        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentHeight: grid.y + grid.height + 20
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            GridLayout {
                id: grid
                y: 12           // espaço pro selo "Enferrujando", que fica na borda de cima do card
                width: flick.width - 12
                columns: Math.max(1, Math.floor(width / 300))
                columnSpacing: 16
                rowSpacing: 16

                Repeater {
                    model: backend.skills
                    delegate: SkillCard {
                        required property var modelData
                        Layout.fillWidth: true
                        skill: modelData
                        onEditRequested: page.editSkillRequested(modelData)
                        onXrayRequested: page.xraySkillRequested(modelData)
                        onMissionsRequested: page.missionsSkillRequested(modelData)
                    }
                }
            }
        }
    }
}
