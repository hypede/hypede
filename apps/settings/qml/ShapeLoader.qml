import QtQuick
import HypeSettings

// Индикатор загрузки HypeDE
Canvas {
    id: canvas
    property bool running: visible
    property real ms: 0
    readonly property var shapes: [[12, 0.055], [4, 0.22], [8, 0.09], [6, 0.13]]
    readonly property var colors: Theme.dark
        ? [[124, 172, 248], [109, 213, 140], [253, 214, 99], [242, 139, 130]]
        : [[11, 87, 208], [30, 142, 62], [249, 171, 0], [238, 103, 92]]

    implicitWidth: 48
    implicitHeight: 48

    // 90 с — целое число фигур и оборотов, поэтому петля без скачка
    NumberAnimation on ms {
        from: 0; to: 90000; duration: 90000
        loops: Animation.Infinite
        running: canvas.running
    }
    onMsChanged: requestPaint()

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        const phase = ms / 900
        const i = Math.floor(phase) % 4, j = (i + 1) % 4
        const x = Math.min(1, Math.max(0, (phase % 1 - 0.33) / 0.67))
        const f = x * x * (3 - 2 * x)
        const c = Math.min(width, height) / 2, turn = ms / 5000 * 2 * Math.PI
        const [n1, a1] = shapes[i], [n2, a2] = shapes[j]
        ctx.beginPath()
        for (let k = 0; k < 96; k++) {
            const t = k / 96 * 2 * Math.PI
            const r = ((1 + a1 * Math.cos(n1 * t)) / (1 + a1) * (1 - f) + (1 + a2 * Math.cos(n2 * t)) / (1 + a2) * f) * c
            ctx.lineTo(width / 2 + r * Math.sin(t + turn), height / 2 - r * Math.cos(t + turn))
        }
        ctx.closePath()
        const rgb = colors[i].map((v, n) => Math.round(v + (colors[j][n] - v) * f))
        ctx.fillStyle = `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})`
        ctx.fill()
    }
}
