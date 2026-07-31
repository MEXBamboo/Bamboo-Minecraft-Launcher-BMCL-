import json
import re
import subprocess
import platform
import urllib.parse
import zipfile
from pathlib import Path
import utils
import shared
import config as cfg_module

class BaseLauncher:
    def __init__(self, version_id, game_dir: Path, account: dict, java_path: str):
        self.version_id = version_id
        self.game_dir = game_dir
        self.account = account
        self.java_path = java_path or "java"

        # 版本专属库目录
        version_lib_dir = game_dir / "versions" / version_id / "libraries"
        if version_lib_dir.exists() and any(version_lib_dir.iterdir()):
            self.libs_dir = version_lib_dir
        else:
            self.libs_dir = game_dir / "libraries"

        self.natives_dir = game_dir / "versions" / version_id / "natives"
        utils.ensure_dir(self.natives_dir)

        self.main_class, self.libs, self.jvm_args, self.game_args, self.assets_id, self.client_jar = self._load_version_data()

    def _read_json_safe(self, path: Path):
        try:
            return json.loads(path.read_bytes().decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            shared.log_queue.put(f"UTF-8 读取失败，尝试 GBK: {path.name}")
            return json.loads(path.read_bytes().decode('gbk', errors='replace'))

    def _load_version_data(self):
        all_libs = []
        jvm_args = []
        game_args = []
        main_class = None
        assets_id = None
        client_jar_path = None
        visited = set()
        current_id = self.version_id

        while current_id and current_id not in visited:
            visited.add(current_id)
            json_path = self.game_dir / "versions" / current_id / f"{current_id}.json"
            if not json_path.exists():
                raise FileNotFoundError(f"版本 {current_id} 未找到")
            data = self._read_json_safe(json_path)

            if main_class is None and "mainClass" in data:
                main_class = data["mainClass"]
            if assets_id is None and "assets" in data:
                assets_id = data["assets"]

            if client_jar_path is None and "downloads" in data and "client" in data["downloads"]:
                dl = data["downloads"]["client"]
                path_str = dl.get("path")
                if path_str:
                    client_jar_path = self.game_dir / "versions" / current_id / path_str
                else:
                    parsed = urllib.parse.urlparse(dl["url"])
                    filename = Path(parsed.path).name
                    client_jar_path = self.game_dir / "versions" / current_id / filename

            if "arguments" in data:
                for arg_type in ("jvm", "game"):
                    if arg_type in data["arguments"]:
                        for arg in data["arguments"][arg_type]:
                            if isinstance(arg, str):
                                if arg_type == "jvm":
                                    jvm_args.append(arg)
                                else:
                                    game_args.append(arg)
                            elif isinstance(arg, dict):
                                val = arg.get("value")
                                if isinstance(val, str):
                                    if arg_type == "jvm":
                                        jvm_args.append(val)
                                    elif arg_type == "game":
                                        game_args.append(val)
                                elif isinstance(val, list):
                                    if arg_type == "jvm":
                                        jvm_args.extend(val)
                                    elif arg_type == "game":
                                        game_args.extend(val)
            else:
                jvm_args.append("-Djava.library.path=${natives_directory}")
                game_args.extend(data.get("minecraftArguments", "").split())

            for lib in data.get("libraries", []):
                lib_name = lib.get("name", "")
                if lib_name and any(l.get("name") == lib_name for l in all_libs):
                    continue
                all_libs.append(lib)

            current_id = data.get("inheritsFrom", None)

        if not main_class:
            main_class = "net.minecraft.client.main.Main"
        if not assets_id:
            assets_id = "legacy"

        if client_jar_path is None or not client_jar_path.exists():
            client_jar_path = self.game_dir / "versions" / self.version_id / f"{self.version_id}.jar"

        return main_class, all_libs, jvm_args, game_args, assets_id, client_jar_path

    def _extract_natives(self, lib):
        os_name = platform.system().lower()
        if os_name == "windows":
            native_keys = ["natives-windows", "natives-windows-64", "natives-windows-x86_64"]
        elif os_name == "linux":
            native_keys = ["natives-linux"]
        elif os_name == "darwin":
            native_keys = ["natives-macos", "natives-osx"]
        else:
            return
        if "natives" not in lib:
            return
        native_map = lib["natives"]
        if not isinstance(native_map, dict):
            return
        chosen = None
        for key in native_keys:
            if key in native_map:
                chosen = native_map[key]
                break
        if not chosen:
            return
        if "downloads" in lib and "classifiers" in lib["downloads"]:
            classifiers = lib["downloads"]["classifiers"]
            if chosen in classifiers:
                art = classifiers[chosen]
                jar_path = self.libs_dir / art["path"]
                if jar_path.exists():
                    try:
                        with zipfile.ZipFile(jar_path, 'r') as zf:
                            for name in zf.namelist():
                                if not (name.endswith('.dll') or name.endswith('.so') or name.endswith('.dylib')):
                                    continue
                                zf.extract(name, self.natives_dir)
                    except Exception as e:
                        shared.log_queue.put(f"解压 native 失败: {jar_path.name} - {e}")

    def get_missing_libs(self):
        missing = []
        for lib in self.libs:
            if "downloads" in lib and "artifact" in lib["downloads"]:
                art = lib["downloads"]["artifact"]
                dest = self.libs_dir / art["path"]
                if not dest.exists():
                    missing.append((art["url"], dest, art.get("sha1")))
        if not self.client_jar.exists():
            # 理论上不应该发生，但可以在此补充
            pass
        return missing

    def use_module_path(self):
        return False

    def get_classpath(self):
        cp = [self.client_jar]
        for lib in self.libs:
            if "downloads" in lib and "artifact" in lib["downloads"]:
                art = lib["downloads"]["artifact"]
                path = self.libs_dir / art["path"]
                if path.exists():
                    cp.append(path)
            self._extract_natives(lib)
        seen = set()
        unique = []
        for p in cp:
            if p not in seen:
                seen.add(p)
                unique.append(p)
        return unique

    def get_jvm_args(self):
        user_jvm_args = shared.cfg.get("jvm_args", "").strip()
        user_max_memory = shared.cfg.get("max_memory", "2G")

        if user_jvm_args:
            return [arg.strip() for arg in user_jvm_args.split() if arg.strip()]

        args = [
            f"-Djava.library.path={self.natives_dir.as_posix()}",
            f"-Xmx{user_max_memory}",
            "-Xms256M",
        ]

        try:
            result = subprocess.run([self.java_path, "-version"], capture_output=True, text=True, errors='replace', timeout=5)
            version_output = result.stderr + result.stdout
            if 'version "1.' not in version_output and 'version "1.8' not in version_output:
                args += [
                    "--add-opens", "java.base/java.lang=ALL-UNNAMED",
                    "--add-opens", "java.base/java.lang.reflect=ALL-UNNAMED",
                    "--add-opens", "java.base/java.lang.invoke=ALL-UNNAMED",
                    "--add-opens", "java.base/java.net=ALL-UNNAMED",
                    "--add-opens", "java.base/sun.security.util=ALL-UNNAMED",
                    "--add-opens", "java.base/java.util=ALL-UNNAMED",
                    "--add-opens", "java.desktop/java.awt=ALL-UNNAMED",
                    "--add-opens", "java.desktop/javax.swing=ALL-UNNAMED",
                ]
        except Exception:
            pass

        return args

    def get_game_args(self):
        def replace_vars(args):
            cleaned = []
            for a in args:
                a = a.replace("${auth_player_name}", self.account.get("username", ""))
                a = a.replace("${auth_uuid}", self.account.get("uuid", ""))
                a = a.replace("${auth_access_token}", self.account.get("token", "0"))
                a = a.replace("${version_name}", self.version_id)
                a = a.replace("${game_directory}", self.game_dir.as_posix())
                a = a.replace("${assets_root}", (self.game_dir / "assets").as_posix())
                a = a.replace("${assets_index_name}", self.assets_id)
                a = a.replace("${user_type}", "mojang")
                a = a.replace("${version_type}", "Bamboo Minecraft Luncher")
                a = a.replace("${natives_directory}", self.natives_dir.as_posix())
                a = a.replace("${launcher_name}", "BMCL")
                a = a.replace("${launcher_version}", "2.0")
                a = re.sub(r'\$\{[^}]*\}', '', a)
                if a.strip():
                    cleaned.append(a)
            final = []
            skip = False
            for i, arg in enumerate(cleaned):
                if skip:
                    skip = False
                    continue
                if arg.startswith('--') and '=' not in arg:
                    if i + 1 >= len(cleaned) or cleaned[i + 1].startswith('--'):
                        continue
                final.append(arg)
            return final

        return replace_vars(self.game_args)

    def build_command(self):
        classpath = self.get_classpath()
        sep = ";" if platform.system() == "Windows" else ":"
        classpath_str = sep.join(p.as_posix() for p in classpath)

        jvm = self.get_jvm_args()

        if self.use_module_path():
            jvm = [arg for arg in jvm if not arg.startswith("-cp") and not arg.startswith("-classpath")]
            jvm += ["--module-path", classpath_str, "--add-modules", "ALL-MODULE-PATH"]
        else:
            if not any(a.startswith("-cp") for a in jvm):
                jvm += ["-cp", classpath_str]

        cmd = [self.java_path] + jvm + [self.main_class] + self.get_game_args()
        return cmd