import QtQuick
import QtQuick.Dialogs
import QtQuick.Effects
import HypeSettings

// Сетка обоев
Item {
    id: grid
    readonly property var bg: GSettingsHub.schema("org.gnome.desktop.background")
    readonly property bool available: bg.valid
    readonly property string currentUri: bg.revision >= 0 ? bg.value(Theme.dark ? "picture-uri-dark" : "picture-uri") : ""
    // Растёт, когда обои добавили или удалили
    property int revision: 0
    readonly property var all: revision >= 0 ? System.wallpapers() : []
    // Свои обои — первыми, сразу за плиткой «Своя картинка»
    readonly property var files: {
        const list = all.filter(f => !/-dark\.[a-z]+$/.test(f) || !all.includes(f.replace(/-dark(\.[a-z]+)$/, "-light$1")))
        const own = list.filter(f => System.isUserWallpaper(f))
        return own.concat(list.filter(f => !own.includes(f)))
    }
    property string error: ""

    width: parent ? parent.width : 0
    implicitHeight: flow.implicitHeight + 32 + (errorText.visible ? errorText.height + 8 : 0)
    height: implicitHeight

    function apply(path) {
        const uri = "file://" + path
        let dark = uri
        const twin = path.replace(/-light(\.[a-z]+)$/, "-dark$1")
        if (twin !== path && all.includes(twin))
            dark = "file://" + twin
        bg.setValue("picture-uri", uri)
        bg.setValue("picture-uri-dark", dark)
    }

    // Добавить картинки и поставить последнюю
    function add(urls) {
        let last = ""
        let failed = 0
        for (const url of urls) {
            const path = System.addWallpaper(url)
            if (path)
                last = path
            else
                failed++
        }
        error = failed ? qsTr("Only pictures can be wallpapers: PNG, JPEG, WebP, SVG…") : ""
        if (last) {
            revision++
            apply(last)
        }
    }

    function remove(path) {
        const current = currentUri === "file://" + path
        if (!System.removeWallpaper(path))
            return
        revision++
        if (current && files.length)
            apply(files[0])
    }

    Flow {
        id: flow
        x: 16
        y: 16
        width: parent.width - 32
        spacing: 12

        // «Своя картинка»
        Item {
            id: addTile
            width: Math.floor((flow.width - 2 * flow.spacing) / 3)
            height: width * 0.62
            Rectangle {
                anchors.fill: parent
                radius: 12
                color: addMouse.containsMouse || drop.containsDrag ? Theme.hover : "transparent"
                border.width: 2
                border.color: drop.containsDrag ? Theme.accent : Theme.divider
                Behavior on color { ColorAnimation { duration: Theme.fast } }
            }
            Column {
                anchors.centerIn: parent
                width: parent.width - 16
                spacing: 6
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 36; height: 36; radius: 18
                    color: Theme.tonal
                    SymbolIcon {
                        anchors.centerIn: parent
                        source: "list-add-symbolic"
                        tint: Theme.tonalText
                    }
                }
                Text {
                    width: parent.width
                    text: qsTr("Your picture…")
                    color: Theme.text
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                }
            }
            MouseArea {
                id: addMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Choose your own picture")
                onClicked: fileDialog.open()
            }
        }

        Repeater {
            model: grid.files
            delegate: Item {
                id: tile
                required property string modelData
                readonly property bool own: grid.revision >= 0 && System.isUserWallpaper(modelData)
                readonly property bool selected: {
                    const uri = "file://" + modelData
                    return grid.currentUri === uri
                        || grid.currentUri === "file://" + modelData.replace(/-light(\.[a-z]+)$/, "-dark$1")
                }
                width: Math.floor((flow.width - 2 * flow.spacing) / 3)
                height: width * 0.62
                // Картинку не открыть
                visible: image.status !== Image.Error

                // Подложка, пока картинка грузится
                Rectangle {
                    anchors.fill: parent
                    radius: 12
                    color: Theme.divider
                    opacity: image.status === Image.Ready ? 0 : 0.5
                    Behavior on opacity { NumberAnimation { duration: 150 } }
                }

                Rectangle {
                    id: mask
                    anchors.fill: parent
                    radius: 12
                    visible: false
                    layer.enabled: true
                }
                Image {
                    id: image
                    anchors.fill: parent
                    source: "file://" + tile.modelData
                    sourceSize.width: 360
                    sourceSize.height: 240
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    layer.enabled: true
                    layer.effect: MultiEffect {
                        maskEnabled: true
                        maskSource: mask
                    }
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 12
                    color: "transparent"
                    border.width: tile.selected ? 3 : (tileMouse.containsMouse ? 2 : 0)
                    border.color: tile.selected ? Theme.accent : Theme.divider
                }
                Rectangle {
                    visible: tile.selected
                    width: 24; height: 24; radius: 12
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 8
                    color: Theme.accent
                    SymbolIcon {
                        anchors.centerIn: parent
                        source: "object-select-symbolic"
                        tint: Theme.accentText
                        width: 14; height: 14
                    }
                }
                MouseArea {
                    id: tileMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: grid.apply(tile.modelData)
                }
                // Свои обои можно убрать
                Rectangle {
                    visible: tile.own && (tileMouse.containsMouse || removeMouse.containsMouse)
                    width: 24; height: 24; radius: 12
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.margins: 8
                    color: removeMouse.containsMouse ? Theme.danger : Qt.rgba(0, 0, 0, 0.55)
                    SymbolIcon {
                        anchors.centerIn: parent
                        source: "window-close-symbolic"
                        tint: "#ffffff"
                        width: 14; height: 14
                    }
                    MouseArea {
                        id: removeMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: qsTr("Remove this wallpaper")
                        onClicked: grid.remove(tile.modelData)
                    }
                }
            }
        }
    }

    Text {
        id: errorText
        visible: grid.error !== ""
        x: 16
        y: flow.y + flow.height + 8
        width: parent.width - 32
        text: grid.error
        color: Theme.danger
        font.pixelSize: 13
        wrapMode: Text.Wrap
    }

    // Картинки можно перетащить из «Файлов» прямо на сетку
    DropArea {
        id: drop
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: event => {
            if (event.hasUrls) {
                grid.add(event.urls)
                event.acceptProposedAction()
            }
        }
    }

    FileDialog {
        id: fileDialog
        title: qsTr("Your wallpaper")
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTr("Pictures (*.png *.jpg *.jpeg *.webp *.svg *.jxl *.avif)")]
        onAccepted: grid.add(selectedFiles)
    }
}
