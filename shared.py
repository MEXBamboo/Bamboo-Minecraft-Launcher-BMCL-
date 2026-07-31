import queue
import asyncio
import config

# 全局配置对象（加载一次）
cfg = config.load_config()

# 日志队列
log_queue = queue.Queue()

# WebSocket 连接列表
active_ws = []

# 管理器实例（由 app.py 初始化后赋值）
account_manager = None
version_manager = None
download_manager = None
launch_manager = None

async def broadcast(msg: dict):
    for ws in active_ws:
        try:
            await ws.send_json(msg)
        except:
            pass