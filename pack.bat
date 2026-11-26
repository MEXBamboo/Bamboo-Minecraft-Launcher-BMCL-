pyinstaller --name BMCL \
    --windowed \
    --icon=BMCL.ico \
    --uac-admin \
    --add-data "index.html;." \
    --add-data "launcher;launcher" \
    --hidden-import=launcher.base \
    --hidden-import=launcher.fabric \
    --hidden-import=launcher.forge \
    --hidden-import=launcher.neoforge \
    --hidden-import=launcher.liteloader \
    --hidden-import=launcher.vanilla \
    --hidden-import=aiohttp \
    --hidden-import=uvicorn.logging \
    --hidden-import=uvicorn.loops.auto \
    --hidden-import=uvicorn.protocols.http.auto \
    --exclude-module=tkinter \
    --exclude-module=matplotlib \
    --exclude-module=numpy \
    --upx-dir C:\upx-4.0.2-win64 \
    main.py
pause