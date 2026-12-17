import QtQuick
import ".."

Rectangle {
    id: root
    property bool discovering: false
    property int progress: 0
    property string statusText: "Подготовка…"
    property var devices: []
    signal finishRequested()

    radius: Theme.radiusWindow
    color: Qt.rgba(0.11, 0.12, 0.14, 0.96)

    Column {
        anchors.centerIn: parent
        width: Math.min(540, parent.width - 64)
        spacing: 22

        // Pulsing ring badge
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 84
            height: 84
            Rectangle {
                id: pulse
                anchors.centerIn: parent
                width: 84
                height: 84
                radius: 42
                color: "transparent"
                border.color: Theme.accentBlue
                border.width: 2
                opacity: 0.4
                SequentialAnimation on scale {
                    running: root.discovering
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.85; to: 1.25; duration: 950; easing.type: Easing.OutQuad }
                    NumberAnimation { from: 1.25; to: 0.85; duration: 950; easing.type: Easing.InQuad }
                }
            }
            Image {
                anchors.centerIn: parent
                width: 60
                height: 60
                source: "../assets/nexor.svg"
                sourceSize.width: 120
                sourceSize.height: 120
                smooth: true
                opacity: root.discovering ? 0.92 : 1.0
                Behavior on opacity { NumberAnimation { duration: 220 } }
            }
        }

        Column {
            width: parent.width
            spacing: 6
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: root.discovering ? "Nexor ищет ваши устройства…" : "Устройства найдены"
                font.family: Theme.fontFamily
                font.pixelSize: 24
                font.weight: Font.Bold
                color: Theme.textPrimary
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: root.statusText
                font.family: Theme.fontFamily
                font.pixelSize: 13
                color: Theme.textSecondary
            }
        }

        // Sleek progress bar
        Rectangle {
            width: parent.width
            height: 6
            radius: 3
            color: Qt.rgba(1, 1, 1, 0.12)
            Rectangle {
                height: parent.height
                radius: 3
                color: root.discovering ? Theme.accentBlue : Theme.statusGreen
                width: parent.width * Math.max(0, Math.min(100, root.progress)) / 100
                Behavior on width { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
            }
        }

        // Found device preview chips
        Flow {
            width: parent.width
            spacing: 8
            visible: root.devices.length > 0
            Repeater {
                model: root.devices
                Rectangle {
                    height: 30
                    width: devChip.implicitWidth + 20
                    radius: 15
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Text {
                        id: devChip
                        anchors.centerIn: parent
                        text: modelData.name + (modelData.batteryPercent >= 0 ? (" • " + modelData.batteryPercent + "%") : "")
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        color: Theme.textPrimary
                    }
                }
            }
        }

        // Continue button
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !root.discovering
            width: 186
            height: 44
            radius: 22
            color: goMa.containsMouse ? "#FFFFFF" : Theme.pillActive
            Text {
                anchors.centerIn: parent
                text: "Открыть Nexor"
                font.family: Theme.fontFamily
                font.pixelSize: 14
                font.weight: Font.DemiBold
                color: Theme.textInverse
            }
            MouseArea {
                id: goMa
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.finishRequested()
            }
        }
    }
}
