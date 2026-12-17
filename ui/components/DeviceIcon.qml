import QtQuick
import ".."

Item {
    id: root
    property string category: "other"
    property color bodyColor: Theme.textPrimary
    property color accentColor: Theme.accentBlue
    property bool highlighted: false
    property real iconScale: 1.0

    implicitWidth: 112
    implicitHeight: 112

    readonly property string iconName: {
        switch (category) {
        case "phone": return "smartphone"
        case "mouse": return "mouse"
        case "headphones": return "headphones"
        case "keyboard": return "keyboard"
        case "speaker": return "speaker"
        case "printer": return "printer"
        case "laptop": return "laptop"
        default: return "usb"
        }
    }

    // Minimalist frosted halo ring framing the crisp Lucide vector icon
    Rectangle {
        id: halo
        anchors.centerIn: parent
        width: Math.min(root.width, root.height) * 0.88 * root.iconScale
        height: width
        radius: width / 2
        color: root.highlighted
               ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.14)
               : Qt.rgba(1, 1, 1, 0.06)
        border.color: root.highlighted
                      ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.38)
                      : Qt.rgba(1, 1, 1, 0.12)
        border.width: 1

        Behavior on color { ColorAnimation { duration: Theme.animFast } }
        Behavior on border.color { ColorAnimation { duration: Theme.animFast } }

        Icon {
            anchors.centerIn: parent
            width: parent.width * 0.50
            height: width
            name: root.iconName
            color: root.bodyColor
            strokeWidth: 1.45
        }
    }
}
