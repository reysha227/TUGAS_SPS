import QtQuick

Canvas {
    id: root
    property var xValues: []
    property var firstValues: []
    property var secondValues: []
    property string title: ""
    property string xLabel: ""
    property string yLabel: ""
    property color firstColor: "#42d3c8"
    property color secondColor: "#f3a64a"
    property bool logarithmic: false

    onXValuesChanged: requestPaint()
    onFirstValuesChanged: requestPaint()
    onSecondValuesChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    function finiteValues(values) {
        const output = []
        for (let i = 0; i < values.length; ++i) {
            const value = Number(values[i])
            if (Number.isFinite(value))
                output.push(value)
        }
        return output
    }

    function drawSeries(ctx, x, y, color, bounds, logarithmic) {
        if (x.length < 2 || y.length < 2)
            return
        const n = Math.min(x.length, y.length)
        ctx.beginPath()
        ctx.strokeStyle = color
        ctx.lineWidth = 1.5
        for (let i = 0; i < n; ++i) {
            let value = Number(y[i])
            if (!Number.isFinite(value))
                continue
            if (logarithmic)
                value = 10 * Math.log10(Math.max(value, 1e-12))
            const px = bounds.left + (Number(x[i]) - bounds.xmin) / (bounds.xmax - bounds.xmin || 1) * bounds.width
            const py = bounds.top + (bounds.ymax - value) / (bounds.ymax - bounds.ymin || 1) * bounds.height
            if (i === 0)
                ctx.moveTo(px, py)
            else
                ctx.lineTo(px, py)
        }
        ctx.stroke()
    }

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        ctx.fillStyle = "#111a27"
        ctx.fillRect(0, 0, width, height)
        ctx.font = "12px sans-serif"
        ctx.fillStyle = "#d6e0ed"
        ctx.fillText(root.title, 14, 20)
        const left = 54, right = 12, top = 32, bottom = 40
        const plotWidth = Math.max(1, width - left - right)
        const plotHeight = Math.max(1, height - top - bottom)
        let x = finiteValues(root.xValues)
        let y1 = finiteValues(root.firstValues)
        let y2 = finiteValues(root.secondValues)
        if (root.logarithmic) {
            y1 = y1.map(v => 10 * Math.log10(Math.max(v, 1e-12)))
            y2 = y2.map(v => 10 * Math.log10(Math.max(v, 1e-12)))
        }
        let merged = y1.concat(y2)
        let xmin = x.length ? Math.min.apply(null, x) : 0
        let xmax = x.length ? Math.max.apply(null, x) : 1
        let ymin = merged.length ? Math.min.apply(null, merged) : 0
        let ymax = merged.length ? Math.max.apply(null, merged) : 1
        if (ymax === ymin) {
            ymax += 1
            ymin -= 1
        }
        if (xmax === xmin)
            xmax = xmin + 1
        const bounds = {left: left, top: top, width: plotWidth, height: plotHeight, xmin: xmin, xmax: xmax, ymin: ymin, ymax: ymax}
        ctx.strokeStyle = "#39495c"
        ctx.lineWidth = 1
        for (let i = 0; i <= 4; ++i) {
            const yy = top + i * plotHeight / 4
            ctx.beginPath()
            ctx.moveTo(left, yy)
            ctx.lineTo(left + plotWidth, yy)
            ctx.stroke()
            const label = (ymax - i * (ymax - ymin) / 4).toPrecision(3)
            ctx.fillStyle = "#91a4ba"
            ctx.fillText(label, 4, yy + 4)
        }
        ctx.strokeStyle = "#74879c"
        ctx.beginPath()
        ctx.moveTo(left, top)
        ctx.lineTo(left, top + plotHeight)
        ctx.lineTo(left + plotWidth, top + plotHeight)
        ctx.stroke()
        if (root.logarithmic) {
            drawSeries(ctx, root.xValues, root.firstValues, root.firstColor, bounds, true)
            drawSeries(ctx, root.xValues, root.secondValues, root.secondColor, bounds, true)
        } else {
            drawSeries(ctx, root.xValues, root.firstValues, root.firstColor, bounds, false)
            drawSeries(ctx, root.xValues, root.secondValues, root.secondColor, bounds, false)
        }
        ctx.fillStyle = "#91a4ba"
        ctx.fillText(root.xLabel, left + plotWidth / 2 - 35, height - 8)
        ctx.save()
        ctx.translate(14, top + plotHeight / 2 + 25)
        ctx.rotate(-Math.PI / 2)
        ctx.fillText(root.yLabel, 0, 0)
        ctx.restore()
    }
}
