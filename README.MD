# BMCL – Bamboo Minecraft Launcher
[中文](#中文) | [English](#English)

## 中文
### 简介
- BMCL（Bamboo Minecraft Launcher）是一款基于 PySide6 + FastAPI + 现代 Web 前端 的 Minecraft 启动器。它采用前后端分离架构，后端提供 RESTful API 和 WebSocket 实时日志推送，前端使用 QWebEngineView 渲染一个可拖拽、可自定义主题的图形界面。

### 主要功能
- 离线账户管理：自动生成符合 Minecraft 官方规范的离线 UUID（基于 OfflinePlayer: 的 MD5 变体）。

- 官方版本下载：从 Mojang 元数据自动解析并下载完整客户端及所有依赖库（支持并发下载，可取消）。

- 多加载器支持：完美支持 Vanilla、Fabric、Forge、NeoForge、LiteLoader，启动时自动识别。

- 智能依赖补全：启动前自动检测并下载缺失的库文件（包括原生库 .dll/.so/.dylib）。

- 主题自定义：支持纯色背景或本地图片背景，并自由调整按钮颜色，实时应用。

- 实时日志推送：通过 WebSocket 将游戏启动日志实时显示在界面上，无需手动查看文件。

- 高级 JVM 调优：支持自定义最大内存（-Xmx）、JVM 参数（包括 Java 9+ 模块化 --add-opens 参数）。

- 版本隔离（实验性）：可将不同版本的库文件分开存储，避免文件冲突。

- 浮窗式按钮：主界面五个大按钮可随意拖拽，交互灵动，并带有重力下落动画。

- 一体化设置：包含一般设置（Java 路径、窗口大小、允许拖动、开机自启）和高级设置（内存、自定义 JVM 参数）。

### 技术栈

- 桌面框架	PySide6 (Qt for Python)
- 渲染引擎	QtWebEngineWidgets
- 后端服务	FastAPI + Uvicorn（异步）
- 前后端通信	WebSocket + QWebChannel
- 网络请求	aiohttp（异步高性能下载）
- 编程语言	Python 3.14
### 依赖库
```
requirements.txt:
    PySide6>=6.0.0
    fastapi>=0.100.0
    uvicorn>=0.20.0
    pydantic>=2.0.0
    aiohttp>=3.8.0
```
### 安装与运行
- 克隆仓库到本地：
```
git clone https://github.com/yourname/BMCL.git
cd BMCL
```
安装 Python 依赖：
```
pip install -r requirements.txt
```
如果下载缓慢，可使用国内镜像：
```
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```
启动程序：
```
python main.py
```
打包为可执行文件
项目根目录提供了 pack.bat（Windows 示例脚本），利用 PyInstaller 打包：
```
pyinstaller --name BMCL --windowed --add-data "index.html;." --add-data "launcher;launcher" --hidden-import=launcher.base --hidden-import=launcher.fabric --hidden-import=launcher.forge --hidden-import=launcher.neoforge --hidden-import=launcher.liteloader --hidden-import=launcher.vanilla --hidden-import=aiohttp --hidden-import=uvicorn.logging --exclude-module=tkinter --exclude-module=matplotlib --exclude-module=numpy main.py
```
完整的打包参数请参考项目中的 pack.bat 文件。打包前请确保已安装 PyInstaller：
```
pip install pyinstaller
```

目录结构说明
~~~
BMCL/
├── main.py # 程序主入口
├── main_window.py # Qt 主窗口（承载 WebView）
├── app.py # FastAPI 后端核心
├── bridge.py # Qt 与 JavaScript 的桥接对象
├── config.py # 配置文件读写与路径管理
├── shared.py # 全局共享对象（日志队列、配置等）
├── utils.py # 通用工具函数（UUID 生成等）
├── account_manager.py # 账户管理（离线/在线）
├── version_manager.py # 版本管理（扫描、元数据获取）
├── download_manager.py # 异步下载管理（带进度、取消）
├── launch_manager.py # 启动流程编排（选加载器、补库、执行）
├── launcher/ # 各类加载器实现
│ ├── base.py # 加载器基类（解析 JSON、构建 Classpath）
│ ├── vanilla.py # 原版启动器
│ ├── fabric.py # Fabric 启动器（自动补全 Mixin/ASM）
│ ├── forge.py # Forge 启动器（模块化模式）
│ ├── neoforge.py # NeoForge 启动器
│ └── liteloader.py # LiteLoader 启动器
├── index.html # 前端界面（HTML + CSS + JavaScript）
├── pack.bat # Windows 打包脚本
└── requirements.txt # 项目依赖列表
~~~
### 贡献指南
- 欢迎提交 Issue 和 Pull Request。请确保代码符合 PEP8 规范，并为新增功能提供必要的测试说明。若涉及前端修改，请尽量保持界面风格统一。

### 开源许可证
- 本项目采用 MIT License，允许自由使用、修改和分发。
### 鸣谢

- 感谢AI时代，Deepseek AI在本项目中起到了很大的作用

###### 悄悄话

- 本项目没有团队，全栈由作者一人开发。

## English
### Introduction
- BMCL (Bamboo Minecraft Launcher) is a Minecraft launcher built with PySide6 + FastAPI + a modern Web frontend. It adopts a decoupled architecture: the backend provides RESTful APIs and WebSocket real-time logging, while the frontend is rendered by QWebEngineView with draggable buttons and customizable themes.

### Features
- Offline account management: Automatically generates UUIDs compliant with Minecraft's offline player algorithm (based on OfflinePlayer: MD5 variant).

- Official version downloading: Parses Mojang metadata and downloads the client jar along with all required libraries (concurrent, cancellable).

- Multi-loader support: Seamlessly supports Vanilla, Fabric, Forge, NeoForge, and LiteLoader, auto-detected at launch.

- Smart dependency completion: Automatically detects and downloads missing libraries and native binaries (.dll/.so/.dylib) before launch.

- Theme customization: Choose a solid color or a local image as the background, and customize the button color – applied in real time.

- Real-time logging: Game logs are streamed live to the UI via WebSocket, no need to check log files manually.

- Advanced JVM tuning: Customize max memory (-Xmx) and pass arbitrary JVM arguments (including Java 9+ module --add-opens options).

- Version isolation (experimental): Stores libraries separately for each version to avoid conflicts.

- Floating buttons: Five main buttons can be freely dragged around the window with a gravity-fall animation.

- All-in-one settings: Includes general settings (Java path, window size, allow drag, auto-start) and advanced settings (memory, custom JVM args).

### Tech
- Layer	Technology
- Desktop Framework	PySide6 (Qt for Python)
- Web Rendering Engine	QtWebEngineWidgets
- Backend Server	FastAPI + Uvicorn (async)
- Frontend Communication	WebSocket + QWebChannel
- HTTP Client	aiohttp (async, high-performance)
- Language	Python 3.14
### Dependencies
```
requirements.txt:
    PySide6>=6.0.0
    fastapi>=0.100.0
    uvicorn>=0.20.0
    pydantic>=2.0.0
    aiohttp>=3.8.0
```
### Installation & Usage
Clone the repository:
```
git clone https://github.com/yourname/BMCL.git
cd BMCL
```
Install dependencies:
```
pip install -r requirements.txt
```
Use a mirror if the download is slow:
```
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```
Run the launcher:
```
python main.py
```
### Packaging
A sample pack.bat (for Windows) is provided in the root directory. It uses PyInstaller to create a standalone executable:
```
pyinstaller --name BMCL --windowed --add-data "index.html;." --add-data "launcher;launcher" --hidden-import=launcher.base --hidden-import=launcher.fabric --hidden-import=launcher.forge --hidden-import=launcher.neoforge --hidden-import=launcher.liteloader --hidden-import=launcher.vanilla --hidden-import=aiohttp --hidden-import=uvicorn.logging --exclude-module=tkinter --exclude-module=matplotlib --exclude-module=numpy main.py
```
Check pack.bat for the full command. Make sure PyInstaller is installed:
~~~
pip install pyinstaller
~~~
Project Structure
~~~
BMCL/
├── main.py # Entry point
├── main_window.py # Qt main window (hosts WebView)
├── app.py # FastAPI backend core
├── bridge.py # Qt ↔ JavaScript bridge
├── config.py # Configuration & path management
├── shared.py # Shared globals (log queue, config, etc.)
├── utils.py # Utilities (UUID generation, etc.)
├── account_manager.py # Account management (offline/online)
├── version_manager.py # Version scanning & metadata
├── download_manager.py # Async download manager (progress, cancel)
├── launch_manager.py # Launch orchestration (select launcher, download libs, execute)
├── launcher/ # Launcher implementations
│ ├── base.py # Base launcher (JSON parsing, Classpath building)
│ ├── vanilla.py # Vanilla launcher
│ ├── fabric.py # Fabric launcher (auto-adds Mixin/ASM)
│ ├── forge.py # Forge launcher (module-path mode)
│ ├── neoforge.py # NeoForge launcher
│ └── liteloader.py # LiteLoader launcher
├── index.html # Frontend UI (HTML + CSS + JavaScript)
├── pack.bat # Windows packaging script
└── requirements.txt # Project dependencies
~~~
### Contributing
- Issues and Pull Requests are welcome. Please ensure your code follows PEP8 and provide a brief description of new features or fixes. If you modify the frontend, try to keep the UI style consistent.

### License
- This project is licensed under the MIT License – feel free to use, modify, and distribute it.
### Acknowledgements
- Thanks to the AI era, Deepseek AI has played a significant role in this project.

###### Whisper
- This project has no team; the full stack is developed by the author alone.

# Thanks for using BMCL!