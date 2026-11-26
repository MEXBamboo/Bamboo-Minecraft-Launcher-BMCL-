import json
import sys
import socket
import os
from pathlib import Path

BASE_DIR = Path.home() / ".mc_launcher"
BASE_DIR.mkdir(exist_ok=True)

def detect_official_mc_dir():
    if sys.platform == "win32":
        return Path(os.getenv("APPDATA", "")) / ".minecraft"
    elif sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "minecraft"
    else:
        return Path.home() / ".minecraft"

OFFICIAL_MC_DIR = detect_official_mc_dir()
MC_DIR = OFFICIAL_MC_DIR if OFFICIAL_MC_DIR.exists() else BASE_DIR / ".minecraft"
MC_DIR.mkdir(parents=True, exist_ok=True)

LAUNCHER_CONFIG = BASE_DIR / "launcher_config.json"
DOWNLOADS_DIR = BASE_DIR / "downloads"
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

API_HOST = "127.0.0.1"
API_PORT = get_free_port()

def load_config():
    if LAUNCHER_CONFIG.exists():
        return json.loads(LAUNCHER_CONFIG.read_text())
    return {
        "java_path": "",
        "game_dir": str(MC_DIR),
        "mod_dir": str(BASE_DIR / "mods"),
        "theme": {"type": "color", "color": "#667eea", "image": "", "button_color": "#add8e6"},
        "window_size": "800x600",
        "allow_drag": True,
        "auto_start": False,
        "max_memory": "2G",
        "jvm_args": "",
        "version_isolation": True
    }

def save_config(cfg):
    LAUNCHER_CONFIG.write_text(json.dumps(cfg, indent=2))

# 版本专属库目录
def get_version_lib_dir(game_dir: str | Path, version_id: str) -> Path:
    return Path(game_dir) / "versions" / version_id / "libraries"

# 库目录（受版本隔离开关控制：开启时按版本分目录，关闭时共享主 libraries）
def get_libs_dir(game_dir: str | Path, version_id: str, isolated: bool = True) -> Path:
    if isolated:
        return get_version_lib_dir(game_dir, version_id)
    return Path(game_dir) / "libraries"