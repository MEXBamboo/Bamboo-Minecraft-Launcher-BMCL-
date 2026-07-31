from launcher.base import BaseLauncher
import shared

class FabricLauncher(BaseLauncher):
    def get_classpath(self):
        cp = super().get_classpath()

        # 1. Fabric Loader
        loader_found = any("fabric-loader" in p.name for p in cp)
        if not loader_found:
            candidates = sorted(
                self.libs_dir.glob("net/fabricmc/fabric-loader/**/fabric-loader-*.jar"),
                key=lambda p: p.stat().st_size, reverse=True
            )
            if candidates:
                cp.append(candidates[0])
                shared.log_queue.put(f"[Fabric] 自动添加 Fabric Loader: {candidates[0].name}")

        # 2. ASM (智能选择最新完整版)
        has_asm = any("asm-" in p.name and p.suffix == '.jar' for p in cp)
        if not has_asm:
            asm_base = self.libs_dir / "org/ow2/asm"
            if asm_base.exists():
                asm_jars = sorted(
                    asm_base.glob("asm/*/asm-*.jar"),
                    key=lambda p: tuple(int(x) for x in p.stem.replace("asm-", "").split("."))
                )
                if asm_jars:
                    chosen_jar = asm_jars[-1]
                    ver = chosen_jar.parent.name
                    cp.append(chosen_jar)
                    shared.log_queue.put(f"[Fabric] 添加 ASM: {chosen_jar.name}")
                    for mod in ["asm-commons", "asm-tree", "asm-analysis", "asm-util"]:
                        mjar = asm_base / mod / ver / f"{mod}-{ver}.jar"
                        if mjar.exists():
                            cp.append(mjar)
                            shared.log_queue.put(f"[Fabric] 添加 {mod}: {mjar.name}")

        # 3. Mixin
        has_mixin = any("sponge-mixin" in p.name for p in cp) or any("mixin-" in p.name for p in cp)
        if not has_mixin:
            candidates = list(self.libs_dir.glob("net/fabricmc/sponge-mixin/**/sponge-mixin-*.jar"))
            candidates += list(self.libs_dir.glob("org/spongepowered/mixin/**/mixin-*.jar"))
            if candidates:
                latest = max(candidates, key=lambda p: p.stat().st_size)
                cp.append(latest)
                shared.log_queue.put(f"[Fabric] 自动添加 Mixin: {latest.name}")

        # 去重
        seen = set()
        unique = []
        for p in cp:
            if p not in seen:
                seen.add(p)
                unique.append(p)
        return unique