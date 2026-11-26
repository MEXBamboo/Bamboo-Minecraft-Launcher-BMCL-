import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import urllib.error
import socket
import webbrowser
from pathlib import Path

import psutil
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon, QMenu
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QUrl, Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWebChannel import QWebChannel

from bridge import bridge
from app import start_backend
import config


# 渠道 -> 目标站点 URL（无痕浏览器打开的目标）
MOD_SOURCE_URLS = {
    "curseforge": "https://www.curseforge.com/minecraft/mc-mods",
    "modrinth": "https://modrinth.com/mods",
    "mcmod": "https://www.mcmod.cn/",
    "cloud": "https://ys.mihoyo.com/cloud/#/",
}


def _find_browser():
    """查找可用的 Chromium 系浏览器可执行文件，优先 Edge / Chrome / Brave。"""
    candidates = []
    pf = os.environ.get("ProgramFiles", "")
    pfx86 = os.environ.get("ProgramFiles(x86)", "")
    local = os.environ.get("LOCALAPPDATA", "")
    candidates += [
        os.path.join(pfx86, "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(pfx86, "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(local, "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(pf, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
        os.path.join(pfx86, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    for name in ("chrome", "chromium", "msedge", "brave-browser", "brave", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _prepare_browser_profile(mods_dir: Path) -> str:
    """创建专属浏览器配置目录，并预置默认下载目录为 mods 目录，返回 user-data-dir。"""
    profile_root = config.BASE_DIR / "BMCL-Browser"
    default_dir = profile_root / "Default"
    default_dir.mkdir(parents=True, exist_ok=True)
    mods_dir.mkdir(parents=True, exist_ok=True)
    prefs = {
        "download": {
            "default_directory": str(mods_dir),
            "prompt_for_download": False,
        },
        "savefile": {
            "default_directory": str(mods_dir),
        },
    }
    (default_dir / "Preferences").write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
    return str(profile_root)


def launch_mod_browser(url):
    """以无痕应用窗口模式启动浏览器打开指定 URL，返回 Popen 对象（失败返回 None）。"""
    mods_dir = config.DOWNLOADS_DIR / "mods"
    user_data_dir = _prepare_browser_profile(mods_dir)

    browser = _find_browser()
    if browser is None:
        webbrowser.open(url)
        return None

    args = [
        browser,
        "--app=" + url,
        "--user-data-dir=" + user_data_dir,
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-session-crashed-bubble",
        "--disable-background-mode",
        "--disable-background-networking",
        "--disable-component-update",
    ]
    try:
        return subprocess.Popen(args)
    except Exception as e:
        print("启动浏览器失败:", e)
        return None


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bamboo Minecraft Launcher")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.resize(800, 600)

        self.browser_proc = None
        self.browser_timer = None

        self._setup_tray()

        self.backend_thread = threading.Thread(target=start_backend, daemon=True)
        self.backend_thread.start()

        for _ in range(30):
            try:
                urllib.request.urlopen(f"http://{config.API_HOST}:{config.API_PORT}/api/status", timeout=0.2)
                break
            except Exception:
                time.sleep(0.1)
        else:
            print("后端启动超时")
            QApplication.quit()
            return

        self.webview = QWebEngineView()
        self.setCentralWidget(self.webview)
        self.channel = QWebChannel()
        self.channel.registerObject("bridge", bridge)
        self.webview.page().setWebChannel(self.channel)
        self.webview.loadFinished.connect(self._on_load_finished)
        self.webview.load(QUrl(f"http://{config.API_HOST}:{config.API_PORT}/"))

        bridge.downloadModRequested.connect(self._open_mod_browser)

    def _on_load_finished(self, ok):
        print(f"[诊断] 页面加载完成: {ok}, URL: {self.webview.url().toString()}")
        if not ok:
            print("[诊断] 页面加载失败：可能是后端未就绪或端口不通，请检查后端启动日志")

    def _setup_tray(self):
        icon_path = Path(__file__).resolve().parent / "BMCL.ico"
        self.app_icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        if not self.app_icon.isNull():
            self.setWindowIcon(self.app_icon)

        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip("Bamboo Minecraft Launcher")

        menu = QMenu()
        act_show = QAction("显示主界面", self)
        act_show.triggered.connect(self._show_main_window)
        act_quit = QAction("强制退出", self)
        act_quit.triggered.connect(self._force_quit)
        menu.addAction(act_show)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_main_window()

    def _show_main_window(self):
        self._show_with_fade()

    def _show_with_fade(self):
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.setWindowOpacity(0.0)
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(300)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._fade_anim.start()

    def _kill_bmcl_browser_processes(self):
        for proc in psutil.process_iter(attrs=["name", "cmdline"]):
            try:
                name = (proc.info.get("name") or "").lower()
                cmd = " ".join(proc.info.get("cmdline") or []).lower()
                if "bmcl-browser" in name or "bmcl-browser" in cmd:
                    proc.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass

    def _kill_all_children(self):
        try:
            current = psutil.Process(os.getpid())
            children = current.children(recursive=True)
        except psutil.NoSuchProcess:
            children = []
        for child in children:
            try:
                child.kill()
            except psutil.NoSuchProcess:
                pass

    def _force_quit(self):
        if self.browser_proc and self.browser_proc.poll() is None:
            try:
                self.browser_proc.kill()
            except Exception:
                pass
        self._kill_bmcl_browser_processes()
        self._kill_all_children()
        # 后端 FastAPI 运行在 daemon 线程中，随进程退出而终止
        QApplication.quit()

    def _open_mod_browser(self, channel):
        url = MOD_SOURCE_URLS.get(channel, MOD_SOURCE_URLS["modrinth"])
        self.hide()
        self.browser_proc = launch_mod_browser(url)
        if self.browser_proc is None:
            self._show_with_fade()
            return
        if self.browser_timer is None:
            self.browser_timer = QTimer(self)
            self.browser_timer.timeout.connect(self._poll_browser)
        self.browser_timer.start(1000)

    def _poll_browser(self):
        if self.browser_proc is None or self.browser_proc.poll() is not None:
            self.browser_timer.stop()
            self.browser_proc = None
            self._show_with_fade()
