import QtQuick
import org.kde.kirigami as Kirigami
import HypeSettings

// Значок
Item {
    id: root
    property var source
    property string fallback: ""
    property color tint: Theme.subtext
    readonly property bool symbolic: typeof source === "string" && source.endsWith("-symbolic")

    implicitWidth: 20
    implicitHeight: 20

    Kirigami.Icon {
        anchors.fill: parent
        source: root.symbolic ? System.iconSource(root.source) : root.source
        fallback: root.fallback
        color: root.tint
        isMask: root.symbolic
        roundToIconSize: false
    }
}
