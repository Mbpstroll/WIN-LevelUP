pragma Singleton
import QtQuick

QtObject {
    // Fundo e superfícies
    readonly property color bg: "#16110c"
    readonly property color bgDeep: "#0f0b08"
    readonly property color surface: "#211a13"
    readonly property color surfaceHi: "#2c231a"
    readonly property color border: "#3b2f22"
    readonly property color borderHi: "#5a4731"

    // Texto
    readonly property color text: "#f4ead8"
    readonly property color textDim: "#cbb99c"
    readonly property color textMute: "#ad9a7f"

    // Destaques
    readonly property color xp: "#6cc4cc"
    readonly property color xpGlow: "#a9461c"
    readonly property color gold: "#f2c14e"
    readonly property color goldDeep: "#a8620e"
    readonly property color success: "#97c96b"
    readonly property color danger: "#ef8466"
    // selo "Enferrujando" do review das skills (v1.20.0): texto 6,4:1 no fundo do selo
    readonly property color rust: "#f0b45e"
    readonly property color rustEdge: "#e39a3b"
    readonly property color rustBg: "#48341b"

    readonly property var difficultyColors: ({
        "easy": "#97c96b",
        "medium": "#72b6e0",
        "hard": "#ee8a62",
        "epic": "#f2c14e"
    })

    readonly property var skillPalette: [
        "#d06a55", "#df8a3e", "#e0a93a", "#8fb85a", "#5aa878",
        "#4fb0b0", "#5f9fd1", "#9a86c9", "#c27aa6", "#cf7f95"
    ]

    readonly property var skillIcons: [
        "💪", "📘", "🎸", "🧠", "🏃", "🍳", "💻", "🎨",
        "📚", "🧘", "💰", "🗣️", "✍️", "🎮", "🌱", "⭐"
    ]

    // camadas escuras por cima da arte (HUD, fundo dos modais)
    readonly property color shade: Qt.rgba(0.06, 0.045, 0.03, 0.88)
    readonly property color overlay: Qt.rgba(0.04, 0.03, 0.02, 0.8)

    // tinta pra usar em cima do pergaminho (todas passam de 4.5:1 no papel)
    readonly property color ink: "#3b2614"
    readonly property color inkSoft: "#5c3f22"
    readonly property color inkMute: "#6b4c2c"
    readonly property color inkXp: "#1d5e63"
    readonly property color inkGold: "#8a4207"
    readonly property color inkSuccess: "#3f6420"
    readonly property color inkDanger: "#9a2a12"
    readonly property var inkDifficulty: ({
        "easy": "#3f6420", "medium": "#24587a", "hard": "#8f3a17", "epic": "#8a4207"
    })
    readonly property color paperDeep: Qt.rgba(0.36, 0.23, 0.1, 0.08)
    readonly property color paperLine: Qt.rgba(0.29, 0.18, 0.09, 0.32)

    readonly property int radius: 14
    readonly property int radiusSm: 9
    // "monospace" é um nome do Linux; no Windows a fonte de largura fixa padrão é a Consolas
    readonly property string fontMono: Qt.platform.os === "windows" ? "Consolas" : "monospace"
}
