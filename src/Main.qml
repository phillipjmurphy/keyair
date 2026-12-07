import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

ApplicationWindow {
    id: win
    required property var panel
    required property var look
    property var colors: look.colors
    readonly property color ink: colors.foreground
    readonly property color dim: Qt.alpha(ink, 0.76)
    readonly property color line: Qt.alpha(ink, 0.22)
    visible: true; title: "Key Air"
    width: 490; height: 410; minimumWidth: 360; minimumHeight: 380
    color: colors.background
    Material.theme: look.darkMode ? Material.Dark : Material.Light
    Material.accent: colors.accent
    Material.foreground: ink
    Material.background: colors.lighter_background
    font.family: "Inter"
    onActiveChanged: if (panel) panel.setActive(active && visible)
    onVisibleChanged: if (panel) panel.setActive(active && visible)
    Shortcut { sequences: [StandardKey.Refresh]; onActivated: panel.discover() }
    Shortcut { sequences: [StandardKey.Quit]; onActivated: Qt.quit() }

    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(640, win.width - 40)
        spacing: 16
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Image {
                source: "../share/keyair.svg"
                sourceSize.width: 42; sourceSize.height: 42
                Layout.preferredWidth: 42; Layout.preferredHeight: 42
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 1
                Label {
                    Layout.fillWidth: true
                    visible: panel.names.length <= 1
                    text: panel.names.length ? panel.names[0] : qsTr("Key Air")
                    elide: Text.ElideRight; textFormat: Text.PlainText
                    font.pixelSize: win.width < 420 ? 16 : 19; font.weight: Font.DemiBold; color: win.ink
                }
                ComboBox {
                    visible: panel.names.length > 1
                    Layout.fillWidth: true; model: panel.names; currentIndex: panel.selected
                    Accessible.name: qsTr("Select light")
                    onActivated: i => panel.select(i)
                }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.WordWrap; color: win.dim; font.pixelSize: 12
                    textFormat: Text.PlainText
                    text: panel.ready ? qsTr("Connected · %1").arg(panel.status) : panel.status
                }
            }
            ToolButton {
                text: "↻"; font.pixelSize: 24; implicitWidth: 40; enabled: !panel.scanning
                Accessible.name: qsTr("Refresh lights")
                ToolTip.visible: hovered; ToolTip.text: Accessible.name
                onClicked: panel.discover()
            }
        }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: content.implicitHeight + 36
            color: win.colors.lighter_background; radius: 10
            border.color: Qt.alpha(win.ink, 0.12)
            ColumnLayout {
                id: content; anchors.fill: parent; anchors.margins: 18; spacing: 15
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: qsTr("Power"); color: win.ink; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Label { text: panel.ready ? (panel.values.on ? qsTr("On") : qsTr("Off")) : "—"; color: win.dim }
                    Switch {
                        id: power; objectName: "power"; enabled: panel.ready
                        checked: panel.values.on; Accessible.name: qsTr("Power")
                        onClicked: panel.setPower(!panel.values.on)
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: win.line }
                LevelSlider {
                    objectName: "brightness"; Layout.fillWidth: true
                    title: qsTr("Brightness"); unit: "%"; reading: panel.values.brightness
                    low: 1; high: 100; increment: 1; connected: panel.ready
                    firstLabel: "1%"; lastLabel: "100%"
                    ink: win.ink; secondary: win.dim; accent: win.colors.accent; track: win.line
                    onEdited: value => panel.setBrightness(value)
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: win.line }
                LevelSlider {
                    objectName: "temperature"; Layout.fillWidth: true
                    title: qsTr("Color temperature"); unit: " K"; reading: panel.values.kelvin
                    low: 2900; high: 7000; increment: 100; temperature: true; connected: panel.ready
                    firstLabel: qsTr("Warm · 2900 K"); lastLabel: qsTr("Cool · 7000 K")
                    ink: win.ink; secondary: win.dim; accent: win.colors.accent; track: win.line
                    onEdited: value => panel.setTemperature(value)
                }
            }
        }
    }
}
