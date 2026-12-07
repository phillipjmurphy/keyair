import QtQuick
import qs.Commons
import qs.Ui

BarWidget {
    id: root
    moduleName: "agpial.keyair"
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

    WidgetButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: "󰛩"
        tooltipText: strings.t("open")
        onPressed: function(mouseButton) {
            if (mouseButton === Qt.LeftButton)
                root.bar.run("omarchy launch or focus '^keyair$' -- gtk-launch keyair")
        }
    }
}
