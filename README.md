# 饥荒联机版 · 人物制作工程

新角色从独立的分件样机开始。工具读取本机《饥荒联机版》的原生动作，生成角色动画、离线预览、测试报告和模组 ZIP。所有命令都在工程内工作，不会启动游戏、写入 mods 或操作存档。

[环境配置](docs/SETUP.md) · [从三视图到成品](docs/WORKFLOW.md) · [测试、发布与回退](docs/RELEASE.md)

![分件样机在三个方向的离线跑动预览](docs/images/run.gif)

### 本机开始

在本目录打开 PowerShell。新电脑先按[环境配置](docs/SETUP.md)安装依赖。下例中的 `mira` 是示例，第一次创建时就要选定长期使用的英文内部名。

```powershell
.\dst.ps1 doctor
.\dst.ps1 list
.\dst.ps1 new mira --name "米拉"
.\dst.ps1 build mira --extended --clips
```

先打开命令最后输出的预览目录，确认三方向、帽子、工具和骑乘，再替换 `characters/mira/art` 中的 17 张分件和 10 张界面图。重新运行 `build` 会读取改动，重复运行 `new` 会拒绝覆盖。

| 我要做什么 | 入口 |
|---|---|
| 调整显示名、性别、三维和版本 | `characters/<id>/character.json` |
| 画头发、服装、手脚 | `art/parts` 与[分件索引](docs/images/parts.png) |
| 调整位置、层级与关节 | `layout.json`，坐标约定见[制作流程](docs/WORKFLOW.md) |
| 编写角色台词与能力 | `lua/main.lua`、`mod/scripts/prefabs`、`mod/scripts/components` |
| 查看测试结果 | `build/<id>/<包摘要前12位>/` 下的 `poses.png`、`report.json` |
| 找到安装包 | `dist/<id>/`，文件名带 `-test` 的是测试包 |
| 改下一位角色的起点 | `templates/parts`。既有角色由各自的源码控制 |
| 查看已有角色 | `.\dst.ps1 list`，完整版的角色说明在对应目录的 README 中 |

### 两种绑定

**parts** 适合先完成可运行的人物原型。提供三方向、帽下头型、空手与握持、游戏原生动作和 UI 接入。样机图可以逐件替换。

**custom** 用于独立发束、表情、服装惯性及技能专属动作。角色目录负责划分图层与动作逻辑，公共工具负责打图集后的纹理转换、动画打包、回读和验证。详细接口见[制作流程](docs/WORKFLOW.md)。

测试包用于本地验收。`--release` 只是额外的离线检查，不会上传文件，也不代表素材授权或游戏内测试已通过。
