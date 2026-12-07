import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: row
    required property string title
    required property string unit
    required property int reading
    required property int low
    required property int high
    required property int increment
    required property string firstLabel
    required property string lastLabel
    required property bool connected
    required property color ink
    required property color secondary
    required property color accent
    required property color track
    property bool temperature: false
    signal edited(int value)
    spacing: 4
    RowLayout {
        Layout.fillWidth: true
        Label { text: row.title; color: row.ink; font.pixelSize: 17; font.weight: Font.DemiBold }
        Item { Layout.fillWidth: true }
        Label {
            objectName: row.objectName + "Value"
            text: row.connected ? Number(row.reading).toLocaleString(Qt.locale(), "f", 0) + row.unit : "—"
            color: row.ink; font.pixelSize: 21; font.weight: Font.Medium
        }
    }
    Slider {
        id: slider
        objectName: row.objectName + "Slider"
        Layout.fillWidth: true
        implicitWidth: 272
        implicitHeight: 32
        enabled: row.connected
        opacity: enabled ? 1 : 0.4
        from: row.low; to: row.high; stepSize: row.increment
        value: row.reading
        Accessible.name: row.title
        leftPadding: 10; rightPadding: 10
        snapMode: Slider.SnapAlways
        onMoved: row.edited(Math.round(value))
        background: Rectangle {
            x: slider.leftPadding; y: (slider.height - height) / 2
            width: slider.availableWidth; height: 7; radius: 3.5
            color: row.track
            gradient: row.temperature ? spectrum : null
            Gradient {
                id: spectrum; orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#ebae69" }
                GradientStop { position: 0.52; color: "#eee1cb" }
                GradientStop { position: 1; color: "#abcff3" }
            }
            Rectangle {
                visible: !row.temperature; height: parent.height
                width: slider.visualPosition * parent.width; radius: parent.radius; color: row.accent
            }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * slider.availableWidth - width / 2
            y: (slider.height - height) / 2; width: 19; height: 19; radius: 10
            color: "#fffaf3"; border.width: slider.visualFocus ? 3 : 2
            border.color: slider.visualFocus ? row.accent : "#635e57"
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Label { text: row.firstLabel; color: row.secondary; font.pixelSize: 12 }
        Item { Layout.fillWidth: true }
        Label { text: row.lastLabel; color: row.secondary; font.pixelSize: 12 }
    }
}
