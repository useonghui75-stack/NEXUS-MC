"""NEXUS MC v6.0 — Noctra-Inspired Ultra-Dark Carbon & Teal/Mint Stylesheet."""

def get_nexus_pro_qss(accent: str = "#14b8a6", secondary: str = "#2dd4bf") -> str:
    return f"""
    QMainWindow, QWidget {{
        background-color: #09090b;
        color: #f4f4f5;
        font-family: 'Noto Sans', 'Inter', 'Segoe UI', sans-serif;
        font-size: 9.5pt;
    }}
    QFrame#TopNav {{
        background-color: #09090b;
        border-bottom: 1px solid #18181b;
    }}
    QFrame#RightSidebar {{
        background-color: #0c0c0f;
        border-left: 1px solid #18181b;
    }}
    QFrame#GlassCard {{
        background-color: #111115;
        border: 1px solid #1f1f26;
        border-radius: 10px;
    }}
    QFrame#GlassCard:hover {{
        border: 1px solid #2e2e38;
    }}
    QFrame#NoctraHero {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #141024, stop:0.55 #18132e, stop:1 #0f2424);
        border: 1px solid #26213d;
        border-radius: 12px;
    }}
    QPushButton#TopTabBtn {{
        background-color: transparent;
        border: none;
        border-bottom: 2px solid transparent;
        border-radius: 0px;
        color: #71717a;
        font-size: 8.5pt;
        font-weight: 800;
        letter-spacing: 1.2px;
        padding: 12px 14px;
    }}
    QPushButton#TopTabBtn:hover {{
        color: #e4e4e7;
    }}
    QPushButton#TopTabBtn:checked {{
        color: #ffffff;
        border-bottom: 2px solid {accent};
    }}
    QPushButton#NoctraLaunchBtn {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #2dd4bf, stop:1 #14b8a6);
        color: #041311;
        font-size: 13.5pt;
        font-weight: 900;
        border: none;
        border-radius: 8px;
        padding: 12px 32px;
        letter-spacing: 1.5px;
    }}
    QPushButton#NoctraLaunchBtn:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #5eead4, stop:1 #2dd4bf);
    }}
    QPushButton#SubVersionBar {{
        background-color: rgba(9, 9, 11, 195);
        color: #a1a1aa;
        font-size: 8pt;
        font-weight: 800;
        letter-spacing: 1.2px;
        border: 1px solid #27272a;
        border-radius: 6px;
        padding: 6px 16px;
    }}
    QPushButton#SubVersionBar:hover {{
        color: #ffffff;
        border-color: {accent};
    }}
    QPushButton {{
        background-color: #16161b;
        color: #e4e4e7;
        border: 1px solid #27272f;
        border-radius: 7px;
        padding: 6px 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        border-color: {accent};
    }}
    QPushButton#CardLaunchBtn {{
        background-color: {accent};
        color: #041311;
        border: none;
        font-weight: 800;
    }}
    QLineEdit, QComboBox, QSpinBox, QTextEdit, QListWidget, QTableWidget {{
        background-color: #121216;
        color: #f4f4f5;
        border: 1px solid #24242c;
        border-radius: 7px;
        padding: 5px 9px;
    }}
    QHeaderView::section {{
        background-color: #0f0f13;
        color: {secondary};
        padding: 6px;
        border: 1px solid #1f1f26;
        font-weight: bold;
    }}
    QSlider::groove:horizontal {{
        height: 5px;
        background: #27272a;
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: #ffffff;
        width: 13px;
        height: 13px;
        margin: -4px 0;
        border-radius: 6px;
    }}
    """
