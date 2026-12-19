import sys
from pathlib import Path
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication
from ui.nexus_splash import NexusSplash
from ui.nexus_window import NexusWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS MC")
    ico = Path(__file__).parent / "assets" / "nexus_icon.png"
    if ico.exists(): app.setWindowIcon(QIcon(str(ico)))
    holder = {}
    def boot_main():
        win = NexusWindow()
        win.show()
        holder["win"] = win
    splash = NexusSplash(boot_main)
    splash.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
