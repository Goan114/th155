# TH155 原生行为还原

《东方凭依华 ～ Antinomy of Common Flowers》**1.21b** 的 Windows x86 原生运行时重实现。C++ 提供输入、角色与场景运行时、绘制和音频服务，Squirrel VM 执行从开发者本地游戏中读取的原版脚本。整体方法与边界见[还原思路](th155_native/docs/restoration-approach.md)。

这是持续开发中的还原工程。已有功能、有限验收记录和待完成事项见[交接说明](th155_native/docs/handoff.md)；不能把构建成功或少量流程通过等同于全游戏完成，也尚未达到原版 EXE 二进制或哈希一致。

## 先下载什么

在 [Release 页面](https://github.com/Goan114/th155/releases/tag/handoff-20261205) 下载 **`th155-delivery-20261205.zip`**。这是 2026-12-05 的开发交付快照，约 123.6 MiB，提供固定编译工具链、SDK、固定着色器头、测试夹具，以及当时的源码、程序和交接文档。

**该 ZIP 不含原版游戏 EXE、PAK，也不含完整的预处理运行资源，因此解压后不能直接当作完整游戏运行。** 仓库源码用于后续开发，ZIP 用于导入与该快照匹配的本地开发输入；不要把 ZIP 中的旧源码覆盖到最新仓库。

ZIP 的 SHA-256：

```text
e17b8af36d464f1a62c8dc0f5e3810908dbc2f1dc3b100e02a5ab439fed5f3ac
```

可在 PowerShell 检查：

```powershell
Get-FileHash "C:/Downloads/th155-delivery-20261205.zip" -Algorithm SHA256
```

## 开发环境

| 项目 | 要求及用途 |
| --- | --- |
| 系统 | Windows；构建目标为 x86，64 位 Windows 也可运行 |
| Python | 3.11 或更新版本，用于导入、资源准备和验证 |
| C++ 编译器 | **VS2015 Update 3 build 24210**，`_MSC_FULL_VER == 190024210`；交付 ZIP 提供匹配的私有工具链 |
| 浮点选项 | 默认 `/fp:strict`；`btGjkEpa2.cpp` 延续工程的 `/fp:fast` 设置 |
| 原版输入 | 开发者本地持有的 1.21b 游戏，至少包括 `th155.exe`、`th155.pak`、`th155b.pak` 和配置文件 |
| 资源处理依赖 | Pillow 与 FFmpeg；FFmpeg 仅在准备 BGM 时使用，游戏运行时不调用它 |

不要直接换成系统中另一个版本的 MSVC。项目会校验固定编译器，并在本地目录中构建，无需改动系统 Visual Studio 安装。

## 从仓库开始构建

以下命令均在仓库根目录的 PowerShell 执行。路径示例需要替换成自己的实际路径。

```powershell
git clone https://github.com/Goan114/th155.git
cd th155

# 只导入固定开发输入；不会用 ZIP 中的源码覆盖仓库源码。
python tools/import-local-inputs.py "C:/Downloads/th155-delivery-20261205.zip"

# 如需在本机生成资源，安装图像处理依赖，并确认 FFmpeg 可用。
python -m pip install -r th155_native/requirements-resource-tools.txt
ffmpeg -version

# 使用项目固定的 VS2015 x86 工具链编译。
.\th155_native\build.cmd
```

构建完成后，窗口程序为 `th155_native/bin/th155-native.exe`，物理按键测试驱动为 `th155_native/bin/th155-input.exe`。构建记录在 `th155_native/build/delivery/report.json`，其中包含编译器版本、编译结果和程序哈希。

**编译成功还不代表可以启动游戏**：下一步需要接入运行资源。

## 准备运行资源

原版游戏目录只作为只读输入。运行时使用独立的预处理资源、配置和存档，不能把程序的输出目录设为原游戏目录。

如果已经有开发组保存的、与当前清单匹配的完整预处理资源，接入后运行：

```powershell
.\th155_native\configure-resources.cmd "C:/TH155-local/prepared-bank"
.\th155_native\run.cmd
```

`configure-resources.cmd` 接收的是**预处理资源目录**，不能直接填原版游戏目录。它检查资源版本，并将资源接入 `th155_native/runtime/assets/`；存档、设置和新录像留在这个本地运行目录。为保护玩家数据，运行目录已存在时不会自动覆盖。

只有原版目录、没有旧预处理资源时，使用仓库内的**单一 Python 入口**生成并接入：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py "D:/Games/th155-1.21b" --install
.\th155_native\run.cmd
```

脚本使用仓库内的解析工具，内置固定配方和来源元数据；无需旧工程目录、历史中间资源或另一份资源工具 ZIP。它只读原游戏，生成约 **3.0 GiB** 的完整资源到 `th155_native/build/prepared-resources/`，按哈希复用已完成文件，全部校验通过后才写入正式清单。`--install` 接入独立运行目录；已有运行目录时会保留并拒绝覆盖。

当前清单为 **13,468 个资源文件及两个附加绘制文件**。历史基线的13,454个文件已验证可重建；2026-12-11新增14份原版赛后右侧头像定义并补全映射，修复华扇结果消息页中断，图片资源不变。统一入口可直接升级已有基线，不必重建整套目录。它证明所列资源和限定流程通过，不代表全游戏行为或画面验收完成。

指定 FFmpeg、检查已有目录及修复生成中断等命令见[资源生成说明](th155_native/docs/resource-generation.md)。**不要把 `prepare_native_battle.py` 的基础导出结果当成完整运行资源**；它保留为底层开发工具。

窗口运行时可按 **Print Screen** 保存当前画面为 PNG，按住只保存一次，松开后可再次截图。文件写入当前运行资源目录的 `ss/`，默认是 `th155_native/runtime/assets/ss/`，从 `00001.png` 起使用首个空编号，不覆盖已有截图。

## 验证与录像

在构建完成、资源已接入且尚未保存个人录像的运行目录执行：

```powershell
.\th155_native\verify.cmd
```

这组有限闭环验证覆盖：

1. 标题与选人进入完整对战，保存录像并返回标题。
2. 从录像菜单播放已有录像，结束后返回。
3. 女苑 OD 最终阶段使用 **100 倍伤害测试条件**，检查进入结局并返回标题的流程；它不证明普通伤害下的完整通关过程。

验证结果在 `th155_native/verification/report.json`。这些检查不能代替全角色、全剧情、全部画面和真实联机验收。联机由其他团队成员处理。

个人录像和批量回放语料请保存在独立本地目录；不要为验证脚本把个人存档或整个录像库复制进测试夹具。资源与录像语料均不应提交到 Git。

播放一份本地录像，可使用正常标题和录像菜单入口的独立播放工具：

```powershell
python -X utf8 th155_native/tools/play_native_replay.py "C:/Replays/example.rep"
```

增加`--offscreen`可在后台验证。有效录像的两路输入长度可以不同；工具按已固定的原版结算/EOF规则验收结束，不强制消耗无效的结算后尾部。该工具验证本地播放流程，不自动证明与原版逐帧状态或像素一致。

播放和底层录像验证默认共用一个隔离工作区`th155_native/sandbox/replay-worker/`，仍然每次启动冷进程。每例只保存输入、入口、少量配置、日志与报告，避免逐例创建完整资源或硬链接树；本机两次验证各新增15个文件。工作区由进程锁串行使用，版本变化需先核对资源清单。

## 目录与本地文件

| 路径 | 内容 |
| --- | --- |
| `th155_native/src/` | C++、HLSL 与 Squirrel 宿主源码 |
| `th155_native/reference/` | Squirrel、Bullet、zlib 源码及资源路径字典 |
| `th155_native/tools/` | 构建、资源准备、分析与验证工具 |
| `th155_native/docs/` | 开发指引、还原思路、交接说明 |
| `tools/import-local-inputs.py` | 固定交付 ZIP 的本地输入导入器 |
| `th155_native/toolchains/`、`generated/` | 导入的工具链和固定着色器输入，Git 忽略 |
| `th155_native/bin/`、`build/` | 编译和资源准备产物，Git 忽略 |
| `th155_native/runtime/assets/` | 本地运行资源、配置、存档和录像，Git 忽略 |
| `th155_native/artifacts/`、`verification/` | 本地实验及验证产物，Git 忽略 |

日常开发提交源码、工具和说明即可。大 ZIP 放 Release；原版游戏、生成资源、编译缓存、个人存档和录像不进入仓库历史。不要用整个工作目录打包代替交付包，也不要保留大量完整资源目录的重复副本。

## 常见问题

- **导入时提示 ZIP 不匹配**：导入器要求上方 SHA-256 对应的交付包；重新压缩后的 ZIP 即使文件相似也不等价。
- **找不到编译器或着色器头**：先运行输入导入器；单独安装新版 Visual Studio 不能替代固定输入。
- **程序启动失败或缺少资源**：确认已接入完整预处理资源，且 `runtime/assets/manifest.json` 存在。原版 PAK 不能直接充当该目录。
- **准备 BGM 时找不到 FFmpeg**：将 FFmpeg 加入 `PATH`，重新打开终端，再运行 `ffmpeg -version`。
- **已有运行目录不能重新配置**：先保留其中的存档与录像；不要通过无差别覆盖或清空来解决版本冲突。

## 许可证

项目自有源码采用 [MIT 许可证](LICENSE)。第三方许可见[第三方声明](th155_native/THIRD_PARTY_NOTICES.md)及[许可文本](th155_native/LICENSES/)。原游戏内容不属于本项目 MIT 许可的范围。
