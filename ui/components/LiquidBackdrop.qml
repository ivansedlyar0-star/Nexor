import QtQuick
import ".."

// Pure 2x-supersampled optical Fresnel glass bezel around the whole window
Item {
    id: root
    property bool active: Theme.showSheen
    property real cornerRadius: Theme.radiusWindow

    Image {
        visible: root.active && root.width > 20 && root.height > 20
        anchors.fill: parent
        source: "image://glassrim/" + Math.round(root.width) + "/" + Math.round(root.height) + "/" + Math.round(root.cornerRadius) + "/68/14"
        smooth: true
        cache: true
    }
}
