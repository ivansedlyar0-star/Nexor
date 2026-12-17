import QtQuick
import ".."

Item {
    id: root
    property bool checked: false
    signal toggled(bool value)

    implicitWidth: 46
    implicitHeight: 26
    opacity: enabled ? 1.0 : 0.45

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? Theme.statusGreen : Qt.rgba(1, 1, 1, 0.18)
        border.color: root.checked ? "transparent" : Qt.rgba(1, 1, 1, 0.15)
        border.width: 1
        Behavior on color { ColorAnimation { duration: Theme.animFast } }

        Rectangle {
            width: 20
            height: 20
            radius: 10
            y: 3
            x: root.checked ? parent.width - width - 3 : 3
            color: "#FFFFFF"
            Behavior on x { NumberAnimation { duration: Theme.animFast; easing.type: Easing.OutCubic } }
        }
    }

    MouseArea {
        anchors.fill: parent
        enabled: root.enabled
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.checked)
    }
}
