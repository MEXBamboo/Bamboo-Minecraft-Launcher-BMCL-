import json
from datetime import datetime, timedelta
from pathlib import Path
import aiohttp

class VersionManager:
    def __init__(self, mc_dir):
        self.mc_dir = mc_dir
        self.manifest_cache = None
        self.cache_time = None
        self.manifest_url = "https://launchermeta.mojang.com/mc/game/version_manifest.json"

    async def fetch_manifest(self):
        if self.manifest_cache and (datetime.now() - self.cache_time).seconds < 3600:
            return self.manifest_cache
        async with aiohttp.ClientSession() as s:
            async with s.get(self.manifest_url) as resp:
                data = await resp.json()
        self.manifest_cache = data
        self.cache_time = datetime.now()
        return data

    async def get_available(self):
        manifest = await self.fetch_manifest()
        return manifest["versions"]

    def get_installed(self, directory: Path = None):
        target = directory or self.mc_dir
        versions_dir = target / "versions"
        if not versions_dir.exists():
            return []
        installed = []
        for d in sorted(versions_dir.iterdir()):
            if d.is_dir() and (d / f"{d.name}.json").exists():
                installed.append({"id": d.name, "path": str(d)})
        return installed

    def scan_directory(self, directory: str):
        return self.get_installed(Path(directory))

    async def get_version_json(self, version_id, directory: Path = None):
        target = directory or self.mc_dir
        local = target / "versions" / version_id / f"{version_id}.json"
        if local.exists():
            return json.loads(local.read_text())
        raise FileNotFoundError(f"版本 {version_id} 未在 {target} 中找到")