import QtQuick

Item {
    id: root
    property string name: "settings"
    property color color: "#F4F6FA"
    property real strokeWidth: 1.75
    property int iconSize: 20

    implicitWidth: iconSize
    implicitHeight: iconSize

    function _hexNoHash(c) {
        let s = c.toString().replace("#", "")
        // Qt QML color.toString() returns #aarrggbb when alpha < 1
        if (s.length === 8) s = s.substring(2)
        return s.toUpperCase()
    }

    Image {
        anchors.fill: parent
        source: "image://lucide/" + root.name + "/" + root._hexNoHash(root.color) + "/" + root.strokeWidth
        sourceSize.width: Math.max(24, Math.round(root.width * 2))
        sourceSize.height: Math.max(24, Math.round(root.height * 2))
        smooth: true
        fillMode: Image.PreserveAspectFit
    }
}
