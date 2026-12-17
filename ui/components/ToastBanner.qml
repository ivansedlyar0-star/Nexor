import QtQuick
import ".."

Rectangle {
    id: root
    property string message: ""
    property bool isError: false
    property bool shown: false

    height: 40
    width: Math.min(540, row.implicitWidth + 32)
    radius: 20
    color: root.isError ? Qt.rgba(0.29, 0.13, 0.13, 0.94) : Qt.rgba(0.14, 0.16, 0.19, 0.94)
    border.color: root.isError ? Theme.statusRed : Qt.rgba(1, 1, 1, 0.22)
    border.width: 1

    opacity: shown ? 1.0 : 0.0
    visible: opacity > 0.01
    transform: Translate {
        y: root.shown ? 0 : 12
        Behavior on y { NumberAnimation { duration: 190; easing.type: Easing.OutCubic } }
    }
    Behavior on opacity { NumberAnimation { duration: 180 } }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 9
        Rectangle {
            width: 8
            height: 8
            radius: 4
            color: root.isError ? Theme.statusRed : Theme.statusGreen
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            text: root.message
            font.family: Theme.fontFamily
            font.pixelSize: 13
            font.weight: Font.Medium
            color: Theme.textPrimary
            elide: Text.ElideRight
            maximumLineCount: 1
            width: Math.min(implicitWidth, 470)
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    function show(msg, err) {
        message = msg
        isError = !!err
        shown = true
        timer.restart()
    }

    Timer {
        id: timer
        interval: 3400
        onTriggered: root.shown = false
    }
}
