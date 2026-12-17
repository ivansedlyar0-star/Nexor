import QtQuick
import ".."

Item {
    id: root
    // options: [{ label: "...", value: "..." }]
    property var options: []
    property string currentValue: ""
    property bool compact: false
    signal selected(string value)

    implicitHeight: compact ? 36 : 42
    implicitWidth: row.implicitWidth + 10

    readonly property int activeIndex: {
        for (let i = 0; i < options.length; i++) {
            if (String(options[i].value) === root.currentValue) return i
        }
        return -1
    }

    function updateIndicator() {
        if (activeIndex < 0 || activeIndex >= rep.count) {
            droplet.visible = false
            return
        }
        let item = rep.itemAt(activeIndex)
        if (!item) return
        droplet.visible = true
        droplet.targetX = row.x + item.x
        droplet.targetW = item.width
    }

    onActiveIndexChanged: updateIndicator()
    onOptionsChanged: Qt.callLater(updateIndicator)
    onWidthChanged: Qt.callLater(updateIndicator)
    Component.onCompleted: Qt.callLater(updateIndicator)

    // ── OUTER OPTICAL GLASS CAPSULE (crystal-clear fill + 2x Fresnel rim!) ──
    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: Qt.rgba(1, 1, 1, Theme.styleName === "graphite" ? 0.05 : 0.08)
    }

    // Pixel-perfect 2x-supersampled diagonal specular rim stroke (zero corner artifacts!)
    Image {
        anchors.fill: parent
        source: "image://glassrim/" + Math.max(24, Math.round(root.width)) + "/" + Math.max(24, Math.round(root.height)) + "/" + Math.round(root.height / 2) + "/76/13"
        smooth: true
        cache: true
    }

    // ── TRANSLUCENT SLIDING GLASS LENS THUMB (Screenshot 3 exact look!) ─────
    Item {
        id: droplet
        property real targetX: 4
        property real targetW: 72
        x: targetX
        y: 3
        width: targetW
        height: root.height - 6
        visible: false

        Behavior on x { SpringAnimation { spring: 5.0; damping: 0.39; mass: 0.38 } }
        Behavior on width { SpringAnimation { spring: 5.0; damping: 0.41; mass: 0.38 } }

        // Subtle contact depth shadow under lens
        Rectangle {
            anchors.fill: parent
            anchors.topMargin: 1
            anchors.bottomMargin: -1
            radius: height / 2
            color: Qt.rgba(0, 0, 0, 0.16)
        }

        // Translucent frosted lens fill (lets wallpaper shine straight through!)
        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: {
                if (Theme.styleName === "material_you" || Theme.styleName === "custom" || Theme.styleName === "system") {
                    let a = Qt.color(Theme.accentBlue)
                    return Qt.rgba(a.r, a.g, a.b, 0.28)
                }
                return Qt.rgba(1, 1, 1, 0.20)
            }
        }

        // 2x-supersampled bright diagonal Fresnel rim on the sliding lens
        Image {
            anchors.fill: parent
            source: "image://glassrim/" + Math.max(24, Math.round(droplet.width)) + "/" + Math.max(24, Math.round(droplet.height)) + "/" + Math.round(droplet.height / 2) + "/94/14"
            smooth: true
            cache: true
        }
    }

    // ── OPTION LABELS ────────────────────────────────────────────────────────
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        onXChanged: Qt.callLater(root.updateIndicator)
        onWidthChanged: Qt.callLater(root.updateIndicator)

        Repeater {
            id: rep
            model: root.options
            delegate: Item {
                required property var modelData
                required property int index
                readonly property bool isSelected: index === root.activeIndex

                width: Math.max(root.compact ? 64 : 86, lbl.implicitWidth + (root.compact ? 24 : 30))
                height: root.height - 6

                onXChanged: if (isSelected) root.updateIndicator()
                onWidthChanged: if (isSelected) root.updateIndicator()

                Rectangle {
                    anchors.fill: parent
                    radius: height / 2
                    color: (!isSelected && optMa.containsMouse) ? Qt.rgba(1, 1, 1, 0.08) : "transparent"
                    Behavior on color { ColorAnimation { duration: 120 } }
                }

                Text {
                    id: lbl
                    anchors.centerIn: parent
                    text: modelData.label
                    font.family: Theme.fontFamily
                    font.pixelSize: root.compact ? 12 : 13
                    font.weight: isSelected ? Font.DemiBold : Font.Medium
                    color: isSelected ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.72)
                    Behavior on color { ColorAnimation { duration: 150 } }
                }

                MouseArea {
                    id: optMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.selected(String(modelData.value))
                }
            }
        }
    }
}
