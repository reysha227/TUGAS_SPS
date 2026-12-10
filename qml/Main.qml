import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    width: 1360
    height: 940
    visible: true
    title: "E-Nose Signal Lab"
    color: "#0b111a"

    header: Rectangle {
        height: 68
        color: "#111a27"
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            spacing: 14
            ColumnLayout {
                spacing: 1
                Label {
                    text: "E-NOSE SIGNAL LAB"
                    color: "#e5edf7"
                    font.pixelSize: 20
                    font.bold: true
                }
                Label {
                    text: "Local signal processing · Python / Rust"
                    color: "#8da2b8"
                    font.pixelSize: 12
                }
            }
            Item { Layout.fillWidth: true }
            Label {
                text: backend.backendName
                color: "#42d3c8"
                font.pixelSize: 12
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 14

        Rectangle {
            Layout.preferredWidth: 310
            Layout.fillHeight: true
            radius: 12
            color: "#111a27"
            border.color: "#26364a"

            ScrollView {
                id: controlsScroll
                anchors.fill: parent
                anchors.margins: 16
                clip: true

                ColumnLayout {
                    width: controlsScroll.availableWidth
                    spacing: 12

                    Label {
                        text: "SIGNAL SOURCE"
                        color: "#8da2b8"
                        font.pixelSize: 11
                        font.bold: true
                    }
                    ComboBox {
                        id: datasetCombo
                        Layout.fillWidth: true
                        model: backend.datasets
                        onActivated: backend.openSample(currentText)
                        contentItem: Text {
                            leftPadding: 10
                            rightPadding: 30
                            text: datasetCombo.displayText
                            color: "#e5edf7"
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: datasetCombo.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }
                    Button {
                        Layout.fillWidth: true
                        text: "Open unified CSV…"
                        onClicked: backend.chooseFile()
                        contentItem: Text { text: parent.text; color: "#dce7f3"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: parent.down ? "#1b3946" : "#1a2738"; border.color: "#34485e" }
                    }
                    Label {
                        Layout.fillWidth: true
                        text: backend.fileName
                        color: "#c5d2e0"
                        elide: Text.ElideMiddle
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: "#26364a" }
                    Label {
                        text: "CHANNEL & ENGINE"
                        color: "#8da2b8"
                        font.pixelSize: 11
                        font.bold: true
                    }
                    ComboBox {
                        id: channelCombo
                        Layout.fillWidth: true
                        model: backend.channels
                        onActivated: backend.setChannel(currentIndex)
                        contentItem: Text { leftPadding: 10; rightPadding: 30; text: channelCombo.displayText; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: channelCombo.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }
                    ComboBox {
                        id: engineCombo
                        Layout.fillWidth: true
                        model: backend.engines
                        onActivated: backend.setEngine(currentText)
                        contentItem: Text { leftPadding: 10; rightPadding: 30; text: engineCombo.displayText; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: engineCombo.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: "#26364a" }
                    Label {
                        text: "PREPROCESSING"
                        color: "#8da2b8"
                        font.pixelSize: 11
                        font.bold: true
                    }
                    Label { text: "Baseline"; color: "#bdcad8" }
                    ComboBox {
                        id: baselineCombo
                        Layout.fillWidth: true
                        model: backend.baselineOptions
                        contentItem: Text { leftPadding: 10; rightPadding: 30; text: baselineCombo.displayText; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: baselineCombo.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }
                    Label { text: "Filter"; color: "#bdcad8" }
                    ComboBox {
                        id: filterCombo
                        Layout.fillWidth: true
                        model: backend.filterTypes
                        contentItem: Text { leftPadding: 10; rightPadding: 30; text: filterCombo.displayText; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: filterCombo.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        Label { text: "Window"; color: "#bdcad8" }
                        SpinBox {
                            id: windowSize
                            from: 1; to: 501; value: 11; stepSize: 2
                            contentItem: Text { text: windowSize.displayText; color: "#e5edf7"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { radius: 5; color: "#1a2738"; border.color: "#34485e" }
                        }
                        Label { text: "Cutoff (Hz)"; color: "#bdcad8" }
                        TextField {
                            id: cutoff; text: "0.05"; color: "#e5edf7"; inputMethodHints: Qt.ImhFormattedNumbersOnly
                            background: Rectangle { radius: 5; color: "#1a2738"; border.color: "#34485e" }
                        }
                        Label { text: "Order"; color: "#bdcad8" }
                        SpinBox {
                            id: orderBox
                            from: 1; to: 10; value: 4
                            contentItem: Text { text: orderBox.displayText; color: "#e5edf7"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { radius: 5; color: "#1a2738"; border.color: "#34485e" }
                        }
                        Label { text: "Gaussian σ"; color: "#bdcad8" }
                        TextField {
                            id: sigma; text: "2.0"; color: "#e5edf7"; inputMethodHints: Qt.ImhFormattedNumbersOnly
                            background: Rectangle { radius: 5; color: "#1a2738"; border.color: "#34485e" }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Label { text: "Zero phase"; color: "#bdcad8" }
                        Switch { id: zeroPhase; checked: true }
                        Item { Layout.fillWidth: true }
                    }
                    Label { text: "Spectrum window"; color: "#bdcad8" }
                    ComboBox {
                        id: spectrumWindow
                        Layout.fillWidth: true
                        model: backend.windowOptions
                        currentIndex: 1
                        contentItem: Text { leftPadding: 10; rightPadding: 30; text: spectrumWindow.displayText; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: "#1a2738"; border.color: "#34485e" }
                        delegate: ItemDelegate {
                            width: spectrumWindow.width
                            contentItem: Text { text: modelData; color: "#e5edf7"; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { color: highlighted ? "#24505b" : "#172333" }
                        }
                    }
                    Button {
                        Layout.fillWidth: true
                        text: "Process signal"
                        highlighted: true
                        onClicked: backend.process(
                            filterCombo.currentText,
                            windowSize.value,
                            Number(cutoff.text),
                            orderBox.value,
                            Number(sigma.text),
                            zeroPhase.checked,
                            spectrumWindow.currentText,
                            baselineCombo.currentText
                        )
                        contentItem: Text { text: parent.text; color: "#07171a"; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: parent.down ? "#31b9b0" : "#42d3c8" }
                    }
                    Button {
                        Layout.fillWidth: true
                        text: "Export filtered CSV…"
                        onClicked: backend.exportCsv()
                        contentItem: Text { text: parent.text; color: "#dce7f3"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: 6; color: parent.down ? "#1b3946" : "#1a2738"; border.color: "#34485e" }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: "#26364a" }
                    Label {
                        text: "FEATURES"
                        color: "#8da2b8"
                        font.pixelSize: 11
                        font.bold: true
                    }
                    TextArea {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 200
                        readOnly: true
                        text: backend.featureText
                        color: "#bdd2e5"
                        background: Rectangle { color: "#0b111a"; radius: 7; border.color: "#26364a" }
                        font.family: "Consolas"
                        font.pixelSize: 11
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                height: 38
                radius: 8
                color: "#142434"
                Label {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    verticalAlignment: Text.AlignVCenter
                    text: backend.status
                    color: "#a9c5d8"
                    elide: Text.ElideRight
                }
            }

            Plot {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 190
                title: "TIME / AXIS DOMAIN · raw and filtered"
                xValues: backend.timeAxis
                firstValues: backend.rawData
                secondValues: backend.filtData
                xLabel: "Axis (" + backend.axisUnit + ")"
                yLabel: "Sensor response"
            }
            Plot {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 170
                title: "SPECTRUM · raw and filtered"
                xValues: backend.specF
                firstValues: backend.specX
                secondValues: backend.specY
                xLabel: "Frequency (" + backend.frequencyUnit + ")"
                yLabel: "Magnitude"
            }
            Plot {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 150
                title: "FILTER RESPONSE · linear filters only"
                xValues: backend.respF
                firstValues: backend.respDb
                xLabel: "Frequency (" + backend.frequencyUnit + ")"
                yLabel: "Magnitude (dB)"
            }
        }
    }
}
