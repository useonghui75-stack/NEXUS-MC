import sys
from PyQt5.QtWidgets import QApplication
from ui.nexus_splash import NexusSplash
from ui.nexus_window import NexusWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS MC")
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
