import os
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox --disable-gpu"
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"

from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QTimer

app = QApplication([])

view = QWebEngineView()
view.resize(500, 400)


def on_finished(ok):
    print(">>> loadFinished:", ok, "| url:", repr(view.url().toString()))
    QTimer.singleShot(1500, app.quit)


view.loadFinished.connect(on_finished)
# 直接加载内存 HTML，不依赖任何后端，验证 QtWebEngine 本身是否可用
view.setHtml("<h1 style='color:red;font-size:48px'>WebEngine OK</h1>")
view.show()

app.exec()
print(">>> 测试结束")
