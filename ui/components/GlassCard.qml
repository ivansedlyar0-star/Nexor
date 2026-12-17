import QtQuick
import ".."

Item {
    id: root
    property string category: "other"
    property string title: ""
    property string subtitle: ""
    property int batteryPercent: -1
    property bool batteryCharging: false
    property bool connected: true
    property bool focused: false
    property bool pinned: false
    property bool horizontal: false
    signal clicked()
    signal hovered()
    signal pinToggled()

    width: horizontal ? 468 : 210
    height: horizontal ? 120 : 292
    opacity: root.connected ? 1.0 : 0.60

    HoverHandler {
        id: hh
        onHoveredChanged: if (hovered) root.hovered()
    }

    // Subtle elevation drop shadow under focused glass card
    Rectangle {
        visible: root.focused
        anchors.fill: parent
        anchors.topMargin: 4
        anchors.bottomMargin: -4
        radius: Theme.radiusCard
        color: Qt.rgba(0, 0, 0, 0.22)
    }

    // Crystal-clear translucent optical glass body
    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusCard
        color: {
            if (Theme.styleName === "material_you" || Theme.styleName === "custom" || Theme.styleName === "system") {
                let a = Qt.color(Theme.accentBlue)
                return root.focused
                       ? Qt.rgba(a.r * 0.45 + 0.14, a.g * 0.45 + 0.14, a.b * 0.45 + 0.14, 0.28)
                       : Qt.rgba(0.10, 0.12, 0.14, 0.26)
            }
            if (Theme.styleName === "graphite") {
                return root.focused ? Qt.rgba(1, 1, 1, 0.15) : Qt.rgba(1, 1, 1, 0.08)
            }
            return root.focused ? Qt.rgba(1, 1, 1, 0.19) : Qt.rgba(1, 1, 1, 0.085)
        }
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    // 2x-supersampled diagonal Fresnel specular glass rim stroke (exact Screenshot 3 feel!)
    Image {
        anchors.fill: parent
        source: "image://glassrim/" + Math.round(root.width) + "/" + Math.round(root.height) + "/" + Theme.radiusCard + "/" + (root.focused ? 96 : 48) + "/" + (root.focused ? 16 : 11)
        smooth: true
        cache: true
    }

    // ── VERTICAL / STANDARD CARD CONTENT ───────────────────────────────
    Item {
        anchors.fill: parent
        visible: !root.horizontal

        Rectangle {
            width: 8; height: 8; radius: 4
            anchors.top: parent.top; anchors.topMargin: 19
            anchors.left: parent.left; anchors.leftMargin: 19
            color: root.connected ? Theme.statusGreen : Qt.rgba(1, 1, 1, 0.32)
        }

        Row {
            visible: root.batteryPercent >= 0
            anchors.top: parent.top; anchors.topMargin: 14
            anchors.right: parent.right; anchors.rightMargin: 16
            spacing: 5
            Text {
                text: root.batteryPercent + "%"
                font.family: Theme.fontFamily
                font.pixelSize: 12
                font.weight: Font.DemiBold
                color: root.batteryPercent <= 20 ? Theme.statusRed : Theme.textSecondary
                anchors.verticalCenter: parent.verticalCenter
            }
            BatteryPill {
                compact: true
                percent: root.batteryPercent
                charging: root.batteryCharging
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        DeviceIcon {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -18
            width: 118; height: 118
            category: root.category
            highlighted: root.focused
            bodyColor: root.focused ? "#FFFFFF" : Theme.textPrimary
            accentColor: Theme.accentBlue
        }

        Column {
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.margins: 18
            spacing: 3
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                text: root.title; elide: Text.ElideRight
                font.family: Theme.fontFamily; font.pixelSize: 16; font.weight: Font.Bold
                color: Theme.textPrimary
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                text: root.subtitle; elide: Text.ElideRight
                font.family: Theme.fontFamily; font.pixelSize: 12; font.weight: Font.Medium
                color: Theme.textSecondary
            }
        }
    }

    // ── HORIZONTAL CARD CONTENT (for Vertical Revolver) ────────────────
    Row {
        anchors.fill: parent
        anchors.leftMargin: 22; anchors.rightMargin: 24
        spacing: 20
        visible: root.horizontal

        DeviceIcon {
            anchors.verticalCenter: parent.verticalCenter
            width: 78; height: 78
            category: root.category
            highlighted: root.focused
            bodyColor: root.focused ? "#FFFFFF" : Theme.textPrimary
            accentColor: Theme.accentBlue
        }

        Column {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - 190
            spacing: 4
            Row {
                spacing: 8
                Rectangle {
                    width: 8; height: 8; radius: 4
                    anchors.verticalCenter: parent.verticalCenter
                    color: root.connected ? Theme.statusGreen : Qt.rgba(1, 1, 1, 0.32)
                }
                Text {
                    text: root.title
                    font.family: Theme.fontFamily; font.pixelSize: 17; font.weight: Font.Bold
                    color: Theme.textPrimary; elide: Text.ElideRight
                    width: Math.min(implicitWidth, 236)
                }
            }
            Text {
                text: root.subtitle
                font.family: Theme.fontFamily; font.pixelSize: 12
                color: Theme.textSecondary; elide: Text.ElideRight
                width: parent.width
            }
        }

        Column {
            visible: root.batteryPercent >= 0
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4
            BatteryPill {
                compact: true; percent: root.batteryPercent; charging: root.batteryCharging
                anchors.horizontalCenter: parent.horizontalCenter
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.batteryPercent + "%"
                font.family: Theme.fontFamily; font.pixelSize: 13; font.weight: Font.DemiBold
                color: root.batteryPercent <= 20 ? Theme.statusRed : Theme.textPrimary
            }
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
        onPressAndHold: root.pinToggled()
        onWheel: function(wheel) { wheel.accepted = false }
    }
}
