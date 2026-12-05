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

例如，在本地读取 PAK 索引并导出基础资源。

```powershell
$Game = "C:/path/to/th155"
New-Item -ItemType Directory -Force th155_native/build | Out-Null
python th155_native/tools/pak_index.py $Game th155_native/build/pak-index.tsv --dictionary th155_native/reference/135tk/th135arc-alt/fileslist.txt
python th155_native/tools/prepare_native_battle.py $Game th155_native/build/base-bank --graphics --select-menu --parent-select --title-menu --audio --bgm --start-title --start-loading
```

`prepare_native_battle.py` 生成基础资源。角色、舞台、材质、UI 和音频的扩展工具各自接收对应阶段的资源目录，调用参数见各自的 `--help`。完整预处理资源由多阶段生成，一键重建待验证。`configure-resources.cmd` 校对预处理资源目录的清单和两个附加绘制文件，再将它接入 `th155_native/runtime/assets/`。玩家存档和录像写入该运行目录。

## 回归验证

先构建并接入预处理资源，再在尚未保存个人录像的运行目录执行 `th155_native/verify.cmd`。回归用例覆盖完整对战及录像保存、录像菜单回放，以及女苑 OD 最终阶段开启测试伤害倍率后的结局流程。结果写入 `th155_native/verification/`。
