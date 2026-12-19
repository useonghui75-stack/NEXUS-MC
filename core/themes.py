"""54 Futuristic Gaming OS Themes (6 Base Architectures x 9 Neon/Cyber/Pro Palettes)."""

BASE_STYLES = {
    "Cyberpunk": ("#090a10", "#111422", "#181d30", "#e6f1ff", "10px"),
    "Lunar":     ("#0d0f14", "#151821", "#1e222e", "#f4f6fb", "12px"),
    "Badlion":   ("#100b0c", "#1a1214", "#26191c", "#fff0f2", "8px"),
    "Prism":     ("#111318", "#191c24", "#232834", "#eef2f7", "6px"),
    "Matrix":    ("#050a06", "#0b140d", "#112115", "#d8ffe0", "4px"),
    "Void":      ("#050507", "#0c0c12", "#14141f", "#f0f0ff", "14px"),
}

ACCENTS = {
    "Neon Cyan":      ("#00f0ff", "#0088ff"),
    "Hyper Magenta":  ("#ff007f", "#9d00ff"),
    "Toxic Lime":     ("#39ff14", "#00b84d"),
    "Solar Amber":    ("#ffae00", "#ff5500"),
    "Crimson Pulse":  ("#ff2a4b", "#b80028"),
    "Ultraviolet":    ("#8a2be2", "#4b0082"),
    "Arctic Ice":     ("#7df9ff", "#38bdf8"),
    "Gold Prestige":  ("#ffd700", "#d97706"),
    "Phantom Silver": ("#cbd5e1", "#64748b"),
}

def get_all_themes() -> dict[str, dict]:
    themes = {}
    for b_name, (bg, panel, card, text, radius) in BASE_STYLES.items():
        for a_name, (accent, secondary) in ACCENTS.items():
            full_name = f"{b_name} • {a_name}"
            themes[full_name] = {
                "bg": bg,
                "panel": panel,
                "card": card,
                "text": text,
                "radius": radius,
                "accent": accent,
                "secondary": secondary,
            }
    return themes

def build_qss(theme_name: str, rgb_border_override: str | None = None) -> str:
    themes = get_all_themes()
    t = themes.get(theme_name, next(iter(themes.values())))
    accent = rgb_border_override or t["accent"]
    return f"""
    QMainWindow, QWidget {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: 'Noto Sans', 'Segoe UI', sans-serif;
        font-size: 10pt;
    }}
    QFrame#Sidebar, QFrame#TopBar, QFrame#Card {{
        background-color: {t['panel']};
        border: 1px solid {accent};
        border-radius: {t['radius']};
    }}
    QFrame#SubCard {{
        background-color: {t['card']};
        border: 1px solid {t['secondary']};
        border-radius: {t['radius']};
    }}
    QPushButton {{
        background-color: {t['card']};
        color: {t['text']};
        border: 1px solid {t['secondary']};
        border-radius: {t['radius']};
        padding: 7px 14px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        border: 1px solid {accent};
        background-color: {t['panel']};
    }}
    QPushButton#NavBtn {{
        text-align: left;
        padding: 10px 14px;
        border: 1px solid transparent;
    }}
    QPushButton#NavBtn:checked {{
        background-color: {t['card']};
        border-left: 4px solid {accent};
        color: {accent};
    }}
    QPushButton#LaunchBtn {{
        background-color: {accent};
        color: #05070a;
        font-size: 12pt;
        font-weight: 900;
        padding: 12px 24px;
        border: none;
    }}
    QPushButton#LaunchBtn:hover {{
        background-color: {t['text']};
    }}
    QLineEdit, QComboBox, QSpinBox, QTextEdit, QListWidget, QTableWidget {{
        background-color: {t['card']};
        color: {t['text']};
        border: 1px solid {t['secondary']};
        border-radius: 6px;
        padding: 5px;
    }}
    QHeaderView::section {{
        background-color: {t['panel']};
        color: {accent};
        padding: 6px;
        border: 1px solid {t['secondary']};
        font-weight: bold;
    }}
    QTabWidget::pane {{
        border: 1px solid {accent};
        border-radius: {t['radius']};
    }}
    QTabBar::tab {{
        background-color: {t['panel']};
        padding: 8px 16px;
        border: 1px solid {t['secondary']};
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        border-bottom: 3px solid {accent};
        color: {accent};
        font-weight: bold;
    }}
    """
