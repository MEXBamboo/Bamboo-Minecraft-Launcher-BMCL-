import os
import asyncio
import hashlib
import time
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import aiohttp
import utils
import config
import shared

class DownloadManager:
    def __init__(self):
        self.current_task: Optional[asyncio.Task] = None
        self.cancel_event = asyncio.Event()
        self.downloaded_bytes = 0
        self.speed_kbps = 0.0
        self.history_file = config.DOWNLOADS_DIR / "history.json"
        self.history = self._load_history()

    def _load_history(self):
        if self.history_file.exists():
            return json.loads(self.history_file.read_text())
        return []

    def _save_history(self):
        self.history_file.write_text(json.dumps(self.history, indent=2))

    async def download_file(self, session, url, dest, sha1=None):
        dest = Path(dest)
        if dest.exists() and sha1:
            try:
                with open(dest, 'rb') as f:
                    if hashlib.sha1(f.read()).hexdigest() == sha1:
                        return True, 0
            except:
                pass
        utils.ensure_dir(dest.parent)
        tmp = dest.with_suffix(dest.suffix + '.tmp')
        bytes_dl = 0
        try:
            async with session.get(url) as resp:
                resp.raise_for_status()
                with open(tmp, 'wb') as f:
                    async for chunk in resp.content.iter_chunked(8192):
                        if self.cancel_event.is_set():
                            raise asyncio.CancelledError()
                        f.write(chunk)
                        bytes_dl += len(chunk)
            if sha1:
                with open(tmp, 'rb') as f:
                    if hashlib.sha1(f.read()).hexdigest() != sha1:
                        try:
                            os.remove(tmp)
                        except:
                            pass
                        shared.log_queue.put(f"SHA1校验失败: {dest.name}")
                        return False, bytes_dl
            try:
                os.replace(tmp, dest)
            except PermissionError:
                shared.log_queue.put(f"文件被占用，等待重试: {dest.name}")
                await asyncio.sleep(1)
                try:
                    os.replace(tmp, dest)
                except PermissionError:
                    try:
                        if dest.exists():
                            os.remove(dest)
                        os.replace(tmp, dest)
                    except Exception as e2:
                        shared.log_queue.put(f"无法替换文件 {dest.name}: {e2}，跳过")
                        try:
                            os.remove(tmp)
                        except:
                            pass
                        return False, bytes_dl
            return True, bytes_dl
        except asyncio.CancelledError:
            try:
                os.remove(tmp)
            except:
                pass
            raise
        except Exception as e:
            shared.log_queue.put(f"下载错误: {dest.name} - {e}")
            try:
                os.remove(tmp)
            except:
                pass
            return False, bytes_dl

    async def install_official(self, version_id, game_dir_str: str = None):
        if self.current_task and not self.current_task.done():
            return {"error": "已有下载任务在进行中"}
        game_dir = Path(game_dir_str) if game_dir_str else Path(shared.cfg["game_dir"])
        isolated = bool(shared.cfg.get("version_isolation", True))
        version_lib_dir = config.get_libs_dir(game_dir, version_id, isolated)
        shared.log_queue.put(f"[版本隔离] {'开启' if isolated else '关闭'}，下载库目录: {version_lib_dir}")
        vm = shared.version_manager
        try:
            data = await vm.get_version_json(version_id, game_dir)
        except:
            available = await vm.get_available()
            url = None
            for v in available:
                if v["id"] == version_id:
                    url = v["url"]
                    break
            if not url:
                return {"error": f"未找到版本 {version_id}"}
            async with aiohttp.ClientSession() as s:
                async with s.get(url) as resp:
                    data = await resp.json()
            local = game_dir / "versions" / version_id / f"{version_id}.json"
            utils.ensure_dir(local.parent)
            local.write_text(json.dumps(data, indent=2))

        tasks_dict = {}
        client_url = data["downloads"]["client"]["url"]
        client_sha = data["downloads"]["client"]["sha1"]
        client_path = game_dir / "versions" / version_id / f"{version_id}.jar"
        tasks_dict[str(client_path)] = (client_url, client_path, client_sha)

        for lib in data.get("libraries", []):
            if "downloads" in lib and "artifact" in lib["downloads"]:
                art = lib["downloads"]["artifact"]
                lib_path = version_lib_dir / art["path"]
                if str(lib_path) not in tasks_dict:
                    tasks_dict[str(lib_path)] = (art["url"], lib_path, art.get("sha1"))

        tasks = list(tasks_dict.values())
        total = len(tasks)
        self.downloaded_bytes = 0
        self.speed_kbps = 0.0
        await shared.broadcast({"type": "download_start", "total": total})
        self.cancel_event.clear()
        sem = asyncio.Semaphore(8)
        failed = []

        async def bounded(url, dest, sha1):
            async with sem:
                ok, dl = await self.download_file(session, url, dest, sha1)
                if not self.cancel_event.is_set():
                    self.downloaded_bytes += dl
                    await shared.broadcast({
                        "type": "download_progress",
                        "downloaded_bytes": self.downloaded_bytes,
                        "speed": round(self.speed_kbps, 1)
                    })
                if not ok:
                    failed.append(str(dest))
                return ok

        async with aiohttp.ClientSession() as session:
            self.current_task = asyncio.ensure_future(
                asyncio.gather(*[bounded(u, d, s) for u, d, s in tasks])
            )
            try:
                results = await self.current_task
                success = all(results)
                status_text = "成功" if success else f"部分失败 ({len(failed)}个文件)"
                self.history.append({
                    "version": version_id,
                    "time": datetime.now().isoformat(),
                    "status": status_text
                })
                self._save_history()
                await shared.broadcast({"type": "download_complete", "success": success, "failed": failed})
                return {"status": "completed", "success": success}
            except asyncio.CancelledError:
                await shared.broadcast({"type": "download_cancelled"})
                self.history.append({
                    "version": version_id,
                    "time": datetime.now().isoformat(),
                    "status": "已取消"
                })
                self._save_history()
                return {"status": "cancelled"}

    async def cancel_download(self):
        if self.current_task and not self.current_task.done():
            self.cancel_event.set()
            self.current_task.cancel()
            try:
                await self.current_task
            except:
                pass
            return {"status": "cancelled"}
        return {"status": "没有活动任务"}