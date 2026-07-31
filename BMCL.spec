# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None

# 需要额外添加的数据文件（index.html 和 launcher 包）
added_files = [
    ('index.html', '.'),
    ('launcher', 'launcher'),
]

# 隐藏导入（动态导入的模块）
hidden_imports = [
    'launcher.base',
    'launcher.fabric',
    'launcher.forge',
    'launcher.neoforge',
    'launcher.liteloader',
    'launcher.vanilla',
    'aiohttp',
    'uvicorn.logging',
    'uvicorn.loops.auto',
    'uvicorn.protocols.http.auto',
    'uvicorn.lifespan.off',
]

# 排除大型无用模块，减小体积
excluded_modules = [
    'tkinter',
    'matplotlib',
    'numpy',
    'pandas',
    'PIL',
    'scipy',
    'tornado',
    'jinja2',
    'markupsafe',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='BMCL',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,           # 启用 UPX 压缩（需要安装 upx 并在 PATH 中）
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,      # 不显示控制台窗口，发布时改为 False
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='bmcl.ico',    # 程序图标
)

# 如果要生成单个 exe 文件，取消下面两行的注释，并注释掉上面的 exe 块
# exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='BMCL', debug=False, ...)
# coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=True, upx_exclude=[], name='BMCL')