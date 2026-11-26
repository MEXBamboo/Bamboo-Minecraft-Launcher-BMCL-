import json
import os
import re
import shutil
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

        # 库目录：受版本隔离开关控制（开启=按版本分目录，关闭=共享主 libraries）
        self.isolated = bool(shared.cfg.get("version_isolation", True))
        self.libs_dir = cfg_module.get_libs_dir(game_dir, version_id, self.isolated)
        utils.ensure_dir(self.libs_dir)

        self.natives_dir = game_dir / "versions" / version_id / "natives"
        utils.ensure_dir(self.natives_dir)
        shared.log_queue.put(f"[版本隔离] {'开启' if self.isolated else '关闭'}，库目录: {self.libs_dir}")

        self.main_class, self.libs, self.jvm_args, self.game_args, self.assets_id, self.client_jar = self._load_version_data()

    def _read_json_safe(self, path: Path):
        try:
            return json.loads(path.read_bytes().decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            shared.log_queue.put(f"UTF-8 读取失败，尝试 GBK: {path.name}")
            return json.loads(path.read_bytes().decode('gbk', errors='replace'))

    @staticmethod
    def _matches_rule(rule):
        os_rule = rule.get("os", {})
        if os_rule:
            current_os = platform.system().lower()
            os_alias = {"osx": "darwin", "macos": "darwin", "mac": "darwin",
                        "windows": "windows", "win32": "windows", "linux": "linux"}
            name = os_rule.get("name")
            if name and os_alias.get(name.lower(), name.lower()) != current_os:
                return False
            arch = os_rule.get("arch")
            if arch:
                current_arch = platform.machine().lower()
                arch_alias = {"x86": "x86", "i386": "x86", "i686": "x86",
                              "amd64": "x86_64", "x86_64": "x86_64",
                              "aarch64": "aarch64", "arm64": "aarch64"}
                if arch_alias.get(arch, arch) != arch_alias.get(current_arch, current_arch):
                    return False
        # features 类规则（demo/自定义分辨率等）本启动器不涉及，视为不匹配
        if "features" in rule:
            return False
        return True

    def _apply_rules(self, rules):
        if not rules:
            return True
        for rule in rules:
            if self._matches_rule(rule):
                return rule.get("action", "allow") == "allow"
        return False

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
                        target = jvm_args if arg_type == "jvm" else game_args
                        for arg in data["arguments"][arg_type]:
                            if isinstance(arg, str):
                                target.append(arg)
                            elif isinstance(arg, dict):
                                if not self._apply_rules(arg.get("rules", [])):
                                    continue
                                val = arg.get("value")
                                if isinstance(val, str):
                                    target.append(val)
                                elif isinstance(val, list):
                                    target.extend(val)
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

    def copy_forge_version_libs(self):
        """版本隔离时，把 Forge 的「版本专属」jar 从共享 libraries 复制到版本专属目录。
        这些 jar 由 Forge 安装器生成、不在版本 JSON 的 libraries 列表里（client-srg/extra/slim、
        forge-client/universal、fmlcore/javafmllanguage/lowcodelanguage/mclanguage 等），
        但它们都位于「MC-MCP」「MC-Forge」命名的目录下，按目录模式整体复制即可一次性覆盖全部，
        无需逐个枚举，也无需全量镜像共享目录。"""
        if not self.isolated:
            return
        shared_libs = self.game_dir / "libraries"
        if not shared_libs.exists():
            return

        mc = mcp = forge = None
        for i, a in enumerate(self.game_args):
            if a == "--fml.mcVersion" and i + 1 < len(self.game_args):
                mc = self.game_args[i + 1]
            elif a == "--fml.mcpVersion" and i + 1 < len(self.game_args):
                mcp = self.game_args[i + 1]
            elif a == "--fml.forgeVersion" and i + 1 < len(self.game_args):
                forge = self.game_args[i + 1]

        src_dirs = []
        if mc and mcp:
            src_dirs.append(shared_libs / "net" / "minecraft" / "client" / f"{mc}-{mcp}")
        if mc and forge:
            forge_root = shared_libs / "net" / "minecraftforge"
            if forge_root.is_dir():
                for artifact_dir in forge_root.iterdir():
                    if artifact_dir.is_dir():
                        src_dirs.append(artifact_dir / f"{mc}-{forge}")

        count = 0
        for src_dir in src_dirs:
            if not src_dir.is_dir():
                continue
            for src in src_dir.rglob("*"):
                if not src.is_file():
                    continue
                rel = src.relative_to(shared_libs)
                dst = self.libs_dir / rel
                if dst.exists():
                    continue
                utils.ensure_dir(dst.parent)
                try:
                    shutil.copy2(src, dst)
                except Exception:
                    continue
                count += 1
        if count:
            shared.log_queue.put(f"[版本隔离] 复制 Forge 版本专属库 {count} 个文件")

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

    def _replace_vars(self, args):
        sep = ";" if platform.system() == "Windows" else ":"
        classpath_str = sep.join(p.as_posix() for p in self.get_classpath())
        mapping = {
            "${auth_player_name}": self.account.get("username", ""),
            "${auth_uuid}": self.account.get("uuid", ""),
            "${auth_access_token}": self.account.get("token", "0"),
            "${version_name}": self.version_id,
            "${game_directory}": self.game_dir.as_posix(),
            "${assets_root}": (self.game_dir / "assets").as_posix(),
            "${assets_index_name}": self.assets_id,
            "${user_type}": "mojang",
            "${version_type}": "Bamboo Minecraft Luncher",
            "${natives_directory}": self.natives_dir.as_posix(),
            "${launcher_name}": "BMCL",
            "${launcher_version}": "2.0",
            "${classpath}": classpath_str,
            "${classpath_separator}": sep,
            "${library_directory}": self.libs_dir.as_posix(),
        }
        cleaned = []
        for a in args:
            for k, v in mapping.items():
                a = a.replace(k, v)
            a = re.sub(r'\$\{[^}]*\}', '', a)
            if a.strip():
                cleaned.append(a)
        return cleaned

    def get_jvm_args(self):
        user_jvm_args = shared.cfg.get("jvm_args", "").strip()
        user_max_memory = shared.cfg.get("max_memory", "2G")

        if user_jvm_args:
            return [arg.strip() for arg in user_jvm_args.split() if arg.strip()]

        args = [f"-Xmx{user_max_memory}", "-Xms256M"]

        # 采用版本 JSON 自带的 jvm 参数（Forge 的 -p/-cp/--add-opens/--add-exports 等）
        args.extend(self._replace_vars(self.jvm_args))

        # 兜底：JSON 未提供 native 路径时补上
        if not any(a.startswith("-Djava.library.path") for a in args):
            args.append(f"-Djava.library.path={self.natives_dir.as_posix()}")

        # 兜底 --add-opens（Java 9+ 且 JSON 未提供时）
        if not any(a.startswith("--add-opens") for a in args):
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
        cleaned = self._replace_vars(self.game_args)
        final = []
        for i, arg in enumerate(cleaned):
            if arg.startswith('--') and '=' not in arg:
                if i + 1 >= len(cleaned) or cleaned[i + 1].startswith('--'):
                    continue
            final.append(arg)
        return final

    def build_command(self):
        jvm = self.get_jvm_args()

        # 兜底：老版本（minecraftArguments）JSON 未提供 classpath/module-path 时手动补充
        has_cp = any(a == "-cp" or a == "-classpath" or a.startswith("-cp=") or a.startswith("-classpath=") for a in jvm)
        has_mp = any(a == "-p" or a == "--module-path" or a.startswith("-p=") or a.startswith("--module-path=") for a in jvm)
        if not has_cp and not has_mp:
            classpath = self.get_classpath()
            sep = ";" if platform.system() == "Windows" else ":"
            classpath_str = sep.join(p.as_posix() for p in classpath)
            if self.use_module_path():
                module_jars = [p for p in classpath if "bootstraplauncher" in p.name.lower()]
                cp_jars = [p for p in classpath if p not in module_jars]
                if module_jars:
                    jvm += ["--module-path", sep.join(p.as_posix() for p in module_jars), "--add-modules", "ALL-MODULE-PATH"]
                if cp_jars:
                    jvm += ["-cp", sep.join(p.as_posix() for p in cp_jars)]
            else:
                jvm += ["-cp", classpath_str]

        cmd = [self.java_path] + jvm + [self.main_class] + self.get_game_args()
        return cmd