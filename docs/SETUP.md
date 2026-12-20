# 环境与迁移

本机若已有 `local.json`、Node 依赖和可用的 Python，直接执行 `.\dst.ps1 doctor`。以下是迁移到另一台 Windows 电脑的步骤。

## 1. 工具与资源

- 已验证 Python 3.13.14、Node.js 24.15.0、npm 11.12.1。依赖版本保存在 `requirements.txt` 与 `package-lock.json`。
- 本机需要《饥荒联机版》的 `data/anim`，以及 Don't Starve Mod Tools 下的 `mod_tools/tools/bin/TextureConverter.exe`。仓库不包含游戏文件和转换器。
- Git 用于保存版本。解压通用模板也可以先构建，再自行初始化 Git。

## 2. 安装依赖

在项目根目录执行。若 Python 启动器为 `python`，第一行可改为 `python -m venv .venv`。请使用标准包含 pip 的 Python 3.13。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci --ignore-scripts --no-audit --no-fund
Copy-Item local.example.json local.json
```

只在首次配置时复制示例。编辑 `local.json`，让 `game` 指向包含 `data` 的游戏根目录，`converter` 指向实际可执行文件，`python` 指向 Python 可执行文件。JSON 中可使用正斜杠。`DST_GAME` 和 `DST_CONVERTER` 环境变量优先于本机配置。

## 3. 验证

```powershell
.\dst.ps1 doctor
npm.cmd test
.\.venv\Scripts\python.exe tools/test_project.py
```

若 PowerShell 无法运行本地脚本，可直接用所配置的 Python 运行 `python -X utf8 dst.py doctor`，其他命令同理。两个快速测试不读取游戏文件。完整构建另需本机动画库与转换器。

## 常见问题

| 现象 | 处理 |
|---|---|
| 找不到 canvas 或原生模块 | 在当前电脑重新运行 npm ci，避免复制其他系统的 node_modules |
| Python 缺包 | 检查 local.json 的解释器，用同一个解释器运行 pip |
| 缺少 player_*.zip | 核对 game 是否误指向 bin64、mods 或单机版 |
| 图块为空、尺寸错误 | 查输出中的文件名。保留透明通道和原画布尺寸，检查是否整层透明 |
| 修改后仍看见旧版本 | 看终端退出码及本次输出目录。失败不会覆盖上一次成功的包 |
| 需要完整堆栈 | PowerShell 执行 `$env:DST_DEBUG = "1"`，然后重跑失败命令 |
