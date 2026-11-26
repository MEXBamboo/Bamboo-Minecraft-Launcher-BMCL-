import os

# 修复 QWebEngineView 在部分环境（虚拟机/远程桌面/无独立显卡/特定驱动）下
# GPU 加速失败导致的界面白屏问题：禁用 GPU 与沙箱，改用软件渲染。
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

import psutil


def _cleanup_bmcl_browser_processes():
    """清理残留的 BMCL-Browser 浏览器子进程，保证启动环境纯净。"""
    for proc in psutil.process_iter(attrs=["name", "cmdline"]):
        try:
            name = (proc.info.get("name") or "").lower()
            cmd = " ".join(proc.info.get("cmdline") or []).lower()
            if "bmcl-browser" in name or "bmcl-browser" in cmd:
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass


_cleanup_bmcl_browser_processes()

import sys
from PySide6.QtWidgets import QApplication
from main_window import MainWindow

if __name__ == "__main__":
    app_qt = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app_qt.exec())
