import QtQuick
import ".."

Item {
    id: root
    property int percent: -1
    property bool charging: false
    property bool compact: false

    implicitWidth: compact ? 54 : 112
    implicitHeight: compact ? 24 : 76

    readonly property color fillColor: {
        if (percent < 0) return Qt.rgba(1, 1, 1, 0.25)
        if (charging) return Theme.statusGreen
        if (percent <= 20) return Theme.statusRed
        if (percent <= 40) return Theme.statusAmber
        return "#F4F6FA"
    }

    Column {
        anchors.centerIn: parent
        spacing: root.compact ? 0 : 8

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: root.compact ? 2 : 4

            Rectangle {
                width: root.compact ? 32 : 90
                height: root.compact ? 16 : 42
                radius: root.compact ? 5 : 11
                color: Qt.rgba(0, 0, 0, 0.22)
                border.color: Qt.rgba(1, 1, 1, 0.85)
                border.width: root.compact ? 1.5 : 2.5

                Rectangle {
                    id: bar
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.margins: root.compact ? 2.5 : 4.5
                    radius: root.compact ? 2.5 : 6.5
                    color: root.fillColor
                    width: root.percent < 0 ? 0 : Math.max(4, (parent.width - (root.compact ? 5 : 9)) * Math.min(100, root.percent) / 100)

                    Behavior on width {
                        NumberAnimation { duration: 300; easing.type: Easing.OutCubic }
                    }
                }

                Text {
                    visible: !root.compact && root.charging
                    anchors.centerIn: parent
                    text: "⚡"
                    font.pixelSize: 16
                    color: root.percent > 45 ? "#14161A" : "#FFFFFF"
                }
            }

            // Battery nub
            Rectangle {
                width: root.compact ? 3 : 7
                height: root.compact ? 7 : 18
                radius: root.compact ? 1.5 : 3
                color: Qt.rgba(1, 1, 1, 0.85)
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        Text {
            visible: !root.compact
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.percent >= 0 ? (root.percent + "%" + (root.charging ? " • зарядка" : "")) : "Нет данных"
            font.family: Theme.fontFamily
            font.pixelSize: 22
            font.weight: Font.DemiBold
            color: Theme.textPrimary
        }
    }
}
