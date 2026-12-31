import QtQuick
import QtQuick.Controls as QQC2
import HypeSettings

// Окно «Настроек» целиком
Rectangle {
    id: root
    property string initialPage
    property string initialKcm
    property string initialSearch

    property string currentPage: "network"
    // Открытый из строки модуль KDE
    property string openedKcm: ""
    property var pendingNavigation: null

    readonly property var page: Catalog.page(currentPage)
    readonly property string activeKcm: openedKcm || page.kcm || ""
    readonly property bool searching: titleBar.searchText.trim().length > 0
    property bool dropDismissed: false
    readonly property bool dropShown: (searching && !dropDismissed) || coach.wandering

    color: Theme.window
    border.width: appWindow.frameless && !appWindow.maximized && !System.inHypeDE ? 1 : 0
    border.color: Theme.dark ? "#3c3d42" : "#d5dae3"

    Component.onCompleted: {
        if (initialPage)
            currentPage = Catalog.page(initialPage).id
        if (initialKcm)
            openKcm(initialKcm)
        titleBar.searchText = initialSearch
    }

    Connections {
        target: appWindow
        function onPageRequested(page, kcm) {
            titleBar.searchText = ""
            navigate(page || root.currentPage, kcm)
        }
        function onSearchRequested(text) {
            titleBar.searchText = text
            titleBar.focusSearch()
        }
    }

    SearchCoach {
        id: coach
        query: titleBar.searchText
        found: results.results.length
    }

    // Найденное: страница, модуль KDE, строка или совет со ссылкой на строку
    function openResult(result) {
        const place = result.kind === "tip" ? Catalog.locate(result.tip.target)
                    : result.kind === "row" && !result.kcm ? result : null
        titleBar.searchText = ""
        coach.reset()
        if (!place)
            return navigate(result.page, result.kcm)
        navigate(place.page, "")
        pageView.reveal({ page: place.page, section: place.section, row: place.row })
    }

    // Переходы с проверкой несохранённых изменений модуля

    function navigate(pageId, kcm) {
        if (KcmHost.needsSave) {
            pendingNavigation = { page: pageId, kcm: kcm || "" }
            return
        }
        doNavigate(pageId, kcm)
    }

    // История переходов для кнопок мыши «назад/вперёд» и Alt+←/→
    property var backStack: []
    property var forwardStack: []
    property bool historyMove: false

    function doNavigate(pageId, kcm) {
        const target = Catalog.page(pageId).id
        if (!historyMove && (target !== currentPage || (kcm || "") !== openedKcm)) {
            backStack = backStack.concat([{ page: currentPage, kcm: openedKcm }]).slice(-50)
            forwardStack = []
        }
        historyMove = false
        currentPage = target
        openedKcm = kcm || ""
        if (!activeKcm)
            KcmHost.close()
    }

    function historyBack() {
        if (searching) {
            titleBar.searchText = ""
            return
        }
        if (backStack.length === 0)
            return
        const to = backStack[backStack.length - 1]
        backStack = backStack.slice(0, -1)
        forwardStack = forwardStack.concat([{ page: currentPage, kcm: openedKcm }])
        historyMove = true
        navigate(to.page, to.kcm)
    }

    function historyForward() {
        if (forwardStack.length === 0)
            return
        const to = forwardStack[forwardStack.length - 1]
        forwardStack = forwardStack.slice(0, -1)
        backStack = backStack.concat([{ page: currentPage, kcm: openedKcm }])
        historyMove = true
        navigate(to.page, to.kcm)
    }

    // Боковые кнопки мыши
    MouseArea {
        anchors.fill: parent
        z: 1000
        acceptedButtons: Qt.BackButton | Qt.ForwardButton
        onPressed: mouse => {
            if (mouse.button === Qt.BackButton)
                root.historyBack()
            else
                root.historyForward()
        }
    }

    Shortcut {
        sequences: ["Alt+Left", StandardKey.Back]
        onActivated: root.historyBack()
    }

    Shortcut {
        sequences: ["Alt+Right", StandardKey.Forward]
        onActivated: root.historyForward()
    }

    function openKcm(kcm) {
        navigate(currentPage, kcm)
    }

    function goBack() {
        navigate(currentPage, "")
    }

    // Раскладка

    TitleBar {
        id: titleBar
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        pageTitle: root.page ? root.page.title : ""
        onSearchAccepted: results.activateCurrent()
        onSearchMoved: step => results.move(step)
        onSearchTapped: root.dropDismissed = false
        onSearchTextChanged: root.dropDismissed = false
    }

    // Навигация лежит на своей скруглённой панели
    Rectangle {
        anchors.fill: nav
        anchors.leftMargin: 8
        anchors.rightMargin: 4
        anchors.bottomMargin: -8
        radius: 20
        color: Theme.dark ? "transparent" : Theme.surface
    }

    ListView {
        id: nav
        anchors.top: titleBar.bottom
        anchors.bottom: supportCard.top
        anchors.bottomMargin: 16
        anchors.left: parent.left
        width: root.width > 960 ? Theme.navWidth : 232
        topMargin: 8
        spacing: 2
        clip: true
        model: Catalog.pages
        boundsBehavior: Flickable.StopAtBounds
        QQC2.ScrollBar.vertical: ThinScrollBar {}
        // Выделение — «пилюля», которая плавно переезжает к выбранному пункту
        currentIndex: Catalog.pages.findIndex(p => p.id === root.currentPage)
        highlightFollowsCurrentItem: true
        highlightMoveDuration: Theme.normal
        highlightMoveVelocity: -1
        highlightResizeDuration: 0
        highlight: Item {
            Rectangle {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 12
                radius: 16
                color: Theme.accent
            }
        }
        delegate: NavItem {
            required property var modelData
            width: ListView.view.width
            title: modelData.title
            subtitle: modelData.subtitle || ""
            iconName: modelData.icon
            selected: modelData.id === root.currentPage
            onClicked: {
                titleBar.searchText = ""
                if (modelData.id !== root.currentPage)
                    coach.visited()
                root.navigate(modelData.id, "")
            }
        }
    }

    // Карточка «Support Me!» под меню разделов
    SupportCard {
        id: supportCard
        room: root.height - titleBar.height >= nav.contentHeight + nav.topMargin + 160
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        width: nav.width
    }

    Rectangle {
        anchors.fill: content
        radius: 24
        color: Theme.pane
    }

    Item {
        id: content
        anchors.top: titleBar.bottom
        anchors.bottom: parent.bottom
        anchors.left: nav.right
        anchors.right: parent.right
        anchors.leftMargin: Theme.dark ? 12 : 0
        anchors.rightMargin: Theme.dark ? 12 : 0
        anchors.bottomMargin: Theme.dark ? 12 : 0

        // Страницы сменяют друг друга плавно
        PageView {
            id: pageView
            readonly property bool shown: !root.activeKcm
            anchors.fill: parent
            opacity: shown ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
            page: root.page
            onOpenKcm: kcm => root.openKcm(kcm)
        }

        KcmView {
            readonly property bool shown: root.activeKcm !== ""
            anchors.fill: parent
            opacity: shown ? 1 : 0
            visible: shown || opacity > 0
            Behavior on opacity { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
            kcm: root.activeKcm
            canGoBack: root.openedKcm !== ""
            obscured: root.pendingNavigation !== null
            onBack: root.goBack()
        }
    }

    // Щелчок мимо списка результатов закрывает его
    MouseArea {
        anchors.fill: parent
        anchors.topMargin: titleBar.height
        visible: root.dropShown
        z: 50
        onPressed: mouse => {
            root.dropDismissed = true
            coach.wandering = false
            mouse.accepted = false
        }
    }

    SearchResults {
        id: results
        readonly property Item box: titleBar.searchBox
        width: Math.max(box.width, Math.min(420, root.width - 32))
        height: implicitHeight
        x: Math.max(16, box.x + (box.width - width) / 2)
        y: box.y + box.height + 6
        z: 60
        opacity: root.dropShown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
        query: titleBar.searchText
        coach: coach
        assistantOn: titleBar.assistantOn
        assistantName: titleBar.assistantName
        onActivated: result => root.openResult(result)
        onSearchFor: text => titleBar.searchText = text
        onFocusSearch: {
            coach.wandering = false
            titleBar.focusSearch()
        }
        onAsk: {
            if (!titleBar.assistantOn)
                return root.openResult({ kind: "page", page: "assistant", kcm: "" })
            System.run(["hypede-assistant", "--prompt",
                        qsTr("I can’t find a setting in HypeDE. I searched for “%1”. Where is it, or how do I do it?")
                            .arg(titleBar.searchText.trim())])
        }
    }

    Timer {
        running: coach.wandering
        interval: 15000
        onTriggered: coach.wandering = false
    }

    Shortcut {
        sequences: [StandardKey.Find]
        onActivated: titleBar.focusSearch()
    }
    Shortcut {
        sequence: "Escape"
        enabled: root.searching || coach.wandering
        onActivated: {
            titleBar.searchText = ""
            coach.wandering = false
        }
    }
    Shortcut {
        sequences: [StandardKey.Quit, "Ctrl+W"]
        onActivated: appWindow.closeWindow()
    }

    // «Применить изменения?» при уходе со страницы модуля

    Rectangle {
        anchors.fill: parent
        opacity: root.pendingNavigation !== null ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 160 } }
        color: Qt.rgba(0, 0, 0, 0.35)
        MouseArea { anchors.fill: parent }

        Rectangle {
            anchors.centerIn: parent
            scale: root.pendingNavigation !== null ? 1 : 0.92
            Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack } }
            width: 420
            height: dialogColumn.implicitHeight + 48
            radius: 24
            color: Theme.popup

            Column {
                id: dialogColumn
                x: 24; y: 24
                width: parent.width - 48
                spacing: 12
                Text {
                    width: parent.width
                    text: qsTr("Apply changes?")
                    color: Theme.text
                    font.pixelSize: 20
                }
                Text {
                    width: parent.width
                    text: qsTr("The settings of “%1” have been changed. Apply them or discard?").arg(KcmHost.title)
                    color: Theme.subtext
                    font.pixelSize: 14
                    wrapMode: Text.Wrap
                }
                Row {
                    anchors.right: parent.right
                    spacing: 8
                    topPadding: 12
                    ChromeButton {
                        text: qsTr("Cancel")
                        flat: true
                        onClicked: { root.pendingNavigation = null; root.historyMove = false }
                    }
                    ChromeButton {
                        text: qsTr("Discard")
                        flat: true
                        danger: true
                        onClicked: {
                            const target = root.pendingNavigation
                            root.pendingNavigation = null
                            KcmHost.reset()
                            root.doNavigate(target.page, target.kcm)
                        }
                    }
                    ChromeButton {
                        text: qsTr("Apply")
                        filled: true
                        onClicked: {
                            const target = root.pendingNavigation
                            root.pendingNavigation = null
                            KcmHost.apply()
                            root.doNavigate(target.page, target.kcm)
                        }
                    }
                }
            }
        }
    }

    // Края окна без рамки

    Repeater {
        model: appWindow.frameless && !appWindow.maximized ? [
            { edges: Qt.LeftEdge, x: 0, y: 8, w: 6, h: -16, cursor: Qt.SizeHorCursor },
            { edges: Qt.RightEdge, x: -6, y: 8, w: 6, h: -16, cursor: Qt.SizeHorCursor },
            { edges: Qt.TopEdge, x: 8, y: 0, w: -16, h: 6, cursor: Qt.SizeVerCursor },
            { edges: Qt.BottomEdge, x: 8, y: -6, w: -16, h: 6, cursor: Qt.SizeVerCursor },
            { edges: Qt.TopEdge | Qt.LeftEdge, x: 0, y: 0, w: 10, h: 10, cursor: Qt.SizeFDiagCursor },
            { edges: Qt.TopEdge | Qt.RightEdge, x: -10, y: 0, w: 10, h: 10, cursor: Qt.SizeBDiagCursor },
            { edges: Qt.BottomEdge | Qt.LeftEdge, x: 0, y: -10, w: 10, h: 10, cursor: Qt.SizeBDiagCursor },
            { edges: Qt.BottomEdge | Qt.RightEdge, x: -10, y: -10, w: 10, h: 10, cursor: Qt.SizeFDiagCursor },
        ] : []
        delegate: MouseArea {
            required property var modelData
            x: modelData.x < 0 ? root.width + modelData.x : modelData.x
            y: modelData.y < 0 ? root.height + modelData.y : modelData.y
            width: modelData.w <= 0 ? root.width + modelData.w : modelData.w
            height: modelData.h <= 0 ? root.height + modelData.h : modelData.h
            cursorShape: modelData.cursor
            onPressed: appWindow.startResize(modelData.edges)
        }
    }
}
