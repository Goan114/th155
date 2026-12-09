# 开发指引

在仓库根目录运行 README 中的导入命令。导入器校验开发交接 ZIP 的 SHA-256，将编译器、SDK、固定着色器头和回归夹具写入 Git 忽略的目录。重复导入会跳过内容相同的文件。

构建固定使用 Visual Studio 2015 Update 3 的 x86 编译器（`_MSC_FULL_VER == 190024210`）。浮点选项默认为 `/fp:strict`，Bullet 的 `btGjkEpa2.cpp` 使用 `/fp:fast`。可执行文件输出到 `th155_native/bin/`，编译记录输出到 `th155_native/build/delivery/`。

## 资源准备

开发者使用本地持有的 1.21b 游戏文件。资源工具需要 Python、Pillow，以及用于音乐解码的 FFmpeg。以下命令在仓库根目录执行。

```powershell
python -m pip install -r th155_native/requirements-resource-tools.txt
python th155_native/tools/version.py --help
python th155_native/tools/pak_index.py --help
python th155_native/tools/prepare_native_battle.py --help
```

## 一键生成完整运行资源

新环境应优先使用单一入口，完整操作与故障处理见[资源生成说明](resource-generation.md)。在仓库根目录执行：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py "D:/Games/th155-1.21b" --install
.\th155_native\run.cmd
```

该入口随仓库提供固定配方和来源元数据，调用仓库中的解析工具，不依赖历史工作目录或旧资源 bank。当前完整清单包含13,454个资源及两个附加绘制文件。只读原版EXE/PAK进行版本验证和资源读取，生成到独立本地目录；正式清单在全部哈希通过后发布。

2026-12-09恢复记录中，这些文件均与历史交付资源哈希一致。唯一移除的是无源码且当前运行入口不再引用的早期固定战斗诊断脚本`replay-battle-entry.nut`；旧清单的完整哈希为`dcdf4928cb6cab41484200d2acb30fac9815b278013f84e0ea01a3b36af4e72f`，新清单为`039bf4836c6a3c709dfdafb3ac65ff8c796b6291578c4a11b2adc0488c3986ab`。旧固定战斗探针不因此获得兼容性保证。

## 底层资源工具

以下示例仅用于开发时读取PAK索引和导出基础资源，不是完整安装流程。

```powershell
$Game = "C:/path/to/th155"
New-Item -ItemType Directory -Force th155_native/build | Out-Null
python th155_native/tools/pak_index.py $Game th155_native/build/pak-index.tsv --dictionary th155_native/reference/135tk/th135arc-alt/fileslist.txt
python th155_native/tools/prepare_native_battle.py $Game th155_native/build/base-bank --graphics --select-menu --parent-select --title-menu --audio --bgm --start-title --start-loading
```

`prepare_native_battle.py`只生成基础资源。角色、舞台、材质、UI和音频扩展工具仍可单独使用，参数见各自的`--help`；完整安装由`prepare_resources.py`统一组织。`configure-resources.cmd`校对预处理资源目录的清单和两个附加绘制文件，再接入`th155_native/runtime/assets/`。玩家存档和录像写入独立运行目录。

## 回归验证

先构建并接入预处理资源，再在尚未保存个人录像的运行目录执行 `th155_native/verify.cmd`。回归用例覆盖完整对战及录像保存、录像菜单回放，以及女苑 OD 最终阶段开启测试伤害倍率后的结局流程。结果写入 `th155_native/verification/`。
