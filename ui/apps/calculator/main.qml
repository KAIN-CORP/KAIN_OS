// Calculator App — KAIN_OS Sample Application
// Full-featured: basic ops, percentage, sign toggle, history
// Adaptive layout with large touch targets

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    title: "Calculator"
    visible: true
    width: 360; height: 640
    color: "#0D0D0F"

    // ── Calculator engine ─────────────────────────────────────────────────────
    QtObject {
        id: calc
        property string display: "0"
        property string expression: ""
        property real   operandA:   0
        property string operator_:  ""
        property bool   freshResult: false

        function input(ch) {
            if (freshResult && ch !== "." && !isOp(ch)) {
                display = ch === "0" ? "0" : ch
                freshResult = false
                return
            }
            if (isOp(ch)) {
                applyOp()
                operandA = parseFloat(display)
                operator_ = ch
                expression = display + " " + ch
                freshResult = true
                return
            }
            if (ch === ".") {
                if (!display.includes(".")) display += "."
                return
            }
            if (display === "0") display = ch
            else if (display.length < 14) display += ch
        }

        function isOp(ch) { return ["+","-","×","÷"].includes(ch) }

        function applyOp() {
            if (operator_ === "") return
            const b = parseFloat(display)
            let result = operandA
            switch(operator_) {
                case "+": result = operandA + b; break
                case "-": result = operandA - b; break
                case "×": result = operandA * b; break
                case "÷": result = b !== 0 ? operandA / b : NaN; break
            }
            display = isNaN(result) ? "Error" : formatResult(result)
            operator_ = ""
            freshResult = true
        }

        function formatResult(n) {
            if (Math.abs(n) > 1e12 || (Math.abs(n) < 1e-6 && n !== 0))
                return n.toExponential(4)
            const s = String(parseFloat(n.toFixed(9)))
            return s.length > 12 ? n.toPrecision(8) : s
        }

        function equals()    { applyOp() }
        function clear()     { display = "0"; expression = ""; operandA = 0; operator_ = ""; freshResult = false }
        function backspace() { display = display.length > 1 ? display.slice(0,-1) : "0" }
        function percent()   { display = formatResult(parseFloat(display) / 100) }
        function negate()    { display = parseFloat(display) !== 0 ? formatResult(-parseFloat(display)) : "0" }
    }

    // ── UI ────────────────────────────────────────────────────────────────────
    Column {
        anchors.fill: parent
        spacing: 0

        // Display
        Rectangle {
            width: parent.width
            height: 180
            color: "#0D0D0F"

            Column {
                anchors { right: parent.right; bottom: parent.bottom; margins: 20 }
                spacing: 4

                Text {
                    anchors.right: parent.right
                    text: calc.expression
                    font.pixelSize: 16
                    color: "#6B6B6F"
                    font.family: "Inter"
                }

                Text {
                    anchors.right: parent.right
                    text: calc.display
                    font.pixelSize: 56
                    font.weight: Font.Light
                    color: "#F0F0F2"
                    font.family: "Inter"
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: 28
                    width: root.width - 40
                    horizontalAlignment: Text.AlignRight
                }
            }
        }

        // Button grid
        Rectangle {
            width: parent.width
            height: root.height - 180
            color: "#0D0D0F"

            GridLayout {
                anchors { fill: parent; margins: 12 }
                columns: 4
                rowSpacing: 12
                columnSpacing: 12

                Repeater {
                    model: [
                        {l:"AC",  c:"#3A3A3E", t:"#F0F0F2"},
                        {l:"+/-", c:"#3A3A3E", t:"#F0F0F2"},
                        {l:"%",   c:"#3A3A3E", t:"#F0F0F2"},
                        {l:"÷",   c:"#4A90E2", t:"#FFFFFF"},
                        {l:"7",   c:"#242428", t:"#F0F0F2"},
                        {l:"8",   c:"#242428", t:"#F0F0F2"},
                        {l:"9",   c:"#242428", t:"#F0F0F2"},
                        {l:"×",   c:"#4A90E2", t:"#FFFFFF"},
                        {l:"4",   c:"#242428", t:"#F0F0F2"},
                        {l:"5",   c:"#242428", t:"#F0F0F2"},
                        {l:"6",   c:"#242428", t:"#F0F0F2"},
                        {l:"-",   c:"#4A90E2", t:"#FFFFFF"},
                        {l:"1",   c:"#242428", t:"#F0F0F2"},
                        {l:"2",   c:"#242428", t:"#F0F0F2"},
                        {l:"3",   c:"#242428", t:"#F0F0F2"},
                        {l:"+",   c:"#4A90E2", t:"#FFFFFF"},
                        {l:"⌫",   c:"#242428", t:"#F0F0F2"},
                        {l:"0",   c:"#242428", t:"#F0F0F2"},
                        {l:".",   c:"#242428", t:"#F0F0F2"},
                        {l:"=",   c:"#4A90E2", t:"#FFFFFF"},
                    ]

                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: (root.height - 180 - 60) / 5
                        radius: 999
                        color: modelData.c

                        scale: tapH.pressed ? 0.92 : 1.0
                        Behavior on scale { SpringAnimation { spring: 8; damping: 0.7; mass: 0.3 } }

                        Text {
                            anchors.centerIn: parent
                            text: modelData.l
                            color: modelData.t
                            font.pixelSize: 22
                            font.weight: Font.Medium
                            font.family: "Inter"
                        }

                        TapHandler {
                            id: tapH
                            onTapped: {
                                const l = modelData.l
                                switch(l) {
                                    case "AC":  calc.clear(); break
                                    case "+/-": calc.negate(); break
                                    case "%":   calc.percent(); break
                                    case "=":   calc.equals(); break
                                    case "⌫":   calc.backspace(); break
                                    default:    calc.input(l)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
