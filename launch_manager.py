import json
import asyncio
import aiohttp
import subprocess
import threading
import shutil
from datetime import datetime
from pathlib import Path
import platform
import utils
import shared
import config as cfg_module
from launcher.base import BaseLauncher
from launcher.fabric import FabricLauncher
from launcher.forge import ForgeLauncher
from launcher.neoforge import NeoForgeLauncher
from launcher.liteloader import LiteLoaderLauncher
from launcher.vanilla import VanillaLauncher

class LaunchManager:
    def __init__(self, mc_dir):
        self.mc_dir = mc_dir
        self.java_path = shared.cfg.get("java_path", "java")

    def _select_launcher(self, version_id, game_dir, account):
        json_path = game_dir / "versions" / version_id / f"{version_id}.json"
        if not json_path.exists():
            raise FileNotFoundError(f"版本 {version_id} 未找到")
        data = json.loads(json_path.read_text(encoding='utf-8'))
        main_class = data.get("mainClass", "").lower()

        if "fabricmc" in main_class:
            return FabricLauncher(version_id, game_dir, account, self.java_path)
        elif "liteloader" in main_class:
            return LiteLoaderLauncher(version_id, game_dir, account, self.java_path)
        elif "neoforged" in main_class or "neoforge" in main_class:
            return NeoForgeLauncher(version_id, game_dir, account, self.java_path)
        elif "forge" in main_class or "cpw.mods" in main_class:
            return ForgeLauncher(version_id, game_dir, account, self.java_path)
        else:
            return VanillaLauncher(version_id, game_dir, account, self.java_path)

    async def _download_missing_libs(self, launcher: BaseLauncher):
        missing = launcher.get_missing_libs()
        if not missing:
            shared.log_queue.put("所有库文件已就绪")
            return

        shared.log_queue.put(f"发现 {len(missing)} 个缺失的库文件，开始自动下载...")
        dm = shared.download_manager
        sem = asyncio.Semaphore(8)

        async def download_one(url, dest, sha1):
            async with sem:
                async with aiohttp.ClientSession() as session:
                    ok, _ = await dm.download_file(session, url, dest, sha1)
                    if ok:
                        shared.log_queue.put(f"已下载: {dest.name}")
                    else:
                        shared.log_queue.put(f"下载失败: {dest.name}")
                    return ok

        tasks = [download_one(url, dest, sha1) for url, dest, sha1 in missing]
        await asyncio.gather(*tasks)

    async def launch(self, version_id, account, game_dir_str=None):
        target = Path(game_dir_str) if game_dir_str else Path(shared.cfg.get("game_dir", str(cfg_module.MC_DIR)))

        # 版本隔离由 BaseLauncher（libs_dir 检测）和 download_manager（get_version_lib_dir）
        # 在内部处理，这里统一使用根游戏目录，避免路径重复拼接导致找不到版本文件。
        actual_target = target

        # 清理旧的 natives 和 classpath 缓存
        natives_dir = actual_target / "versions" / version_id / "natives"
        if natives_dir.exists():
            shutil.rmtree(natives_dir, ignore_errors=True)
            shared.log_queue.put("已清理旧的 natives 目录")
        cp_file = actual_target / "versions" / version_id / "classpath.txt"
        if cp_file.exists():
            cp_file.unlink(missing_ok=True)

        log_dir = cfg_module.BASE_DIR / "launcher_logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"launch_{version_id}_{timestamp}.log"

        try:
            # 创建适配器
            launcher = self._select_launcher(version_id, actual_target, account)

            # 版本隔离：复制 Forge 版本专属 jar（安装器生成、不在 JSON 列表里）
            launcher.copy_forge_version_libs()

            # 自动下载缺失库
            await self._download_missing_libs(launcher)

            # 构建命令
            cmd = launcher.build_command()

            with open(log_file, "w", encoding="utf-8") as f:
                f.write(f"启动版本: {version_id}\n游戏目录: {actual_target}\n账户: {account.get('username','')}\n命令: {' '.join(cmd)}\n\n游戏输出:\n")

            shared.log_queue.put(f"启动命令: {' '.join(cmd)}")
            shared.log_queue.put(f"日志文件: {log_file}")

            p = subprocess.Popen(cmd, cwd=str(actual_target), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, encoding='utf-8',
                                 errors='replace', bufsize=1)

            def reader():
                with open(log_file, "a", encoding="utf-8") as f:
                    for line in p.stdout:
                        stripped = line.strip()
                        shared.log_queue.put(stripped)
                        f.write(stripped + "\n")
                        f.flush()
                p.stdout.close()
                p.wait()
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(f"\n退出码: {p.returncode}\n")

            threading.Thread(target=reader, daemon=True).start()
        except Exception as e:
            shared.log_queue.put(f"[错误] 启动失败: {str(e)}")
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"启动异常: {str(e)}\n")