# 完整资源生成与本地配置

`tools/prepare_resources.py`是开发组使用的单一Python入口。在完整仓库中传入原版1.21b游戏目录，即可生成固定版本的完整运行资源。脚本使用同目录下的解析工具；不是把单个`.py`复制到仓库外就能运行的独立软件包。

## 准备输入

先按根目录README从Release导入固定开发输入。源码构建需要这些编译器、SDK和着色器输入；资源生成本身需要Python、Pillow和FFmpeg。

```powershell
python tools/import-local-inputs.py "C:/Downloads/th155-delivery-20261205.zip"
python -m pip install -r th155_native/requirements-resource-tools.txt
ffmpeg -version
```

恢复机上验证的环境为Python3.11.9、Pillow12.2.0及FFmpeg `N-120330-g8cdb47e47a-20250721`。PCM也受固定资源哈希约束；其他FFmpeg版本若生成不同PCM，脚本会报告未匹配文件，不能据此放宽校验或替换基准。

原版目录中的必要文件指纹：

| 文件 | SHA-256 |
| --- | --- |
| `th155.exe` | `fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8` |
| `th155.pak` | `4e754599f4e3e704986b50dc27473780541d12a67cc263ddd2c7dc1af1eb10a9` |
| `th155b.pak` | `d8fc55e129948fac4b288506e7f77bf55c172934709f226d5727a2f1e69ed705` |

脚本还读取游戏配置等准备输入。原版目录保持只读；不要将输出指向原游戏目录或其父目录。

## 生成并运行

在仓库根目录执行，替换游戏路径：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py "D:/Games/th155-1.21b" --install
.\th155_native\build.cmd
.\th155_native\run.cmd
```

也可以不提供游戏参数，按控制台提示输入目录。Windows路径带空格时请保留引号。

默认准备目录为`th155_native/build/prepared-resources/`，有效资源约3.0GiB。原始图像、脚本、音效及其他数据从PAK提取；PAT/EFT/舞台/UI索引按固定配方组织；BGM离线解码。程序运行时不调用FFmpeg，也不依赖原版EXE进程。

生成过程使用临时配方目录，结束时清理临时目录；已经验证的输出文件保留。正式`manifest.json`只在13,468个资源及两个附加文件全部哈希通过后写入。详细结果为输出目录下的`preparation-report.json`。

`--install`会调用资源配置器创建独立的`runtime/assets/`，并使用私有的默认配置与成绩。若该运行目录已存在，配置器拒绝覆盖；资源生成成功与运行目录接入成功需要分别判断。已有存档和录像应保留。

## 常用参数

只生成到指定目录，暂不接入运行目录：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py "D:/Games/th155-1.21b" --output "E:/TH155-local/prepared"
.\th155_native\configure-resources.cmd "E:/TH155-local/prepared"
```

FFmpeg未加入PATH时明确指定：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py "D:/Games/th155-1.21b" --ffmpeg "C:/Tools/ffmpeg/bin/ffmpeg.exe"
```

校验已经完成的资源，不运行游戏、不重新生成：

```powershell
python -X utf8 th155_native/tools/prepare_resources.py --check-only --output "E:/TH155-local/prepared"
```

中断后重跑相同命令。输出中已经通过哈希的文件会复用，部分组合配方仍需重新计算；不会重新提取所有已完成的原始文件。若已存在的声明资源损坏，默认报错；确认要重建这些生成文件时增加`--repair`，原文件移为`.corrupt-backup`后再生成。配置、成绩和个人录像不属于该修复范围。

## 清单迁移与开发约定

历史交付清单有13,455个条目。其中早期固定战斗诊断入口`replay-battle-entry.nut`没有随交付返回源码，当前游戏入口及三个交付验证均不引用它。可重建清单排除此项，其余13,454个资源和两个附加文件保持历史哈希。

恢复基线清单SHA-256为`039bf4836c6a3c709dfdafb3ac65ff8c796b6291578c4a11b2adc0488c3986ab`；补全赛后头像后的当前清单为`acd7ce1d163a083908bea50e7660fa08add89ef9e7d563e611ecf06c73f8faa9`。生成成功时更新本机Git忽略的声明清单。导入器只接受精确的已声明迁移，不接受任意清单差异。

2026-12-11新增14份`face_r.pat`的JSON定义及别名映射，原有图片、图集和角色数值不变。
直接重跑相同生成命令即可升级旧基线，仅写入约114KiB的定义和映射，不需要FFmpeg或重新生成图片。
历史配方仍恢复原始基线，`prepare_native_result_portraits.py`最后从只读原版生成补充定义并按固定哈希校验。
正式清单通过临时文件替换，避免写穿资源硬链接。共享录像工作区升级使用：

```powershell
cd th155_native
python tools/native_replay_workspace.py --assets build/prepared-resources --output sandbox/replay-worker --refresh
# 更新 run.cmd 使用的运行目录，保留玩家配置、存档和录像：
python tools/configure_delivery_resources.py build/prepared-resources --refresh
```

这只替换变化的不可变文件，并在工作区的`resource-history`保留旧清单及变化前的文件；
配置、存档和录像不参与迁移，不创建新的完整资源树。

该入口是固定资源基线，不是自动把任意源码变化重新认定为正确的工具。修改宿主、渲染资源组织或准备算法时，需要同步维护配方、清单和相应证据；不要为了通过导出而直接放宽哈希。源码中的换行差异会在固定宿主导出时归一，实际资源仍以哈希为准。

脚本内的压缩数据仅是路径、哈希和准备来源元数据，不包含原版EXE/PAK、图像、音乐或捕获帧。生成物、原版数据、工具链、个人存档和录像保持Git忽略；提交入口、解析工具和说明即可。

资源校验通过只证明文件组合正确。运行验证另执行`th155_native/verify.cmd`；其三个有限闭环不代替全游戏功能、像素或联机验收。
