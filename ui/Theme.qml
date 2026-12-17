pragma Singleton
import QtQuick

QtObject {
    readonly property string fontFamily: "Inter"
    readonly property string monoFamily: "JetBrainsMono Nerd Font"

    // Reactive theme state (updated by Theme.applyTokens from Python ThemeEngine)
    property string styleName: "liquid_glass"
    property string styleSource: "2026 Frosted"
    property bool showSheen: true

    property color windowTint: "#181C23"
    property color cardTint: "#DCE6F5"
    property color cardRest: Qt.rgba(0.86, 0.90, 0.96, 0.11)
    property color cardHover: Qt.rgba(0.88, 0.92, 0.98, 0.16)
    property color cardSelected: Qt.rgba(0.90, 0.94, 1.0, 0.21)
    property color moduleBg: Qt.rgba(1, 1, 1, 0.08)
    property color moduleHover: Qt.rgba(1, 1, 1, 0.13)
    property color pillBg: Qt.rgba(1, 1, 1, 0.10)
    property color pillActive: Qt.rgba(0.96, 0.97, 0.99, 0.94)

    property color glassBorder: Qt.rgba(1, 1, 1, 0.16)
    property color hairline: Qt.rgba(1, 1, 1, 0.10)
    property color focusRing: Qt.rgba(1, 1, 1, 0.92)

    property color textPrimary: "#F5F8FC"
    property color textSecondary: Qt.rgba(0.94, 0.96, 0.99, 0.68)
    property color textMuted: Qt.rgba(0.94, 0.96, 0.99, 0.44)
    property color textInverse: "#121519"

    property color accentBlue: "#A8C9FF"
    property color statusGreen: "#6BD99A"
    property color statusAmber: "#F5C46B"
    property color statusRed: "#F27979"

    // Radii (configurable: soft | medium | sharp)
    property int radiusWindow: 30
    property int radiusCard: 26
    property int radiusModule: 20
    property int radiusPill: 14

    readonly property int animFast: 150
    readonly property int animNormal: 260

    function applyTokens(tokens, cornerStyle, sheenEnabled) {
        if (tokens && tokens.accent) {
            styleName = String(tokens.style || "liquid_glass")
            styleSource = String(tokens.source || "")
            accentBlue = tokens.accent
            windowTint = tokens.windowBg || "#181C23"
            cardTint = tokens.cardTint || "#DCE6F5"
            textPrimary = tokens.textPrimary || "#F5F8FC"
            statusRed = tokens.statusRed || "#F27979"

            let isLiquid = (styleName === "liquid_glass")
            let isMat = (styleName === "material_you" || styleName === "system" || styleName === "custom")
            let c = Qt.color(cardTint)
            let a = Qt.color(accentBlue)
            cardRest = isLiquid
                ? Qt.rgba(c.r, c.g, c.b, 0.10)
                : (isMat ? Qt.rgba(c.r, c.g, c.b, 0.42) : Qt.rgba(1, 1, 1, 0.08))
            cardHover = isLiquid
                ? Qt.rgba(c.r, c.g, c.b, 0.15)
                : (isMat ? Qt.rgba(c.r, c.g, c.b, 0.56) : Qt.rgba(1, 1, 1, 0.13))
            cardSelected = isLiquid
                ? Qt.rgba(c.r, c.g, c.b, 0.21)
                : (isMat ? Qt.rgba(a.r, a.g, a.b, 0.22) : Qt.rgba(1, 1, 1, 0.17))

            focusRing = (isMat) ? Qt.rgba(a.r, a.g, a.b, 0.96) : Qt.rgba(1, 1, 1, 0.92)
            glassBorder = isMat ? Qt.rgba(a.r, a.g, a.b, 0.28) : Qt.rgba(1, 1, 1, 0.18)
            pillActive = isMat ? accentBlue : Qt.rgba(0.96, 0.97, 0.99, 0.94)
            textInverse = "#111518"
            moduleBg = isMat ? Qt.rgba(c.r, c.g, c.b, 0.36) : Qt.rgba(1, 1, 1, 0.075)
            moduleHover = isMat ? Qt.rgba(c.r, c.g, c.b, 0.50) : Qt.rgba(1, 1, 1, 0.125)
        }
        showSheen = (sheenEnabled !== undefined) ? !!sheenEnabled : true

        let cs = String(cornerStyle || "soft")
        if (cs === "sharp") {
            radiusWindow = 14
            radiusCard = 12
            radiusModule = 10
            radiusPill = 8
        } else if (cs === "medium") {
            radiusWindow = 22
            radiusCard = 18
            radiusModule = 14
            radiusPill = 11
        } else {
            radiusWindow = 32
            radiusCard = 28
            radiusModule = 20
            radiusPill = 14
        }
    }
}
