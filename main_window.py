import threading
import time
import urllib.request
import urllib.error
import socket

from PySide6.QtWidgets import QApplication, QMainWindow
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QUrl, Qt
from PySide6.QtWebChannel import QWebChannel

from bridge import bridge
from app import start_backend
import config

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bamboo Minecraft Launcher")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.resize(800, 600)

        self.backend_thread = threading.Thread(target=start_backend, daemon=True)
        self.backend_thread.start()

        for _ in range(30):
            try:
                urllib.request.urlopen(f"http://{config.API_HOST}:{config.API_PORT}/api/status", timeout=0.2)
                break
            except:
                time.sleep(0.1)
        else:
            print("后端启动超时")
            QApplication.quit()
            return

        self.webview = QWebEngineView()
        self.setCentralWidget(self.webview)
        self.webview.load(QUrl(f"http://{config.API_HOST}:{config.API_PORT}/"))

        self.channel = QWebChannel()
        self.channel.registerObject("bridge", bridge)
        self.webview.page().setWebChannel(self.channel)