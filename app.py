import sys
import json
import asyncio
import queue
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
import uvicorn
from pydantic import BaseModel

import config
import shared
from account_manager import AccountManager
from version_manager import VersionManager
from download_manager import DownloadManager
from launch_manager import LaunchManager

shared.account_manager = AccountManager()
shared.version_manager = VersionManager(config.MC_DIR)
shared.download_manager = DownloadManager()
shared.launch_manager = LaunchManager(config.MC_DIR)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(log_consumer())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


async def log_consumer():
    while True:
        try:
            line = shared.log_queue.get(timeout=0.1)
            await shared.broadcast({"type": "game_log", "line": line})
        except queue.Empty:
            await asyncio.sleep(0.1)


# ---------- 退出接口 ----------
@app.post("/api/quit")
async def quit_app():
    from PySide6.QtWidgets import QApplication
    QApplication.quit()
    return {"status": "quitting"}


# ---------- 主页 ----------
@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = Path(__file__).parent / "index.html"
    if html_path.exists():
        return html_path.read_text(encoding='utf-8')
    return "<h1>错误：找不到 index.html</h1>"


# ---------- qwebchannel.js（桥接脚本，HTTP 页面无法直接加载 qrc:// 资源） ----------
_qwebchannel_js_cache = None


def _load_qwebchannel_js():
    """从 Qt 资源中读取 qwebchannel.js 内容并缓存（该文件不落盘，需用 QFile 读取）。"""
    global _qwebchannel_js_cache
    if _qwebchannel_js_cache is not None:
        return _qwebchannel_js_cache
    from PySide6.QtWebChannel import QWebChannel  # noqa: F401  触发资源注册
    from PySide6.QtCore import QFile, QIODevice
    f = QFile(":/qtwebchannel/qwebchannel.js")
    if f.open(QIODevice.OpenModeFlag.ReadOnly):
        _qwebchannel_js_cache = bytes(f.readAll())
        f.close()
    else:
        _qwebchannel_js_cache = b""
    return _qwebchannel_js_cache


@app.get("/qwebchannel.js")
async def qwebchannel_js():
    content = _load_qwebchannel_js()
    if content:
        return Response(content=content, media_type="application/javascript")
    raise HTTPException(404, "qwebchannel.js 未找到")


# ---------- 状态 ----------
@app.get("/api/status")
async def status():
    return {
        "status": "ok",
        "version": "3.0.0",
        "config": shared.cfg,
        "official_mc_dir": str(config.OFFICIAL_MC_DIR)
    }


# ---------- 版本 ----------
@app.get("/api/versions")
async def versions_list(directory: str = None):
    vm = shared.version_manager
    if directory:
        installed = vm.scan_directory(directory)
    else:
        installed = vm.get_installed(Path(shared.cfg["game_dir"]))
    return {"installed": installed, "available": []}


class InstallOfficialRequest(BaseModel):
    version_id: str
    game_dir: str = ""


@app.post("/api/versions/install_official")
async def install_official(req: InstallOfficialRequest):
    game_dir = req.game_dir if req.game_dir else shared.cfg["game_dir"]
    return await shared.download_manager.install_official(req.version_id, game_dir)


# ---------- 下载 ----------
@app.post("/api/download/cancel")
async def cancel_download():
    return await shared.download_manager.cancel_download()


@app.get("/api/download/history")
async def download_history():
    return shared.download_manager.history


# ---------- 账户 ----------
class AccountCreate(BaseModel):
    type: str
    data: dict = {}


@app.post("/api/accounts")
async def create_account(req: AccountCreate):
    if req.type == "offline":
        username = req.data.get("username", "Player")
        if not username:
            raise HTTPException(400, "用户名不能为空")
        return shared.account_manager.add_offline(username)
    raise HTTPException(400, "不支持的账户类型")


@app.get("/api/accounts")
async def list_accounts():
    return shared.account_manager.get_all()


# ---------- 启动（增强日志） ----------
class LaunchRequest(BaseModel):
    version_id: str
    account_id: str
    game_dir: str = ""



@app.post("/api/launch")
async def launch_game(req: LaunchRequest):
    account = shared.account_manager.get_by_id(req.account_id)
    if not account:
        raise HTTPException(404, "账户不存在")

    game_dir_path = Path(req.game_dir) if req.game_dir else Path(shared.cfg.get("game_dir", str(config.MC_DIR)))

    shared.log_queue.put(f"[启动] 使用游戏目录: {game_dir_path}")
    installed = [v["id"] for v in shared.version_manager.get_installed(game_dir_path)]
    shared.log_queue.put(f"[启动] 该目录下已安装版本: {installed}")

    if req.version_id not in installed:
        raise HTTPException(400, f"该版本未安装: {req.version_id}")

    await shared.launch_manager.launch(req.version_id, account, str(game_dir_path))
    return {"status": "launched"}

# ---------- 配置 ----------
class ConfigUpdate(BaseModel):
    java_path: str = ""
    game_dir: str = ""
    mod_dir: str = ""
    window_size: str = ""
    allow_drag: bool = None
    auto_start: bool = None
    max_memory: str = ""
    jvm_args: str = ""
    version_isolation: bool = None


@app.post("/api/config")
async def update_config(req: ConfigUpdate):
    if req.java_path: shared.cfg["java_path"] = req.java_path
    if req.game_dir: shared.cfg["game_dir"] = req.game_dir
    if req.mod_dir: shared.cfg["mod_dir"] = req.mod_dir
    if req.window_size: shared.cfg["window_size"] = req.window_size
    if req.allow_drag is not None: shared.cfg["allow_drag"] = req.allow_drag
    if req.auto_start is not None: shared.cfg["auto_start"] = req.auto_start
    if req.max_memory: shared.cfg["max_memory"] = req.max_memory
    if req.jvm_args is not None: shared.cfg["jvm_args"] = req.jvm_args
    if req.version_isolation is not None: shared.cfg["version_isolation"] = req.version_isolation
    config.save_config(shared.cfg)
    shared.launch_manager.java_path = shared.cfg.get("java_path", "java")
    return {"status": "ok"}


# ---------- 主题 ----------
class ThemeUpdate(BaseModel):
    type: str = "color"
    color: str = "#667eea"
    image: str = ""
    button_color: str = "#add8e6"


@app.post("/api/theme")
async def update_theme(req: ThemeUpdate):
    shared.cfg["theme"] = {
        "type": req.type,
        "color": req.color,
        "image": req.image,
        "button_color": req.button_color
    }
    config.save_config(shared.cfg)
    return {"status": "ok"}


# ---------- WebSocket ----------
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    shared.active_ws.append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        shared.active_ws.remove(websocket)


# ---------- 启动后端 ----------
def start_backend():
    uvicorn.run(app, host=config.API_HOST, port=config.API_PORT, log_level="warning")