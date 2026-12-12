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

该入口随仓库提供固定配方和来源元数据，调用仓库中的解析工具，不依赖历史工作目录或旧资源 bank。当前完整清单包含13,468个资源及两个附加绘制文件。只读原版EXE/PAK进行版本验证和资源读取，生成到独立本地目录；正式清单在全部哈希通过后发布。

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

## 完整录像的内部状态对照

在 `th155_native` 目录，`tools/check_native_production_replay.py` 的
`--behavior-trace --team-detail-trace` 会采样原有 14 个人物字段和 19 个团队字段。
团队字段新增资源停计、换人禁用、连击、显示血量和符卡状态，保留整数、浮点和布尔类型。
默认 `--team-trace` 仍只采样历史的 7 个资源字段；比较器根据报告中的字段清单选择列，兼容旧证据。

原版观测器用 `tools/build_retail_replay_ui_team_stream.cmd` 构建，固定 VS2015
Update 3 build 24210、x86、`/fp:strict`。原版自然回放启动器必须显式指定这个 DLL、
`tests/retail_replay_ui_team_stream.cpp` 和 `tools/observe_retail_stream_replay.py`，
使用隔离配置与只读 EXE/PAK 挂载。原版完整返回后才用
`tools/compare_retail_replay_team_stream.py` 配对；没有完整返回报告不能判通过。

WSL 挂载目录的临时 `ENODATA` 读取故障仅跳过本次 UI 采样，保留原有等待期限，
不会生成成功确认。该行为可用 `python tests/check_retail_stream_ui.py` 检查。

录像验证复用 `sandbox/replay-worker`，每例仅保存小型私有输入、轨迹及报告，
不得复制整个资源目录。状态相等不代表像素相等；一个字段全程保持默认值，
也不代表它的动态分支已经覆盖。

## 角色内部标量对照（诊断构建）

`tools/build_script_state_audit.cmd` 使用同一 VS2015 x86 工具链生成独立诊断程序和
原版只读 Present 观察 DLL。对正常录像验证增加 `--script-state-audit`，驱动选择
`build/script-state-audit/th155-audit-input.exe`。原版隔离入口的 `--state-dll` 和
`--state-source` 分别指定同目录 `retail-script-state.dll` 和 `retail_script_state.cpp`。
完整自然返回后，用 `tools/compare_script_state_audit.py --native <audit.txt>
--original <retail-replay-state.tsv> --output <report.json>` 比较。

它直接读取类声明的数据槽，不调用 getter 或人物方法。整数、浮点、布尔保留类型和
原始 32 位值；空值独立保留；其他引用只记录为不透明类型，不比较对象内容或指针。
原版三个 Sqrat 绑定缓存表另行检查类型，不纳入人物状态摘要。摘要相等不能替代
对象生命周期、完整功能或像素验收；必须另有动作/团队字段对照及诊断器无干扰证据。
`--partial` 始终不判通过，仅供定位。首次闭环及输入指令重复注册修复见
`evidence/native_input_command_registration_20261211.json`。

整场验收可将标量比较一并绑定：给 `qualify_native_replay_scout.py` 增加
`--scalar-audit <full-audit.json> --instrumentation <冻结诊断目录>`。该目录保存
`instrumentation-build.json`、`diagnostic-driver.exe`、`diagnostic-observer.dll` 及
三个诊断头和 `watch-fields.h`；文件哈希须对应实际捕获。诊断程序以后重新构建时，
旧证据使用自己的冻结程序核对。报告分别列原生播放、GPU播放、原版演员／队伍配对、
原版内部标量配对四项进度；不使用缺少返回确认的捕获判完整通过。

该修复跳过原版 actor 模块初始化后重复执行的 `input_command.nut`，保留原始
0..6 指令编号，减少每次输入更新中的重复模式匹配。`prepare_resources.py` 同步
固定并生成修复后的宿主脚本；该次修复的资源清单为
`7bfe557887896a072bce2c19a373db500ff77566aabbbc589a3291fb2ba70f8d`。
堇子／神子整场的32,224条摘要和6,452,856个声明槽位全部配对；随后狸猫／妹红
整场31,500条摘要、6,181,875个槽位也通过，详见
`evidence/native_replay_mamizou_mokou_scalars_20261211.json`。狸猫库存与恢复计时在
后者始终为4和0，因此没有新增耗尽恢复或符卡受击回调的动态覆盖。

连续进入对战还发现每场都会重新安装公共定义，导致编号按0..6、7..13、14..20
累积。原版同一进程三次正常回放的252个带类型指令值始终为0..6。
`native_battle_services.nut` 现按原版保留 VM 生命周期的定义，仅在每场调用
原始 `actor.Initialize` 重建管理器。三份连续录像的动作／队伍轨迹仍与冷启动一致，
演员与录像记录器释放检查通过；另验证同进程从录像返回标题再进入灵梦剧情实战。
当前资源清单为 `b85e33f2c4e2e9c13064f2700e3ccd3e0e33a8a07260c6eea368af643aec408a`。
证据见 `evidence/native_input_command_lifetime_20261211.json`。原版循环验证可用
`prepare_retail_natural_replay.py --observer tools/observe_retail_stream_replay.py
--playback-repeat 3`，其余私有目录、DLL、容器参数沿用上文；原生连续工具增加
`--command-registry` 可核对三场四个实例的七个编号。它们不代表全游戏长期运行验收。

## 针妙丸锤子的命中、锁定与本体抓取

`evidence/native_sinmyoumaru_hammer_capture_20261211.json` 保存正常目标的一次完整
物理输入对照，12项检查通过。通过互攻积累真实 SP、OP，再用 C+D 发动 Last Word；
没有修改资源、血量、动作或胜负。冻结 GPU 与保存版均重放7416次物理更新并返回
标题；保存的5536更新双轨录像在原版自然播放并返回。

原版22,144条演员状态、210,368个带类型队伍值与重建相同；同时对照父动作4900
期间 `flag2` 所指锤子的 `flag2`、`hitResult`、`life`，51个存在样本的153个原始值
全部一致。count5060命中玩家，5061保存命中标志，5062本体立即锁定目标并进入
4901。目标动作依次212、212、304，按原始 IsFree（motion<=89）均不自由。
本体的抓取早于锤子后续落地逻辑，不能只看子函数中的延迟调用就假定有恢复空隙。

前三轮控制器失败后先做了工具审计：站位符号错误、受击 SP 不足，以及场外目标
坐标与错误的 OP1000 门槛。原版要求 OP 恰好2000且 op_stop 为零；审计后纠正
控制器才继续运行，记录在 `artifacts/sinmyoumaru-climax-controller-audit/report.json`。
没有为这些失败修改游戏实现。此正常命中证据不证明狸猫符卡 A 回调触发，也不
普遍排除缓冲取消、目标切换或其他强制伤害路径；狸猫专项仍10/11。

子对象只读观察器可这样构建：

```powershell
tools\build_script_state_audit.cmd --child-motion 4900 --child-member flag2 --child-field flag2 --child-field hitResult --child-field life
python tools/compare_script_state_child.py --native artifacts/NEW-native/audit.txt --original artifacts/NEW-original/retail-replay-state.tsv --build-report artifacts/NEW-original/instrumentation-build.json --output artifacts/NEW-child.json
```

两侧直接读取声明字段并解析弱引用，不调用游戏 getter 或保留跨更新强引用。
父动作范围外的空记录不代表对象已销毁。一个锁定标志位被篡改的负对照正确拒绝；
同时修正了新比较器曾忽略 main 返回值的命令退出码问题。没有使用负对照作为
实际游戏证据。所有新增实验仍复用同一资源工作区，没有新增完整资源目录。

## 铃仙 SAN 的四个实际条件

`evidence/native_udonge_SAN_20261211.json` 记录四项4/4：普通 SAN 增长、正常衰减
至零、满槽进入模式、模式结束归零。普通实战录像覆盖0→1511→0；后续使用
`check_native_mamizou_duel.py --case udonge-san` 的真实键盘／手柄操作，让对手靠近
怪奇对象积累 SAN，再离开范围等待模式消退。没有修改角色数值或使用练习固定槽位。
3654次物理更新后返回标题，冻结 GPU 过程及保存版的状态／事件与原过程相同。

保存的真实1735更新双轨录像在原版自然播放并返回；配合前一份普通录像，
`san`、`san_mode` 共20,722个带类型原始值逐项相同。模式在 count1213进入、1714
退出，实机过程另有1488个字段样本与重建回放按实际计数配对。其他对象内容与
铃仙全部招式不因此获得验收。

构建选定字段观察器可用：

```powershell
tools\build_script_state_audit.cmd --watch-field san --watch-field san_mode
python tools/compare_script_state_watch.py --native artifacts/NEW-native/audit.txt --original artifacts/NEW-original/retail-replay-state.tsv --field san --field san_mode --output artifacts/NEW-watch.json
```

两侧均直接读声明的数据槽，保留32位类型和原始数值。完整自然返回、演员／团队
对照和诊断器无干扰仍分别检查。保持摘要不变、只篡改一个 SAN 原始值的负对照
被直接字段比较器拒绝；证据保存在普通原版记录的 `watch-sensitivity` 子目录。

## 同一进程连续录像

`tools/check_native_replay_sequence.py` 接收恰好三组 `--replay` 和 `--baseline`，
以及 `--assets`、`--driver`、`--fixture`、`--output`。基线目录由上面的
`--behavior-trace --team-detail-trace --original-terminal` 完整冷启动检查生成。
工具校验输入、构建、资源清单和配置一致后，在一个冷启动进程里通过正常标题与录像菜单
连续播放三份录像；不恢复战斗状态，不直接调用页面进入函数。

检查内容包括两轨从头播放及实际消费量、原有终止分支、人物与团队轨迹、返回页面和场景深度、
Native Actor2D 及旧录像记录器释放。返回标题或录像菜单按各自冷启动结果判定，
不是把所有录像强制归到同一种页面。人物文本轨迹按行比较，忽略保存文件的 CRLF/LF 差别。

所有运行复用一个资源工作目录，新增的两个录像工作副本在结束时移入本例精简证据目录，
不会留在共享录像列表中。进程内存只做异步趋势记录；短流程中的资源缓存增长、
Actor2D 数量归零或记录器释放，都不能单独证明长期运行没有内存泄漏。

## 练习资源设置边界

`validation/practice-resource-boundaries.json` 明确列出双侧灵力（MP）与怪奇槽（OP）
各自的零值、自然恢复和固定上限，共 12 项。通过标题、选人、练习暂停菜单实际编辑，
调用原有 Apply 与 PracticeRestart 后观察资源，再用相同物理输入做 GPU 重放。
`tools/qualify_native_practice_resource_boundaries.py` 检查配置、双侧限制、实际资源轨迹、
保存和返回，并记录来源脚本及构建哈希；完整复跑命令见
`evidence/native_practice_resource_boundaries_20261209.json`。

选项索引 0 对应 `-1`，保留自然恢复，不能按“立即补满”判断。
当前验收限定默认灵梦／魔理沙队伍的菜单应用、重置与无攻击恢复；
这 12 项本身不包含实际消耗、换人中断及受击状态下的资源行为。
该工具默认复用共享资源工作目录，每例只保存私有配置和精简日志，不复制资源树。

## 练习模式的实际资源消耗

`validation/practice-resource-consumption.json` 补充 P0 灵梦／魔理沙的 6 项：
灵力和怪奇槽各自的零值、自然恢复、固定上限。射击两次消耗 400 灵力；
射击中向前加换人触发实际射击换人，按原包脚本累计消耗 500 怪奇槽。
普通换人不算这条消耗路径。固定上限也不等于每一帧数值都不能下降，
需保留原有动作及主从状态对补回时机的限制。

工具只发送物理按键并读取轨迹，不写资源数值或调用招式来制造结果。
定时动作按每个物理帧计算，不能依赖常规 12 帧状态抽样来定位取消窗口。
`--trace-command-change` 仅用于诊断原有命令入口，委托原函数；正式验收关闭该包装。
较旧的 producer 没有资源事件文件时，保留原有状态轨迹检查，不伪称完成新增资源检查。

在 `th155_native` 下复跑（输出目录须未存在）：

```powershell
python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case-plan validation/practice-resource-consumption.json --output artifacts/NEW-resource-spending --frames 16000 --timeout 120
python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --producer artifacts/NEW-resource-spending --gpu --output artifacts/NEW-resource-spending-gpu --timeout 120
python -X utf8 tools/qualify_native_practice_resource_consumption.py --assets build/prepared-resources --producer artifacts/NEW-resource-spending --gpu artifacts/NEW-resource-spending-gpu --output artifacts/NEW-resource-spending-result.json
```

结果见 `evidence/native_practice_resource_consumption_20261209.json`。
这仍是原包脚本契约与两条原生运行轨迹的有限验证，没有新增原版进程或像素配对；
P1、其他角色、受击条件及设备组合保持未验收。

## 剧情难度、OD 与隐藏教学

`tools/check_native_story_mode_entries.py` 覆盖四档普通剧情难度确认和开局，
以及已解锁私有测试存档的 OD 开局。未解锁存档还检查难度列表只有四项、
向下四次回到原选项。每项经实际标题、难度、剧情路线、关卡和符卡确认进入第一场战斗。
原生输入运行与相同物理输入的 GPU 重放必须具有相同状态轨迹。

工具仅复用交付录像中的启动确认按键，随后重新生成路线、关卡及符卡输入；
不加载交付终章的伤害倍率脚本、战斗内存或捕获状态。OD 使用 `validation/ending`
这个已声明的修改测试存档，不能计作自然解锁或完整 OD 通关。

```powershell
python -X utf8 tools/check_native_story_mode_entries.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --od-fixture validation/ending --boot-tape validation/ending/physical.bin --output artifacts/NEW-story-mode-entries
python -X utf8 tools/check_native_story_mode_entries.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --od-fixture validation/ending --boot-tape validation/ending/physical.bin --producer artifacts/NEW-story-mode-entries --gpu --output artifacts/NEW-story-mode-entries-gpu
```

教学需要区分公开模式与保留代码：当前原包标题列表没有教学项，但保留了
`title.proc.tutorial`。字节保留的 `battle_tutorial.nut` 中 `Begin` 只有行号和返回指令。
`tools/audit_native_tutorial_entry.py` 诊断性直接调用这个隐藏过程，不屏蔽 `battle.Update`；
本地创建教学场景后运行到 900 帧，更新回调仍为空。此结果不是公开教学流程通过，
也不能单独证明原版任何其他入口都不存在教学内容；未补造问题流程或公开菜单。

本轮记录见 `evidence/native_story_mode_entries_20261209.json`。
普通剧情不同难度的全路线通关、分歧选择与 OD 自然前置链仍在待办中。
历史自然 OD 前置为 3/8（灵梦、魔理沙、神子），本轮不增加这个计数。

## 2026-12-10 倍率通关验收

用户将验收标准改为允许调整测试数值：完整通关、结局和返回通过即完成本项。
按此标准，剩余荷取、狸猫、布都、天子、紫 OD 流程已通过 5/5，见
`evidence/native_OD_endpoint_coverage_20261210.json`。每条都从第零关开始，
固定输入在 GPU 重放时逐项核对关卡转换、倍率伤害调用、结局和标题返回。
敌方伤害参数乘 100；紫额外把己方受伤参数设为 0，以推进原有存活阶段。
倍率在隔离入口中调用原有伤害方法，不写死胜利或切换结局，正常运行入口不改数值。

`tools/prepare_story_od_flow_profile.py` 可从交付的 `validation/ending` 生成私有测试存档及菜单输入。
它只补齐所需 OD 解锁标记，校验其余存档字段不变。生成器与 GPU 检查器均支持
`--test-damage-multiplier 100 --damage-scope story-route`，紫另加
`--test-player-damage-percent 0`。紫的输入生成还使用 `--shion-survival --forced-spell-defense`。

通关验收读取 `tools/qualify_native_story_endpoint_flow.py` 的最终报告。
旧生成报告中的 `passed=false` 保留其“普通数值验收未声明”的历史语义，
倍率流程成功读 `endpoint_flow_complete`；最终合格报告按当前用户标准给出 `passed=true`。
自然解锁历史记录单独保留，不混写成这次修改存档后的测试结果。

## 剧情选择分支与模式支线验收

`validation/story-selection-branches.json` 列出本轮 14 项选择：四档普通难度，
以及普通／OD 首关和后续关卡搭配不同符卡。检查同时读取 `story.stage`、
`story.spell` 和实际主角色的 `spellcard.id`，不能只凭菜单光标判断选择生效。
14 项均经过相同物理输入的 GPU 轨迹核对。示例命令沿用前面的
`check_native_story_mode_entries.py`，增加
`--selection-plan validation/story-selection-branches.json`。

四档普通难度另各完成一次灵梦路线的全关卡、结局及标题返回，采用用户授权的
伤害倍率及免伤测试数值。结果为 `native_reimu_d0_endpoint_20261210.json` 至
`native_reimu_d3_endpoint_20261210.json`。这些与 OD 剩余五条、隐藏教学契约审计
共同构成当前模式支线的验收记录；它们不表示全游戏人物、所有模式组合或像素对齐完成。

GPU 重放从 producer 留存的 `verifier.py` 提取原观测脚本，避免新版增加字段后，
把旧捕获的字段差异误报为游戏差异。旧开局记录已单独通过兼容检查，未将缺失的
符卡观测字段计成新增验收。完成审查见 `evidence/native_mode_goal_audit_20261210.json`。

## 狸猫受击资源与子对象生命周期

`evidence/native_mamizou_hit_lifecycle_20261211.json` 验证 P0 主狸猫中立 C
的受击分支。全部操作经实际键盘输入进入练习菜单，公开设置 CPU 与难度 3，
资源保持自然档；没有写角色、伤害、资源或战斗结果。
8184 次更新中观察到 5 次受击，每次扣 1 并生成一个 motion 5996 狸猫对象；
4→0 后计时恰为 900 次更新，再恢复 4。五个对象均在战斗中退出，返回标题后
LiveActors 为 0。固定零资源档仍实际按 C，但不进入中立 C 变身。

```powershell
python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case-plan validation/practice-mamizou-hit-lifecycle.json --arrows down,down,down,down,right --trace-raccoon --output artifacts/NEW-mamizou-hit --frames 12000 --timeout 120
python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --producer artifacts/NEW-mamizou-hit --gpu --output artifacts/NEW-mamizou-hit-gpu --timeout 120
python -X utf8 tools/qualify_native_mamizou_lifecycle.py --producer artifacts/NEW-mamizou-hit --gpu artifacts/NEW-mamizou-hit-gpu --output evidence/NEW-mamizou-hit.json
```

只读诊断冻结到 producer，GPU 冷启动重放逐条核对资源和对象事件。
本次未发现实现差异，因此未修改游戏代码；它核对原版编译脚本契约和两个原生后端，
没有宣称原版整场状态、同一 Present 或像素一致。其他变身、ShotRaccoonKO、
副角色及另一侧仍是独立覆盖项。本轮四份精简目录共 62 文件、约 18.6 MiB，
共享已有资源银行，没有新增完整资源目录。

太鼓和唐伞已补充独立受击证据，分别见
`native_mamizou_taiko_lifecycle_20261211.json` 和
`native_mamizou_karasaka_lifecycle_20261211.json`。太鼓通过空中后+C 进入，
motion 3079 对象实际附着到主角色；主角色受击后下一次对象更新扣 1，释放太鼓。
唐伞通过下+C 生成后实际后退，使 CPU 的攻击击中唐伞：life 从 600 进入负数，
下一次对象更新扣 1 并释放，主角色此时没有受伤。原版唐伞动画也会主动把 life
设为 1，所以不能把 600→1 单独当成受击或故障。这两项各有一次受击见证，
另验证固定零资源限制、FallRaccoon 退出及标题 LiveActors=0；没有扩大为所有变体通过。

复现时将上一节 case-plan 换成 `validation/practice-mamizou-taiko-lifecycle.json`
或 `validation/practice-mamizou-karasaka-lifecycle.json`，分别使用独立 NEW 输出目录。
最终 qualifier 增加 `--branch taiko` 或 `--branch karasaka`。
三条受击路径均未发现游戏实现差异；所有运行仍共享同一不可变资源银行。

上+C 两个位置分支分别保存为 `native_mamizou_upC_center_lifecycle_20261211.json`
和 `native_mamizou_upC_high_lifecycle_20261211.json`：各一次真实 CPU 攻击触发
motion 3031／3030 的资源扣除及掉落对象退出，均通过 8184 更新的窗口冷启动重放。
对应 case-plan 为 `practice-mamizou-upC-lifecycle.json`、
`practice-mamizou-upC-high-lifecycle.json`，qualifier 分支为 `upC_center`、`upC_high`。
高位测试的固定零资源例在重置后增加 60 次中立更新：重置先恢复角色默认资源，
直接移动可能早于练习覆盖生效，不能把这种用例时序问题报为零资源技能失效。

精确范围见 `evidence/native_mamizou_hit_path_coverage_20261211.json`：
原脚本 4 处 DamageLostRaccoon 绑定及 7 处 ShotRaccoonKO 调用组成 11 项清单，
目前有实际受击及窗口轨迹证据的为 5/11。该分母不是整个人物或全游戏完成率，
每个已验收项也仅覆盖报告列明的角色侧、资源状态和操作见证。

前+C 的 SPShot_E2 路径见 `native_mamizou_forwardC_lifecycle_20261211.json`。
对象以 life400、motion6050 创建，两次实际攻击令其 life 非正，下一次对象更新
扣资源并退出；生成的掉落对象、零资源限制和标题清理也通过。输入计划为
`validation/practice-mamizou-forwardC-lifecycle.json`，qualifier 使用 `--branch forwardC`。

这次需要对象 life 诊断，观测器在具体角色类上委托原 SetObject 方法，只保留弱引用。
三个失败的安装保留在 `native_practice_object_observer_audit_20261211.json`：
实例可读取方法，但不能用实例字段赋值覆盖类方法。修正发生在验证工具，未修改游戏逻辑。
下面的无钩子对照使用同一物理输入，单独关闭 SetObject 诊断；角色、资源、场景轨迹
与有钩子运行一致，报告也检查诊断确实关闭。forwardC qualifier 要求该对照通过。

```powershell
python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --producer artifacts/NEW-forwardC --audit-no-object-trace --gpu --output artifacts/NEW-forwardC-control --timeout 120
python -X utf8 tools/qualify_native_mamizou_lifecycle.py --branch forwardC --producer artifacts/NEW-forwardC --gpu artifacts/NEW-forwardC-gpu --observer-control artifacts/NEW-forwardC-control --output evidence/NEW-forwardC.json
```

唐伞 E3 不属于当前原版入口可达的招式变体。审计
`native_mamizou_E3_entry_audit_20261211.json` 扫描 540 个原版预处理闭包：
唯一工厂引用在 SP_F_Init 子闭包319，而原字节码以常量6选择分支，只有子闭包
1、2、5 被创建，E3 对应的子闭包0不会创建。声明表中保留函数并不说明玩家能触发它。
复核命令为 `python tools/audit_native_mamizou_E3_entry.py --assets build/prepared-resources --output evidence/NEW-E3-audit.json`。
该项在清单中记为静态审计关闭，不计作实际受击通过；动态构造名字或外部修改不在此证明范围。

早期符卡 A 和外星人 A/B/C 的有界试跑记录见
`native_mamizou_remaining_hit_trials_20261211.json`，该批试跑本身未验收：符卡 A 已进入
motion4000 并绑定受击回调，但 CPU 未在该窗口命中；三种外星人均已生成，
试跑期间 life 未下降，不能据此声明受击扣除正常。它们按 space%3 轮换，
上下输入影响发射角度，并不直接选择 A/B/C。中立 A+B 继续召唤，前+A+B 才下达攻击指令；
待机与攻击中的 life 检查位置不同，后续应使用独立双方输入明确安排命中时机。
`generate_native_match_inputs.py --second-player-pad` 已有独立设备输入编码可复用，
但旧脚本使用整套 overlay，不能直接重跑；新用例须继续采用共享资源 Lease。

独立双方输入现使用 `tools/check_native_mamizou_duel.py`，从自然 VS PLAYER
选人进入 P0 狸猫／P1 魔理沙，实际设备为键盘 -1 和手柄0，无设备赋值 API 调用。
`native_mamizou_alien_BC_lifecycle_20261211.json` 已验证 B、C 各两次受击：
life 从200变为非正，下一次对象更新扣1并释放；4个掉落对象均退出，标题 LiveActors=0。
9708 更新在窗口版重放逐条核对。原版整场状态／Present／像素仍未配对。

外星人激活时会从 owner.alien 中移除，观测器因此保存弱引用继续跟踪，直到实际释放。
仅观察 owner.alien 会把“离开待机列表”误当作对象消失，也会漏掉之后的受击 life 变化。
所有观测只复制原始字段，不替换创建或伤害方法。控制器按6帧读状态，物理按键持续到
下一次决策；旧的单帧脉冲试跑和一次误读不存在 key 字段的观测器均保留作工具排查记录。

```powershell
python -X utf8 tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case aliens --output artifacts/NEW-duel --combat-frames 7200 --frames 14000 --timeout 120
python -X utf8 tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --producer artifacts/NEW-duel --gpu --output artifacts/NEW-duel-gpu --timeout 120
python -X utf8 tools/qualify_native_mamizou_duel.py --producer artifacts/NEW-duel --gpu artifacts/NEW-duel-gpu --required B,C --output evidence/NEW-duel-BC.json
```

运行报告的 passed 只判冷启动、流程、窗口轨迹和退出；受击是否通过必须再看 qualifier。
该份 B/C 运行本身未使 A 受击，不能把所有外星人均生成或设备接入计成三种受击都通过。

后续 A 已由 `native_mamizou_alien_A_lifecycle_20261211.json` 补齐：待机 take0
没有受击框，攻击 take1 才有1个受击框。控制 P1 提前蓄力，随后实际前+A+B 激活
外星人，命中后 life1→-99，下一次对象更新扣1并释放。成功后额外保留180次中立
更新，确认掉落对象在战斗中自然退出，再通过暂停菜单回标题，避免把世界销毁当自然释放。
4998更新与窗口版轨迹一致。复现采用 `--case aliens --targets A`，qualifier 用 `--required A`。

## 符卡 A 的普通受击窗口审计（仍有待验收路径）

`evidence/native_mamizou_spellA_window_audit_20261211.json` 直接读取原版 PAK 的
狸猫脚本、PAT 和公共碰撞掩码，确认与预处理资源完全相同。用 VS2015 build24210
编译的 C++ PAT 读取器与 Python 读取器逐字核对169163个元数据字。
符卡 A 的 take2 边界带普通／对象／投技无敌标志，take3至5没有受击框；恢复
take6受击框之前，原脚本先清除受击回调。两次自然 VS PLAYER 发动及窗口重放中，
回调开启时确实处于 take3至5且受击框数为0，普通姿态则实际受到攻击。

这只是普通碰撞窗口的组件契约审计，`callback_branch_closed=false`，不是第11项通过。
投技输入还要求双方中心状态平方不超过1、水平距离不超过60。远距离冲刺晚于
符卡浮起；过早按 A 会变成冲刺攻击。近距离步行接近已经实际进入魔理沙投技
motion1800，但没有成功抓取或扣除资源，记录在
`native_mamizou_spellA_pending_20261211.json`。下一步须核对公共投技 hitResult／
接触判定，并在隔离原版中核对同一保护窗口，不能为制造扣资源而直接调用回调。

```powershell
cmd /c tools\build_native_pattern_reader.cmd
python -X utf8 tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case spellA --spell-attack grab --output artifacts/NEW-spellA-grab --combat-frames 7200 --frames 14000
python -X utf8 tools/audit_native_mamizou_spellA_window.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/mamizou-duel-spellA-protected-window --gpu artifacts/mamizou-duel-spellA-protected-window-gpu --output artifacts/NEW-spellA-audit
```

读取器构建入口只编译现有 PAT 读取测试，固定 `_MSC_FULL_VER==190024210`、x86、
`/fp:strict`，不调用旧交付中缺少 archive_path.cpp 的预检。正常游戏程序未改变。
本阶段截至此记录共614个捕获文件、约250.4MiB，完整资源目录副本为0。

## 符卡 A 原版录像配对与导出审计

`native_mamizou_spellA_original_replay_20261211.json` 补充了真正的原版进程证据：
固定原版 EXE/PAK 只读挂载，私有配置和成绩，从标题实际按键进入录像菜单，
完整播放3922次更新并返回。没有注入、VM调用或内存写入。654个双方状态采样点、
857个狸猫事件采样点与原生输入产生器匹配，坐标仅按日志 `%g` 的6位有效数字比较，
不能据此宣称浮点位相同、同一Present或像素相同。

原版观察到124个符卡回调挂接采样点；其中12个采样点魔理沙确实处于投技1800，
hitResult为0，狸猫没有受击框、资源仍为4，与重建版一致。普通投技已配对；特殊脚本
抓取仍待追踪，第11项尚未关闭，阶段仍为10/11。没有为制造扣资源修改正常游戏逻辑。

导出时曾发现 `replay.Save("phase1")` 避让同名文件，实际保存为 `phase1_1.rep`。
旧验证读取了已有的另一份录像，现已撤销该通过结果并保留旧报告。
`native_mamizou_replay_export_audit_20261211.json` 记录正确路径及修复：包装只转发保存
接口，归档实际返回的文件，再核对狸猫／魔理沙元数据、输入长度和前后状态完全一致。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --producer artifacts/mamizou-duel-spellA-walk-grab --save-frame 5600 --output artifacts/NEW-spellA-recording
# 已启动的固定离线原版容器中；/game/replay/phase1.rep 指向上述 recorded.rep 的私有副本：
podman exec -e DISPLAY=:71 CONTAINER python3 /tools/observe_retail_spellA_replay.py /results/NEW-spellA-original
python tools/qualify_retail_mamizou_spellA.py --original artifacts/mamizou-spellA-original-wine --producer artifacts/mamizou-duel-spellA-walk-grab --recording artifacts/mamizou-spellA-retail-recording-path-bound --output artifacts/NEW-spellA-paired.json
```

容器退出后移除，原版共享输入只保留一套。阶段体积盘点记录在
`native_mamizou_hit_path_coverage_20261211.json`，不新增整套资源目录。

普通姿态成功抓取另有原版正对照
`native_mamizou_grab_positive_original_20261211.json`：实际按键使魔理沙1802／
狸猫301锁定，随后生命9449→8472。这里9449是先前普通攻击后的值，验收要求锁定后
再次下降，不能拿先前伤害当投技伤害。完整972更新的原版自然录像及返回中，
162个双方采样点、165个狸猫采样点匹配，窗口版状态和事件也完全匹配；没有像素声明。
用 `check_native_mamizou_duel.py --case grab-control` 产生输入，成功锁定后等待实际
扣血再保持180次中立更新并经暂停菜单回标题。冻结输入导出采用 `--save-frame 2650`，
验收器增加 `--case grab-control --gpu artifacts/mamizou-duel-grab-positive-control-final-gpu`。
原版观察器从实际录像轨道读取预期长度，短录像不再套用3922更新的固定门槛。
这项正对照补齐普通抓取链条，并不关闭符卡A的特殊脚本抓取待核项。

## 华扇怪奇抓取及赛后头像修复

`--case kasen-occult` 用第二只实际设备从原版选人网格向下三次选择华扇，实际A+B
发动怪奇，出现2509对象、华扇2501／狸猫301抓取，随后生命9999→8999。
`native_kasen_occult_catch_original_20261211.json` 的原版自然1022更新录像完成并返回，
171个采样点配对，窗口版状态／事件匹配。该证据使用补头像前的资源清单；角色脚本
和图片在新清单中未改变。它不代表狸猫符卡保护窗口下也能抓取。

`--case kasen-spellA` 在回调开启时实际发射华扇怪奇。继续正常数值对战时，赛后消息
因缺少`data/event/pic/kasen/face_r.pat`映射中断。补齐全部19人左右共38份定义中的
14份缺项，沿用现有图集；原版不存在的7个`name.png`保持原来的加载失败语义。
`native_result_portrait_repair_20261211.json` 的4项修复清单均通过：原版定义逐字生成、
失败前7620次输入及1270个状态样本和434个事件完全保持、7621更新实际加载华扇头像后
结束消息并返回、窗口重放轨迹一致且无缺失绘制通道。没有原版像素一致声明。

前两份短回程探针未加载结果头像，不能当修复验收；验收器明确要求`DUEL_PORTRAIT`
加载证据及完整两胜比赛。正常运行数值、EXE和编译器未改变。补充资源源自原版JSON，
不把图片或PAK加入Git。新的资源组合及升级命令见[资源生成说明](resource-generation.md)。

```powershell
python tools/qualify_native_result_portraits.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --before artifacts/mamizou-duel-kasen-spellA-window --producer artifacts/mamizou-duel-kasen-spellA-result-message-fixed --gpu artifacts/mamizou-duel-kasen-spellA-result-message-fixed-gpu --output artifacts/NEW-result-portrait-check.json
```

狸猫回调绑定阶段仍10/11。全PAK字面引用审计覆盖468份生效编译脚本，仅公共伤害／
防御重置直接读取受击回调，但`KnockBackTarget`存在独立强制伤害路径，不能据无受击框
直接宣布所有特殊路径不可达。

随后华扇保护窗口输入已由`native_mamizou_kasen_protected_original_20261211.json`
补齐原版自然录像／返回：2822更新、471个双方样本、674个演员及飞行物样本配对，
其中43个回调开启时的飞行物样本hitResult为0，经过未抓取的收回姿态并释放。
`native_kasen_occult_route_coverage_20261211.json`只统计中立抓中及符卡保护未抓中这
两条原版路径，2/2；不代表华扇全人物完成，狸猫回调绑定阶段仍10/11。

对照工具现在只取实际`recording_save_frame`之前的原生轨迹。完整生产运行会进入
赛后消息，VS仍在栈上但battle.count停止，因此不能要求完整生产运行的物理更新与
战斗更新始终保持固定差值。修正的是配对范围，没有修改游戏计时。
原版轮询可用`--observe-motion 2509`读取第二队演员向量中该对象的姿态及命中字段，
不执行游戏回调，不修改内存；仍不等同于同一Present捕获。

普通弹幕打断尝试没有作为通过证据。审计确认：`actor_member.nut`将attackLV绑定
take变量0；华扇2509全部4个take为0；原版`ShotCounter`遇任一方等级0直接返回，
不会修改cancelCount。见`native_kasen_shot_counter_audit_20261211.json`。
此前蓄力弹还会以(6,-6)速度抛射，不能把按键已输入当成正面碰撞。已移除普通弹幕
取消这一无效实时控制配方，保留其捕获和生成器快照；主人受击中断等路径仍待验证。

## 妹红自损、1HP下限与回血

`native_mokou_health_original_20261211.json`的清单为三项：自损保留可恢复生命、低血量
自损不会致死、通过普通SP_E恢复到可恢复生命上限。三项均由正常VS PLAYER实际按键
完成，未调整生命或伤害。第二只设备从原版网格实际选择妹红，持续下+C形成自损，
观察到1HP后再按中立C；P0只保持后方向，期间没有攻击输入。

原生7446更新完成并回标题，冻结窗口版的状态／事件相同且无缺失绘制通道。
完整5531更新的原版录像从标题自然播放并返回，922个双方状态样本配对；包括动作、
生命、可恢复生命、允许恢复标志、符力及序列化精度下的坐标。两边在战斗计数5191
到达1HP，在5419通过3040动作恢复到9999，恢复发生在同一回合的3040动作中。
原版`SetSelfDamage`和`LifeRecover`以及妹红SP_E调用来自同一份实际脚本。
这是3/3选定健康条件，不代表妹红全部招式、怪奇组合和中断分支完成，没有像素声明。

选妹红多出一次网格输入，物理帧与战斗count的差为1769，而早前华扇样例为1678。
原版观察器的`--sample-phase`按已固定的原生采样相位选择1，避免沿用2后没有可配对
采样点。该参数只控制只读轮询，不修改计时或输入。录制保存点7300包含实际回血；
较早7150的录制没有覆盖回血，不作为完整健康条件验收。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case mokou-health --output artifacts/NEW-mokou-health --combat-frames 7200 --frames 14000
python tools/qualify_native_mokou_health.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/mokou-health-natural-pilot --gpu artifacts/mokou-health-natural-gpu --recording artifacts/mokou-health-complete-recording --original artifacts/mokou-health-original --output artifacts/NEW-mokou-health-check.json
```

此组继续复用同一个原生资源bank和只读原版输入，原版容器结束后移除；文件数量和
体积见上述健康条件证据。EXE仍为VS2015 Update3 build24210 x86，浮点设置没有改变。


## 白莲咏唱资源：正常获得、消耗及耗尽恢复

`native_hijiri_chant_original_20261211.json`只统计四项条件，4/4通过：
长按C进入3009并从0咏唱至5；五次中立C进入3000，各扣一次至0；
耗尽后的C重新进入3009；继续长按恢复至5。没有修改角色字段、资源次数或正常数值。
本组没有发现游戏实现差异，增加的是实际输入与原版验收，不能算白莲全人物完成。

第二个物理设备从选人网格左、左、下、下选白莲。原生3528更新，
冻结GPU版状态及事件相同、没有缺失绘制通道，最后回到标题且演员对象清空。
前置共用菜单输入还包含一次实际攻击；不能把整份录像描述为无攻击场景。
实际保存的1742更新双轨录像从原版标题自然进入并播放返回；291个状态样本配对，
双方动作、生命、可恢复生命、恢复开关、符力、坐标及白莲咏唱次数均相同。
坐标只比较原生序列化器的六位有效数字，轮询不代表逐更新、同一Present或像素一致。
初始化／结束过渡的空演员读取错误保留在原版报告中，不作为已配对样本。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-hijiri --case hijiri-chant --combat-frames 3600
python tools/qualify_native_hijiri_chant.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/hijiri-chant-natural --gpu artifacts/hijiri-chant-natural-gpu --recording artifacts/hijiri-chant-recording --original artifacts/hijiri-chant-original --output artifacts/NEW-hijiri-check.json
```

共用输入生成器追加的观察字段不改变游戏状态；原版观察器只读新增chant。
编译器、二进制、资源清单和正常运行数值未改变。下一组针对受击中断与搭档切换，
不把本组默认资源循环代替这些条件验收。狸猫特殊回调阶段仍10/11。


## 白莲咏唱：受击中断与后台恢复

`native_hijiri_interrupt_original_20261211.json`另列三项，3/3通过：
咏唱中被实际普攻打断，已获得的1次保留；换灵梦上场后后台计时每420更新补1次；
切回白莲保留2次且后台计时冻结。本组没有发现游戏实现差异，没有更改正常数值。
原生3312更新并自然回标题；冻结GPU版状态／事件完全相同且没有缺失绘制通道。
原版1532更新录像从标题自然播放并返回，256个双方状态样本无差异；
额外配对当前角色身份、白莲主角色的chant和sub_chant。不能只看当前角色：
灵梦上场时白莲的资源仍须从主角色实例读取。

原生采样：count836咏唱获得1次，854受击，884已恢复自由动作；
950至1370为灵梦上场，1364为1次／计时417，1370为2次／计时3；
1376白莲返回时计时6，此后保持。原版在相同采样计数匹配。
最初验收预期误写421，先核查原版JCMP：比较码2为CMP_GE，阈值420。
修正验收器后通过；没有为迎合预期去修改游戏。审计记录保存在报告中。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-hijiri-interrupt --case hijiri-interrupt --combat-frames 3000
python tools/qualify_native_hijiri_chant.py --case interrupt --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/hijiri-interrupt-natural --gpu artifacts/hijiri-interrupt-natural-gpu --recording artifacts/hijiri-interrupt-recording --original artifacts/hijiri-interrupt-original --output artifacts/NEW-hijiri-interrupt-check.json
```

本次两组明确清单合计7/7，不代表白莲全部行为完成；强制换人、反复受击、
其他技能及搭档组合不在本次清单。仍为采样状态配对，不声称同一Present或像素一致。
下一项转向华扇怪奇对象主人受击时的收回／释放条件。


华扇主人受击取消仍未通过：`native_kasen_owner_hit_pending_20261211.json`记0/1。
试探输入均保留，不能因无VM错误或回标题成功就判定已受击取消。
核查表明6帧状态反馈不能直接安排1帧出手差；输入标签也不能代替实际动作／弹道。
共享十一确认前缀在进入战斗后仍有确认，产生真实开局攻击。此前已通过的原版配对
包含相同输入，不作废；新隔离配方应在实际进入战斗后停止菜单确认。
私有逐更新调度试验还在空反馈时覆盖了返回输入，导致暂停往返；该试验配方
已移除，仅保留原始输入、生成器和失败报告。没有据此修改游戏实现或宣称原版差异。
观察器新增主人的原始伤害状态和物理策略可读的对象快照，仍不持有强演员引用。


## 华扇怪奇：飞行中主人受击释放

`native_kasen_owner_hit_original_20261211.json`为1/1通过，补齐上面的待验收项。
改用实际选出的魔理沙，以前+B激光命中华扇；进入战斗后停止菜单确认，避免
十一确认前缀造成开局误攻击。魔理沙搭档用右方向实际改为灵梦，华扇从右列
实际下移三格选择；均非修改角色字段。双方满血进入测试，拉开距离并释放方向
预留后才依次发招。没有修改正常数值、编译产物或游戏实现。

原生2820更新、冻结GPU版及保存版的状态／事件相同，窗口没有缺失绘制通道。
实际1046更新双轨录像由原版自然从标题进入、播放并返回。173个双方状态样本、
189个演员／对象样本无差异。count884华扇生命9999降至9812，进入213受击；
此时2509对象仍为take1、cancelCount3、hitResult0，尚未抓住目标；885对象释放。
原版和原生在相同计数匹配。保持等级0的弹幕取消规则，没有强行把cancelCount清零。
原版观察器额外保存对象首次消失的采样边界，避免漏掉释放后的第一更新。

首次save-frame2760落在暂停之后，导致录像长度检查失败；该报告保留且不验收。
改在仍处于战斗的2724保存，长度1046与物理／战斗计数差吻合；没有改验收器
来忽略长度差。原版仍为轮询状态，不声称逐帧、同一Present或像素一致。
历史无效控制配方及捕获保留，见pending报告的follow_up。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-kasen-owner --case kasen-owner-hit --combat-frames 1800
python tools/qualify_native_kasen_owner_hit.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/kasen-owner-hit-marisa-laser --gpu artifacts/kasen-owner-hit-marisa-laser-gpu --recording artifacts/kasen-owner-hit-marisa-laser-recording-complete --original artifacts/kasen-owner-hit-original --output artifacts/NEW-kasen-owner-check.json
```

华扇清单现为三条已通过路径3/3：中立抓中、狸猫符卡保护时未抓中并收回、
飞行尚未抓中时主人受击释放。不代表华扇全人物完成；已抓目标／收回中主人受击
仍待验证，狸猫符卡受击回调阶段仍10/11。


`native_kasen_capture_hurt_audit_20261211.json`进一步审查了已抓目标期间的受击门槛。
原版2501的7个take、13个key全部没有受击框；正常发射动作2500则有。已通过的
原版中立抓取录像中，全部2501实际样本也为0受击框。一次魔理沙普通B试探未命中
华扇，明确未验收，输入及生成器保留。停止把普通弹幕调时序作为此分支的证明方法。
原版Shot_Okult仍保留owner.IsDamage防护回调，强制伤害或动态改变框体的路径
尚未排除，不能据本审查宣布已抓目标后主人受击释放完成。失败的实时控制配方
未加入正式CLI；没有修改游戏实现。后续转向其他人物可实际触发的资源与命中分支，
保留此强制伤害路径待办。


## 布都盘子生命周期与破盘计数

`native_futo_dish_original_20261211.json`明确列四项，4/4通过：普通B生成留场盘子；
最多保留5个，第六个淘汰最旧者且不增加破盘计数；蓄力B破盘按被移除盘子数计数；
达到10后再补满一批并再次蓄力破坏，计数仍封顶10。第一份短捕获只到10，
不能证明溢出封顶，因此保留它并另跑包含第三批破盘的完整输入。

VS PLAYER实际选布都：第二只设备从默认魔理沙向下一格；第一队狸猫只保持后方向，
无攻击输入。进入战斗后停止菜单确认，正常数值不变。原生5346更新自然回标题，
演员释放完毕；冻结GPU版状态／事件完全相同且没有缺失绘制通道。
实际在物理更新5208保存双轨录像，长度3530，原版从标题自然进入并播放返回；
589个双方状态及有序盘子姿态样本无差异。盘子弱引用只读取原始对象，
不调用游戏方法或持有跨更新强引用。进程间不比较地址，只比较有序motion/take；
最旧盘淘汰用各自进程内的稳定身份顺序独立确认。

采样见证：count1478的5个身份替换满足old[1:]==new[:-1]；
1694计数0到3且盘子5到2，1700到5且盘子清空；2540计数到10；
3164在10时再次补满5个，随后实际进入2020蓄力发射，3410再次清空且计数仍10。
原版源码SetDish在append后循环删除直到len<6，故上限为5；BreakDishCount
加一后大于10即改回10。源码与prepared定义逐字一致。没有改游戏逻辑或编译产物。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-futo-dish --case futo-dish --combat-frames 6000
python tools/qualify_native_futo_dish.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/futo-dish-cap-natural --gpu artifacts/futo-dish-cap-gpu --recording artifacts/futo-dish-cap-recording --original artifacts/futo-dish-cap-original --output artifacts/NEW-futo-dish-check.json
```

本清单不包含怪奇消耗、其他技能的盘子利用、搭档中断及回合重置，不能当布都
全人物完成。轮询依旧不代表逐更新、同一Present或像素一致。初始／结束过渡
空实例读取错误保留在原版报告中；稳定样本已配对。全部资源共用，没有新建整套bank。


## 布都怪奇：空放、普通、九盘特殊及十盘分支

`native_futo_occult_original_20261211.json`列四项，4/4通过。破盘数完全由实际
普通B生成盘子及蓄力B破坏积累，依次获得0、5、9、10，未写角色字段。
0进入2502空放失败，不生成怪奇对象且MP保持1000；5与10生成2509普通对象；
9生成2508特殊对象。成功发射后破盘数清零、MP出现200消耗和正常恢复。
原版Okult_Init在>=4时设10更新无敌，>=7改为15，>=10又清为0；
采样时5／9的最大剩余计时为5／10，10则为0，不能把采样峰值当初始计时。

原生7176物理更新完整回标题并释放演员；冻结GPU及保存版的状态／事件相同，
没有缺失绘制通道。物理7068更新保存真实双轨5390更新录像，原版从标题
自然播放并返回；898个双方状态样本和999个对象相关样本无差异。
配对包括盘子有序姿态、破盘计数、无敌及对象无敌计时、MP与op_stop，以及
怪奇对象2508／2509的存活姿态。源码及prepared定义逐字一致，正常数值未改。
原生与原版采样的四次进入计数分别764、1664、3344、5180；
公共六更新采样点1682、3362、5198的对象族及计数清零一致；原版较密的对象采样
首次出现于1679、3359、5195，与原生逐变化事件中的生成计数相同。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-futo-occult --case futo-occult --frames 18000 --combat-frames 15000
python tools/qualify_native_futo_dish.py --case occult --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --producer artifacts/futo-occult-natural --gpu artifacts/futo-occult-gpu --recording artifacts/futo-occult-recording --original artifacts/futo-occult-original --output artifacts/NEW-futo-occult-check.json
```

共享验收器默认仍检查盘子清单，旧盘子数据4/4回归通过；新增--case occult
独立选择怪奇清单。原版观察器仍只读进程，不执行VM方法或写内存。
本组不证明九盘特殊对象实际命中后的镜头／停顿分支，不覆盖所有怪奇珠组合、
受击中断和搭档组合；仍为轮询状态，非同一Present或像素验收。


## 真实录像：布都／紫，搭档河童／一轮

`native_replay_futo_yukari_20261211.json`为新增整场用例1/1。1000份语料的文件哈希
已核对；762份版本头1551210、238份1551191。后者本轮未播放，不能当损坏文件
或已完成旧录像兼容。按尚缺人物及输入变化选择一份原始双轨8816／8818更新录像，
不按元数据或按键边沿直接算角色入口完成。旧入口语料脚本引用的一些历史清单
当前并不存在，未据此伪造完整覆盖，复用当前可运行的生产录像与Present比较工具。

原生自然标题／录像菜单／对战／返回完整通过。逐更新GPU版实际绘制10425次，
无缺失绘制通道，physical.bin、behavior.txt、teams.txt与无渲染运行逐字节一致。
隔离原版用已有且哈希与12月9日证据一致的Present线程观察模块：
retail-replay-ui-team.dll d333d3a26bf285f0e7dfb332bf9f6e8eedf092edec94877a6822bd5e0643c15e。
它仅替换隔离进程Present分派指针以读取数据，不调用VM方法或更改演员／随机数／
时钟／输入；不能把这种诊断说成完全无进程写入。原版文件以只读挂载复用。

原版自然返回录像菜单，35260行四演员状态、17630行团队状态全部配对，
334970个带类型团队值一致；无缺失、额外或歧义采样。演员浮点比较原始binary32
字，不用六位有效数字近似。团队字段有19个，报告单列随时间变化的字段和常量，
不能把常量相同当相应条件分支验收。所有演员内部字段、子对象和像素仍未全比较。

原版准备工具新增Windows Podman后端及--reuse-private，复用sandbox/retail-worker/game，
先将旧观察标记／流归档到当前精简输出，再写私有配置，结束后将完整流移动到
输出中。EXE／PAK仍挂同一共享bank，不复制完整资源，不改其他工作区。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay sample.rep --workspace sandbox/replay-worker --output artifacts/NEW-full-native --behavior-trace --team-detail-trace --original-terminal
python tools/prepare_retail_natural_replay.py --fixture profiles/default --replay sample.rep --output artifacts/NEW-full-original --private-game sandbox/retail-worker/game --state-dll build/native/retail-replay-ui-team.dll --state-source tests/retail_replay_ui_team_stream.cpp --observer tools/observe_retail_stream_replay.py --reuse-private --podman-exe C:/path/to/podman.exe --image cc7f941f1a2d --container th155-main-NEW-reference --playback-timeout 360 --start
python tools/compare_retail_replay_team_stream.py --reference artifacts/NEW-full-original --stream artifacts/NEW-full-original/retail-replay-state.tsv --native artifacts/NEW-full-native --output artifacts/NEW-full-original/comparison.json
```

观察模块及启动器的现有构建入口为`tools\build_retail_replay_ui_team_stream.cmd`，
它调用项目本地v140_x86.cmd，观察源码静态检查190024210及x86。
须等原版容器终结并产生reference/report.json后运行完整验收。partial-actors.json
是中途诊断，未用于通过判定。示例观察DLL需要按现有VS2015配置构建；不得替换
成来源不明的模块。此用例三个步骤（原生、全帧GPU、原版字段配对）均已通过，
不表示全游戏或四个人物全部条件完成。


## 真实录像：堇子／神子，搭档狸猫／恋

`native_replay_usami_miko_20261211.json`新增一份整场验收1/1，三步骤均通过：
原生完整播放、每更新GPU绘制、原版Present演员及团队配对。原始双轨均8057更新，
原生输入、behavior.txt及teams.txt在有无GPU时逐字节一致；GPU无缺失绘制通道。
原版自然播放并返回录像菜单，32224行演员状态、16112行团队状态、306128个
带类型团队值一致，无缺失、额外或歧义采样。仍不比较画面像素或所有内部字段。

报告新增各实例实际观察到的动作集合：恋始终为3910待机，因此不能因搭档
元数据出现koishi就声称恋主动战斗已完成。堇子、神子及狸猫观察到实际招式、
受击及换人相关动作；这也不代表其全部条件分支已验收。

新增select_native_replay_scout.py从已核对哈希的语料中按待查人物和输入变化选择，
完整区分762份1551210与238份1551191；不重写录像、不复制全套bank。
qualify_native_replay_scout.py统一检查完整演员／团队配对、三种运行的绑定关系、
每更新GPU、私有配置及只读挂载，并列出常量字段和实际动作。用前一份布都／紫
数据回归通过；旧手工选取JSON的selection字段也可读取。

```powershell
python tools/select_native_replay_scout.py --corpus artifacts/replay-corpus --targets miko,koishi,sinmyoumaru,usami,udonge,doremy,jyoon --output artifacts/NEW-selection/plan.json
python tools/qualify_native_replay_scout.py --native artifacts/replay-scout-usami-miko-native --gpu artifacts/replay-scout-usami-miko-gpu --reference artifacts/replay-scout-usami-miko-original --selection artifacts/replay-scout-selection02/plan.json --output artifacts/NEW-scout-check.json
```

选取评分、人物元数据、常量字段相同均不算动作入口或内部条件通过。历史覆盖
与当前验收仍按各自有限清单报告，不相加为全游戏完成率。


## 恋SP_D2强制抓取的命中门槛

`native_koishi_grab_hit_gate_20261211.json`审查了狸猫符卡待办的一个候选入口，
没有执行新的无效命中试探。原版koishi.nut的SP_D2_Init子闭包476明确检查
flag5.arm.hitResult & 1后才调用target.DamageGrab_Common；原版HitActor
向hitResult按位或2，无法让原本为0的结果满足玩家命中位1。因此不能把
“伸手打中狸猫分身”等普通子对象事件直接当成本体强制抓取的触发证据。

两个生效脚本与prepared payload逐字一致，报告钉住原版指令字；没有改游戏实现。
此前已经存在玩家命中位、混合命中、其他抓取或强制伤害仍未排除，不能据此
宣称整个符卡回调不可达或已还原完。狸猫特殊回调阶段仍10/11。

```powershell
python tools/audit_native_koishi_grab_hit_gate.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --output artifacts/NEW-koishi-gate.json
```

## 真实录像：魔理沙／河童，搭档天子／一轮的内部标量

`evidence/native_replay_marisa_nitori_scalars_20261211.json` 的四项清单4/4通过。
原始双轨8735／8734更新，从自然标题、录像菜单完整播放并返回；原生10342次物理更新，
GPU每次更新绘制，输入、演员和团队轨迹逐字节一致，没有缺失绘制通道。
原版34936条演员状态、17468条队伍记录（331892个带类型数值）无差异。
四个演员类分别194／198／195／196个声明槽，共6838722个槽位参与34936条摘要比较，
全部一致；原始数值及空值有区分，不透明引用不比较内容。天子及一轮均有实际主动招式，
但这些见证不代表四个人物的全部条件、子对象或像素完成。

原版首次观察时限300秒，在最后返回前被工具终止；已采34496条摘要无差异但缺440条，
明确不通过。保留该捕获，改观察预算480秒重新冷启动，完整通过；没有修改原版时钟、
演员、录像或游戏实现。源码及预处理的四个人物本体／弹幕共8份编译脚本逐字节一致。
把标量比较报告的一个输入哈希改成错误值后，整场验收器拒绝并返回退出码1；
真实捕获没有改动。工具负对照、超时审计及本阶段文件体积见同名前缀的audit证据。

```powershell
python tools/compare_script_state_audit.py --native artifacts/replay-scout-marisa-nitori-native/audit.txt --original artifacts/replay-scout-marisa-nitori-original-complete/retail-replay-state.tsv --output artifacts/replay-scout-marisa-nitori-original-complete/full-audit.json
python tools/qualify_native_replay_scout.py --native artifacts/replay-scout-marisa-nitori-native --gpu artifacts/replay-scout-marisa-nitori-gpu --reference artifacts/replay-scout-marisa-nitori-original-complete --selection artifacts/replay-scout-selection06/plan.json --scalar-audit artifacts/replay-scout-marisa-nitori-original-complete/full-audit.json --instrumentation artifacts/replay-scout-marisa-nitori-instrumentation --output artifacts/NEW-marisa-nitori-check.json
```

## 真实录像：华扇／哆来咪，搭档灵梦／华扇的内部标量

`evidence/native_replay_kasen_doremy_scalars_20261211.json` 四项清单4/4通过。
双轨7636更新，原生从标题自然播放并返回，共9243次物理更新；逐更新GPU版的
输入、演员、队伍轨迹完全相同，没有缺失绘制通道。隔离原版完整播放并返回后，
30540条演员状态、15270条队伍记录（290130个带类型值）及30540条内部标量摘要
全部相同。四实例共5978205个声明槽参与摘要，两个华扇实例使用相同类结构。
复用上一用例冻结的通用诊断构建，不复制资源；报告含本例及共享诊断材料72文件，
35760523字节。没有更改游戏实现和正常数值。

哆来咪及灵梦有实际主动招式，右侧后台华扇始终3910待机，不能据角色元数据计作
其主动行为覆盖。摘要不比较对象／数组内容；梦魂库存及收集、消耗等条件另列专项，
此整场结果不能代替专项完成。狸猫符卡受击回调仍10/11。

```powershell
python tools/qualify_native_replay_scout.py --native artifacts/replay-scout-kasen-doremy-native --gpu artifacts/replay-scout-kasen-doremy-gpu --reference artifacts/replay-scout-kasen-doremy-original --selection artifacts/replay-scout-selection07/plan.json --scalar-audit artifacts/replay-scout-kasen-doremy-original/full-audit.json --instrumentation artifacts/replay-scout-marisa-nitori-instrumentation --output artifacts/NEW-kasen-doremy-check.json
```

## 哆来咪梦魂：实际拾取、满额继续拾取与怪奇消耗

`evidence/native_doremy_mukon_20261211.json` 三项资源条件3/3通过。
VS PLAYER以正常物理输入选狸猫／哆来咪，实际前向B射击生成梦魂，飞行接触收集；
没有写演员、资源或胜负。原生4440更新自然返回标题，冻结保存版和未重建的正式
GPU程序的规范状态／事件完全相同，GPU无缺失绘制通道。只读对象位置用于实时输入
决策，独立于规范验收流；位置API及透明性证据见
`native_procgroup_position_inspection_20261211.json`。

物理4344保存真实双轨2666更新录像。原版从标题自然播放并返回后，10664条演员状态、
101308个带类型队伍值、10664条内部摘要均相同；另直接比较5332个梦魂数值与音效
计时原始类型／32位值，全部匹配。count1102达到25，1727达到100；随后继续实际拾取，
梦魂保持100并再次设置拾取音效计时3；怪奇在2465执行消耗至75。原包及prepared的
四份相关编译脚本逐字节一致，源码明确每个此类梦魂加5、封顶100、每25生成库存、
怪奇消耗25。本组没有发现游戏实现差异。

原生库存见证为0到4，消耗后最旧者退出列表且剩3个。该资源用例未直接比较原版数组
及子对象释放边界，由下节库存专项另行验证，不能因父对象资源相同就宣称生命周期完成。
其他资源档位和空资源由后续五档用例另验；中断、搭档及回合重置仍待验证。

前两套控制输入都未真正收集到梦魂，明确失败并保留；先核对原版收集回调和PAT碰撞框，
再用同一物理输入的只读位置捕获确认：前向射击把本体推远，梦魂则上浮。改为追踪
实际位置后通过。没有因控制器未触发就修改游戏。失败配方及全阶段文件体积见
`evidence/native_doremy_mukon_controller_20261211.json`。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver build/script-state-audit/th155-audit-input.exe --fixture profiles/default --output artifacts/NEW-doremy --case doremy-mukon --combat-frames 9000 --frames 14000
python tools/qualify_native_doremy_mukon.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/doremy-mukon-live --recording artifacts/doremy-mukon-recording --gpu artifacts/doremy-mukon-gpu --native artifacts/doremy-mukon-replay-native --original artifacts/doremy-mukon-original --output artifacts/NEW-doremy-check.json
```

诊断器构建参数为 `tools\build_script_state_audit.cmd --watch-field mukon_charge
--watch-field mukon_se`。规范验收未将辅助位置加入GPU／原版对象位置比较。

## 哆来咪库存：原版数组、对象顺序与组释放边界

`evidence/native_doremy_stock_20261211.json` 另列三项，3/3通过：库存长度随梦魂
依次0／1／2／3／4再到3；怪奇移除最旧成员，顺序[1,2,3,4]变为[2,3,4]；
退出数组的对象继续淡出，随后从其原始演员组中移除。局部编号来自每个进程内
首次出现在数组中的顺序，不比较跨进程地址。

复用上一节真实2666更新录像及逐更新GPU证据，新诊断器的物理输入、演员及队伍
轨迹与该GPU结果完全相同。原版重新自然播放并返回；2666份实际库存数组、
5001条追踪记录全部配对，其中4804条对象仍在演员组，197条为移除后的空记录。
存活时的motion／take／key及x／y原始binary32值全部一致。count2465退出库存，
2465至2469仍在组，2470首次离组；不是退出数组时就已释放。演员、队伍、内部摘要
及5332个梦魂／音效计时原始值也继续匹配。

新增 `--array-member mukon_stock` 只用于诊断构建。原生仅跨更新保留C++弱引用，
原版仅保留观察器自己的整数地址，离开原始组缓存后不再解引用旧对象；不调用
Foreach或游戏方法、不持有Squirrel强引用。组移除边界不等于析构／引用计数证明，
录像EOF仍剩的三个对象跨场景释放也未在此直接比较。

负对照保持演员摘要不变，分别交换一个实际库存记录的顺序、提前移除一个对象，
都得到恰好一处相应差异并返回退出码1；旧资源验收默认模式仍3/3通过。
出处、边界和文件体积见 `native_doremy_stock_inspection_20261211.json`。
本组没有更改游戏实现或正常数值，默认运行程序未重新构建。

```powershell
tools\build_script_state_audit.cmd --watch-field mukon_charge --watch-field mukon_se --array-member mukon_stock
python tools/compare_script_state_array.py --native artifacts/doremy-stock-native/audit.txt --original artifacts/doremy-stock-original/retail-replay-state.tsv --build-report artifacts/doremy-stock-instrumentation/instrumentation-build.json --output artifacts/NEW-stock-arrays.json
python tools/qualify_native_doremy_mukon.py --case stock --array-report artifacts/doremy-stock-original/full-array.json --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/doremy-mukon-live --recording artifacts/doremy-mukon-recording --gpu artifacts/doremy-mukon-gpu --native artifacts/doremy-stock-native --original artifacts/doremy-stock-original --output artifacts/NEW-stock-check.json
```

## 哆来咪怪奇：100／75／50／25／0五档实际参数

`evidence/native_doremy_levels_20261211.json` 五档清单5/5通过。先用已验证的实际
射击和飞行收集攒到100，再等待正常OP停计及MP恢复后连续施放，依次获得五档，
没有修改数值。原生5706次物理更新自然回标题，冻结保存版和正式GPU的规范状态／
事件一致；物理5616保存真实双轨3938更新录像。原版自然播放并返回后，15752条
演员状态／摘要、149644个带类型队伍值、7876个梦魂及音效计时原始值全部一致。

| 施放前梦魂 | 施放计数 | 施放后梦魂 | 子对象缩放 | 子对象旋转速度 |
| --- | --- | --- | --- | --- |
| 100 | 2465 | 75 | 3.5 | -6.0（float） |
| 75 | 2781 | 50 | 3.0 | -10.0（float） |
| 50 | 3099 | 25 | 2.5 | -15.0（float） |
| 25 | 3417 | 0 | 2.0 | -22.5（float） |
| 0 | 3735 | 0 | 1.0 | -30（integer） |

新增数组子对象字段 `flag1` 和 `flag5.shotRotSpeed` 的类型／原始32位值比较；
后者直接读类槽中的表成员，不调用getter或游戏方法。全部4198条怪奇对象追踪记录
匹配，其中2073条仍在演员组，2125条为移除后的空记录。对象顺序、动作与坐标也一致。
本例0档生成新洞后，3735至3938的204次更新内，上一个洞及空档洞都仍在数组和组中；
这只是该观察区间的事实，不证明无限存活。

负对照分别把一条旋转速度改动1 ULP、把integer -30改成数值相同的float -30，
均恰好检出一条对象字段差异并返回退出码1。旧的无附加字段数组比较和库存专项
各通过必要回归。出处、文件体积和边界见 `native_doremy_levels_inspection_20261211.json`。
没有修改游戏实现或正式EXE；此用例不证明实际发射与受击停火、搭档切换和回合重置。

```powershell
tools\build_script_state_audit.cmd --watch-field mukon_charge --watch-field mukon_se --array-member back_hole --array-field flag1 --array-field flag5.shotRotSpeed
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver build/script-state-audit/th155-audit-input.exe --fixture profiles/default --output artifacts/NEW-doremy-levels --case doremy-levels --combat-frames 9000 --frames 14000
python tools/qualify_native_doremy_mukon.py --case levels --array-report artifacts/doremy-levels-original/full-array.json --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/doremy-levels-pilot --recording artifacts/doremy-levels-recording --gpu artifacts/doremy-levels-gpu --native artifacts/doremy-levels-native --original artifacts/doremy-levels-original --output artifacts/NEW-levels-check.json
```

## 哆来咪梦洞：周期发射与主人受击后的停火

`evidence/native_doremy_owner_hit_20261211.json` 两项动态条件2/2通过。
此前“吸弹／反击”的称呼不准确：这里的正档位子状态按计数周期发射，不依赖敌方弹幕
接触；多洞接近另有联动路径。本组验证单洞的周期发射及主人受击后的`flag5.damage`
停火标志，不能据此断言全人物不存在其他弹幕相互作用。

物理输入实际选魔理沙／哆来咪。正常收集、施放后，观察到11个发射更新、21个新
Occult_Mukon实例；每个发射更新均满足子对象count%3==1、flag3>=25。
魔理沙前+B激光造成187伤害，count2525进入213受击，2526停火标志置true。
此时发射角24度仍在可发射范围，之后344次更新内计数57增至401，角度保持24，
没有新发射；主人2628恢复后继续观察242次更新，标志未复位，梦洞仍在演员组中。

原生4644次物理更新自然回标题，冻结保存及正式GPU的规范状态／事件完全一致，
GPU无缺失绘制通道。物理4548保存真实双轨2870更新录像，原版自然播放并返回后，
11480条演员状态／摘要、109060个队伍值、402条梦洞记录全部相同。子对象直接配对
`flag5.damage`、count、flag3、`flag5.shotRot`、flag1、`flag5.shotRotSpeed`的类型／
原始值及存活姿态；主人受击判定按原始IsDamage的motion区间核对。

第一轮控制器误把2509/take2的Occult_Stump当子弹，并等到旋转扫过发射范围才试图
进攻，未验收。先审计原版构造器确认Occult_Mukon使用take4，再改为远距激光命中。
失败配方保留，过程和文件体积见 `native_doremy_owner_hit_inspection_20261211.json`。
没有改游戏实现或正常数值。

发射实例计数来自原生／GPU，原版直接比较的是发射器字段、姿态及演员／队伍轨迹，
没有逐个配对所有子弹。激光可另行取消已有子弹，不把其消失归因于停火标志。
本例置位时未恰好落在发射余数；源码设置标志后仍继续本次分支，同更新的余下条件
若满足仍可能发射，不能泛化成“置位当刻绝无新弹”。搭档、多洞联动和回合重置另待验证。

```powershell
tools\build_script_state_audit.cmd --watch-field mukon_charge --watch-field mukon_se --array-member back_hole --array-field flag5.damage --array-field count --array-field flag3 --array-field flag5.shotRot --array-field flag1 --array-field flag5.shotRotSpeed
python tools/qualify_native_doremy_owner_hit.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/doremy-owner-hit-marisa --recording artifacts/doremy-owner-hit-recording --gpu artifacts/doremy-owner-hit-gpu --native artifacts/doremy-owner-hit-native --original artifacts/doremy-owner-hit-original --output artifacts/NEW-owner-hit-check.json
```

## EFT 非空参数限制的调用排查

`native_effect_parameter_triage_20261211.json` 是静态排查，不是特效验收。
540个已准备脚本中找到16个字面量调用点，按脚本内容及函数位置去重为13个；
这些直接 `effect.Create` 的第三个用户参数均在无分支的实参构造序列中置为null，
所以目前没有依据把战斗宿主的非空参数限制认定为实际阻断。
UI与战斗接收者同名，动态名称、别名及未准备脚本仍不在此结论内。
工具只先读6字节签名，识别为脚本后才读全文件，避免扫描大体积图像资源。

```powershell
python tools/audit_native_effect_parameters.py --assets build/prepared-resources --output artifacts/NEW-effect-parameter-audit.json
```

## 心／女苑整场原版标量对照

`native_replay_kokoro_jyoon_scalars_20261211.json` 的四项清单4/4通过。
从现有1000份语料中按哈希选择未改动的1.21b录像，双轨8456／8453更新，
自然标题→录像菜单→完整播放→返回。原生诊断与正式GPU每更新绘制的动作、队伍、
物理输入完全一致；原版完整返回后，33812条演员记录、321214个带类型队伍值及
全部声明标量摘要一致。构建仍为VS2015 Update3 24210 x86，正式EXE没有改动。

`native_replay_kokoro_jyoon_watch_20261211.json` 另绑定59171个直接原始值。
本例emotion始终-1，emotionChange／spellA_Charge以及紫苑相关四字段保持默认，
不能计作动态条件通过；华扇仅304／3910、哆来咪仅3910，也不计作实际换人覆盖。
本组67文件、49953016字节，无新增整套资源或逐帧图像。

```powershell
python tools/qualify_native_replay_scout.py --native artifacts/replay-scout-kokoro-jyoon-native --gpu artifacts/replay-scout-kokoro-jyoon-gpu --reference artifacts/replay-scout-kokoro-jyoon-original --selection artifacts/replay-scout-selection08/plan.json --scalar-audit artifacts/replay-scout-kokoro-jyoon-original/full-audit.json --instrumentation artifacts/replay-scout-kokoro-jyoon-instrumentation --output artifacts/NEW-kokoro-jyoon-check.json
```

## 心：三个正常技能的情绪变化

`native_kokoro_emotion_20261211.json` 的三个变化3/3通过。
物理选择狸猫／心，以前+C、无方向+C、上+C依次实际施放SP_A／SP_D／SP_F，
emotion在战斗计数761由-1变2、953变0、1145变1，每段继续观察至少180次物理更新。
3084次输入自然回标题，演员归零；冻结保存及正式GPU的状态／事件／物理输入一致。
真实保存1328／1328双轨录像，再从正常录像菜单播放，原版自然返回后5312条演员
记录、50464个队伍值及声明标量摘要全部一致，三字段3984个类型／原始值精确相同。
逐次变化另与实时输入观测配对，源构造器及资源哈希也绑定原版。

验收初稿任意要求至少100个事件值，但按变化记录的事件流仅72个相关值且没有差异。
先修验收器为逐次变化及三个字段都须匹配、并有变化前状态，复用原始捕获通过；
没有修改游戏实现。详情见 `native_kokoro_emotion_inspection_20261211.json`。
同情绪重复调用、面具及UV内容、情绪消耗、受击清理和符卡交互不在本例结论内；
emotionChange和spellA_Charge保持默认，也不计动态覆盖。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver artifacts/replay-scout-kokoro-jyoon-instrumentation/diagnostic-driver.exe --fixture profiles/default --output artifacts/NEW-kokoro-emotion --case kokoro-emotion --combat-frames 3200 --frames 6500
python tools/qualify_native_kokoro_emotion.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/kokoro-emotion-pilot --recording artifacts/kokoro-emotion-recording --gpu artifacts/kokoro-emotion-gpu --native artifacts/kokoro-emotion-native --original artifacts/kokoro-emotion-original --output artifacts/NEW-emotion-check.json
```

## 有界过程对象诊断及旧原版捕获复用

诊断构建可加 `--group-motion 2508 --group-begin 2100 --group-end 2350`。
仅在指定更新范围读取 `battle.group_player` 缓存中属于四个玩家的指定motion对象，
记录有序快照的motion／take／key、x/y/vx/vy原始字及四个脚本槽。
快照索引不表示跨更新身份，不证明对象析构；引用槽仅标为opaque。
`compare_script_state_group.py` 校验完整范围、连续索引、重复Present稳定性及原始值。
`--partial` 始终不计通过。首例及日志提取器修正见
`native_group_snapshot_inspection_20261211.json`。

验收器 `qualify_native_replay_scout.py` 增加 `--retail-instrumentation`，
允许修复原生代码后复用既有原版捕获，避免只为重新生成DLL而重跑相同原版。
两端四个诊断头、watch字段、group配置必须完全相同，分别校验实际构建记录、
编译器、DLL、EXE、源代码和捕获哈希。原始状态比较仍须全部通过。
`--stock-driver` 可指向已归档的正式GPU程序，以便正式bin重建后复核旧证据。

```powershell
python tools/compare_script_state_group.py --native artifacts/doremy-proc-order-final-native/audit.txt --original artifacts/doremy-particle-window2-original/retail-replay-state.tsv --build-report artifacts/doremy-proc-order-final-instrumentation/instrumentation-build.json --output artifacts/NEW-group-check.json
```

## 公共 Actor2DProcGroup：修正 Add 的链表插入方向

`native_proc_group_add_order_20261211.json` 的整场四项验收4/4，必要回归2/2通过。
新的哆来咪／女苑录像原先动作和队伍值完全相同，但59条内部摘要不同。
直接读取发现44个mukon_charge值、30个mukon_se值不同，首处2338更新为52对47。
对象快照把原因前移到2228更新：六个新梦魂的位置集合相同，处理顺序相反，
随后不同对象取得了不同随机相位和拾取时刻。没有用修改资源数值掩盖时序差异。

原版4a2330..4a2369和470050／413f10确认Add在首节点之前插入；
Foreach沿前驱从尾部遍历，实际组合按加入顺序处理。重建曾尾插，造成相反顺序。
`native_actor_proc_group.h` 现使用push_front，保留原版遍历及共享参数暂存语义。
遍历途中Add的新对象可在本轮末尾被访问。

旧oracle只执行原版Foreach，对手工尾插的链表做比较，因此没有检查原版Add。
现按已审计的头插规则准备边界夹具，6656例／255016个词通过；实际原生VM的
20项检查也通过。该oracle仍不宣称执行了原版Add，完整录像是另一项独立证据。
VM探针改为复用共享私有worker，旧构建入口不再依赖已删除目录的archive_path.cpp。

固定VS2015 Update3 24210 x86重新构建正式程序后，双轨9139／9140更新录像
自然播放并返回，36556条演员记录、347282个队伍值及全部声明标量摘要精确相同。
18278个梦魂计数／音效计时值和251次更新中的2260条有序对象快照也完全相同。
正式GPU每更新绘制与诊断程序的动作、队伍、物理输入一致。华扇／哆来咪整场及
五档梦洞既有用例的动作、队伍、完整标量回归都通过，复用已保存的原版数据。
本修复仅一轮游戏候选即通过；工具问题另行审计记录，没有触及三轮失败门槛。

本组保留360文件、252609276字节，原版和不可变资源仍共享，无新增整套资源树或
逐帧图片。正式程序哈希见该证据文件；旧程序保存在
`artifacts/proc-order-pre-fix-binaries`，本次正式程序及构建记录归档在
`artifacts/doremy-proc-order-final-instrumentation`。
此录像的紫苑标志变化发生在搭档切换附近，不计女苑秘术或完整子对象生命周期验收。

```powershell
tools\build_delivery.cmd --jobs 4
tools\build_native_actor_proc_oracle.cmd
build\native\actor-proc-oracle.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
python tests/check_native_actor_proc_group.py --assets build/prepared-resources --driver bin/th155-input.exe --output artifacts/NEW-proc-VM
python tools/qualify_native_replay_scout.py --native artifacts/doremy-proc-order-final-native --gpu artifacts/doremy-proc-order-final-gpu --reference artifacts/doremy-particle-window2-original --selection artifacts/replay-scout-selection09/plan.json --scalar-audit artifacts/doremy-particle-window2-original/full-audit.json --instrumentation artifacts/doremy-proc-order-final-instrumentation --retail-instrumentation artifacts/doremy-particle-window2-instrumentation --stock-driver artifacts/doremy-proc-order-final-instrumentation/stock-driver.exe --output artifacts/NEW-proc-order-check.json
```

## 跨主人动作的引用子对象诊断

`build_script_state_audit.cmd --child-motion -1` 选取所有主人动作，0仍关闭子对象观察，
正数仍限定单一动作。这样可连续观察主人从2500进入2502时同一成员所指对象的状态。
除原有 `AUDIT_CHILD` 脚本槽外，另输出 `AUDIT_CHILD_POSE` 的原生存在标志、
motion／take／key及x/y/vx/vy原始字；不调用对象方法，不跨更新持有子对象。
缺少成员或原生绑定时记录明确的不存在状态，不据此断言对象析构。

`compare_script_state_child.py` 校验姿态与槽位的完整键集和重复Present稳定性。
没有姿态记录的旧格式仍可比较已有槽位，报告姿态覆盖为0。
女苑用例中的单条子对象x改动1 ULP会准确拒绝，原有槽位比较仍为零差异；
旧针妙丸22144条／51条实际子引用记录也通过兼容回归。

```powershell
tools\build_script_state_audit.cmd --watch-field shion_act --watch-field shion_ban --watch-field wait_input --watch-field stg_mode --child-motion -1 --child-member shion --child-field life --child-field count
python tools/compare_script_state_child.py --native artifacts/jyoon-occult-native/audit.txt --original artifacts/jyoon-occult-original/retail-replay-state.tsv --build-report artifacts/jyoon-occult-instrumentation/instrumentation-build.json --output artifacts/NEW-child-pose-check.json
```

## 女苑：秘术出场、主动换位、紫苑被击落后的返回

`native_jyoon_occult_20261211.json` 三项清单3/3通过，游戏实现未修改。
私有score只增加 `character.jyoon=1`，其余带类型存档值及system字节保持不变；
原版与原生使用相同配置。此夹具用于选人，不计自然解锁，也不改战斗数值。

物理选择魔理沙／女苑，A+B于战斗计数774、1146两次正常施放，紫苑进入5300，
生命重置100，各消耗200 MP。第一次出场期间再次A+B，于829进入主人2502／
紫苑5310；前后位置精确互换：女苑768/360与紫苑575.5/310互换，生命仍为100。
第二次出场受到激光，1182生命100降至-20，1183进入5100受击，1260返回5000，
shion_act清除，之后再观察194更新。主人同时受击，源码先检查紫苑life<=0，
所以这里只验收紫苑被击落路径，不算主人单独受击退出。

3210次物理更新自然回标题并确认原生演员归零，冻结保存及正式GPU的状态／事件／
输入一致。真实双轨1454更新录像经正常菜单播放，原版自然返回后，5816条演员
记录、55252个队伍值、声明标量摘要、5816个选定字段值完全一致。紫苑全程1454条
引用存在、原生姿态、life/count也逐项一致，没有用恢复捕获状态替代自然启动。

首次控制等到自由动作才尝试，换位已落在秘术结束后；第二次B3在原生触发普通
搭档切换。最后A+B在秘术仍活动时完成换位。B3另以真实双轨848更新录像配对，
原版也在计数821进入主人3910／紫苑5009；3392条演员记录、32224个队伍值、
全量声明标量及848条紫苑引用槽位和姿态一致。该上下文普通换人优先级1/1通过，
见 `native_jyoon_b3_priority_20261211.json`；不能据此断言B3在所有秘术状态均无用途。
原控制报告未满足主动A+B换位目标，其失败结果保留。控制器和验证器审计见
`native_jyoon_occult_inspection_20261211.json`；本阶段137文件、32447423字节，
没有新增整套资源或逐帧图像。自然计时结束、离屏、主人单独受击、空中变化、
每枚发射物以及完整对象析构仍不在本组三项结论内。

```powershell
python tools/prepare_native_character_fixture.py --fixture profiles/default --driver bin/th155-input.exe --game D:/Touhou-project/Game/th155-1.21b --character jyoon --output artifacts/NEW-jyoon-fixture
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture artifacts/jyoon-occult-fixture/profile --output artifacts/NEW-jyoon-occult --case jyoon-occult --combat-frames 3200 --frames 6200
python tools/qualify_native_jyoon_occult.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --fixture artifacts/jyoon-occult-fixture --producer artifacts/jyoon-occult-active-chord --recording artifacts/jyoon-occult-recording --gpu artifacts/jyoon-occult-live-gpu --native artifacts/jyoon-occult-native --original artifacts/jyoon-occult-original --output artifacts/NEW-jyoon-check.json
```

## 原版录像返回的 Present 尾段验收

`native_replay_terminal_ui_verifier_20261211.json`记录验证器审计3/3通过：
默认内存轮询控制器可能在浏览器pause归零、渐入fade仍为1时结束，且其报告没有
`last_ui`。完整配对验收现在独立读取已绑定原版流最后一条UI，要求replay/fade/pause
均为0且处于浏览器或标题，同时校验冻结控制器文件哈希。两个真实提前结束捕获
被拒绝；使用 `--observer tools/observe_retail_stream_replay.py` 的完整尾段通过，
既有B3流也通过兼容回归。原失败捕获保留，没有改报告或游戏实现来通过。

## 女苑：自然超时与主人单独受击退出

`native_jyoon_occult_exits_20261211.json`两项清单2/2通过，游戏实现未修改。
两例都使用同一私有女苑选人存档、正常键盘／手柄输入、真实双轨录像和自然菜单
播放；正式GPU逐更新与诊断原生轨迹一致，原版等待浏览器渐入完全结束才收尾。

自然超时：计数774进入5300，781进入take1，856的子计时到75进入take2，869
首次回5000；其后有正常5002等待动作，992恢复5000，再观察180更新。女苑全程
9999生命且没有受击，紫苑全程100生命。1172更新录像中4688条演员、44536个
队伍值、全声明标量、选定字段及1172条子对象槽位／姿态均与原版一致。

主人单独受击：804进入5300，811进入take1；863女苑生命9999降至9749，紫苑
仍100。864在子计时53时进入take2，877回5000，986最终回5000，再观察180更新。
没有进入5100击落动作。1166更新录像中4664条演员、44308个队伍值、全声明标量、
选定字段及1166条子对象槽位／姿态均与原版一致。观察事件与正式录像关键状态
全部配对，不能把此前主人／紫苑同时受击的用例代替这条独立分支。

两个控制配方首次即实际触发；0次游戏修复候选。包括被拒绝的轮询尾段捕获与复用
诊断包，本阶段213文件、35257151字节，无整套资源副本及逐帧图像。地面所选分支
通过不代表空中、离屏、角色切换、每枚发射物或对象析构／引用计数完整完成。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture artifacts/jyoon-occult-fixture/profile --output artifacts/NEW-jyoon-timeout --case jyoon-timeout --combat-frames 1600 --frames 4400
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture artifacts/jyoon-occult-fixture/profile --output artifacts/NEW-jyoon-owner --case jyoon-owner-hit --combat-frames 1600 --frames 4400
python tools/qualify_native_jyoon_exits.py --fixture artifacts/jyoon-occult-fixture --game D:/Touhou-project/Game/th155-1.21b --output artifacts/NEW-jyoon-exits.json
```

## 女苑：空中秘术施放与空中主动换位

`native_jyoon_air_occult_20261211.json`两项清单2/2通过，无游戏实现修改。
物理上升后计数786进入原版 `Okult_Air_Init` 的2501，紫苑进入5300；主人自然回到
中线后再次上升，在紫苑仍活动时A+B，847进入2502／5310，前后x/y的浮点原始字
精确互换。女苑换位前y约232.1，确实处于空中；两次操作各消耗200 MP，紫苑
生命保持100，880回5000后又观察184更新，双方主人均未受击。

真实1064更新双轨录像正常菜单播放，原版4256条演员、40432个队伍值、全声明
标量、4256个选定字段值和1064条紫苑槽位／姿态均一致。冻结物理输入的保存及
GPU观察事件一致；正式GPU逐更新状态亦一致，原版浏览器返回渐入结束。

控制器审计见 `native_jyoon_air_inspection_20261211.json`：最初40更新延迟虽出现
换位，主人已经落回中线，不算空中换位；18更新时A+B未触发换位。检查动作轨迹
后改为自然恢复、再次上升再换位。早期粗通过和失败捕获均保留。验证器复用旧地面
捕获仍3/3通过，而将该地面捕获作为空中验收明确0/2拒绝。只验收本例两条空中路径，
不宣布空中持有动作的所有取消、离屏、角色切换或对象析构已完成。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture artifacts/jyoon-occult-fixture/profile --output artifacts/NEW-jyoon-air --case jyoon-air-swap --combat-frames 1800 --frames 4400
python tools/qualify_native_jyoon_occult.py --air-swap --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --fixture artifacts/jyoon-occult-fixture --producer artifacts/jyoon-air-rise-control --recording artifacts/jyoon-air-recording --gpu artifacts/jyoon-air-live-gpu --native artifacts/jyoon-air-native --original artifacts/jyoon-air-original --output artifacts/NEW-jyoon-air-check.json
```

## 恋／天子完整录像标量配对

`native_replay_koishi_tenshi_scalar_20261211.json`单份完整对照1/1通过，无游戏实现
修改。原始录像SHA为8733b611…f12ae2e2，两条轨道7859／7862更新，搭档魔理沙／
妹红，舞台3；正常标题／录像菜单播放，正式GPU每次更新绘制与诊断原生轨迹一致。
原版自然返回标题并等到fade为0，完整7859更新的31436条演员记录、298642个
带类型队伍值及全部声明标量摘要均匹配，没有部分捕获替代完整验收。

首次默认exact-EOF要求两条轨道都耗尽，因而报告失败。使用已固定原版脚本的
`--original-terminal` 后，本例原生观察到result回调分支，自然消费7859／7859，
第二轨3字尾部保留，原版完整状态键集也恰好到7859。没有编辑轨道长度，
原失败报告仍保留。与标量摘要一致不等于嵌套表、每枚子对象、完整人物条件或像素
已经验收；具体动作覆盖见完整配对报告，而非仅凭选人元数据计算。

```powershell
python tools/qualify_native_replay_scout.py --native artifacts/replay-scout-koishi-tenshi-native-terminal --gpu artifacts/replay-scout-koishi-tenshi-gpu --reference artifacts/replay-scout-koishi-tenshi-original --selection artifacts/replay-scout-selection10/plan.json --scalar-audit artifacts/replay-scout-koishi-tenshi-original/full-audit.json --instrumentation artifacts/jyoon-occult-instrumentation --output artifacts/NEW-koishi-tenshi-check.json
```

## 原版／原生数组值只读观察

`build_script_state_audit.cmd --value-array NAME`可重复选择声明数组，单数组上限256。
`AUDIT_VALUES`逐项记录长度、声明存在、数字／布尔／null类型及原始字；非null引用
统一为opaque，不比较进程地址，也不声称比较闭包身份或表内容。原版直接读内存，
原生直接读VM槽，不调用VM、不持有跨更新强引用。只存在于诊断编译，正式程序不改。

`compare_script_state_values.py`校验全部演员×所选数组的完整键集、声明和类型，
原版重复Present必须稳定；部分捕获不予完整验收。`native_value_array_diagnostic_20261211.json`
记录2/2验证：恋用例39648行／29736数组值精确一致；单独将计数761的preAutoCount[0]
从120改121，准确拒绝1行，其他结构门槛仍通过。顶层标量摘要中的opaque数组不能
替代这类内容验证。指针、闭包身份、嵌套表及析构仍不在本观察器结论内。

```powershell
tools\build_script_state_audit.cmd --value-array autoCount --value-array preAutoCount --value-array attackType --value-array autoCancelLevel --value-array autoAttackTimes --value-array autoAttack
python tools/compare_script_state_values.py --native artifacts/koishi-auto-native/audit.txt --original artifacts/koishi-auto-original/retail-replay-state.tsv --build-report artifacts/koishi-auto-instrumentation/instrumentation-build.json --output artifacts/NEW-array-values.json
```

## 恋：前方向自动攻击队列的设定、范围触发和超时清除

`native_koishi_front_queue_20261211.json`三项清单3/3通过，游戏实现未修改。
普通VS PLAYER选魔理沙／恋，实际方向+A进入前强攻击并设定slot0，绑定原版
`Atk_HighFront_SetB`的300等待计数、120预延时、类型6、取消等级30。两个实际设定
发生于计数761、1049；第一条预延时到890归零，保持段和一次双减都由原版逐字确认，
不能把帧数直接当预延时。其后魔理沙实际走入300以内范围，937自动进入1230，
此前剩余计数254，清空队列并使autoAttackTimes[0]成为1；恋此时没有新的按键输入。

第二次将双方实际拉开，目标始终在300范围外；1467剩余计数1，1468变0、类型和
取消等级清零、回调引用成为null，次数成为2，没有进入1230攻击；再观察184更新。
slot1／2保持初始值。第二条预延时到1168归零，也有一次双减；这些计时细节记录于
报告，未臆断每次保持或双减的内部调用来源。

真实双轨1652更新录像正常菜单播放，原版6608条演员、62776个队伍值、全声明
标量和29736个数组值完全一致，冻结录制／GPU的事件及正式GPU逐更新状态一致，
原版自然回浏览器并结束渐入。观察事件与正式录像关键状态逐项配对。

控制器审计见 `native_koishi_front_queue_inspection_20261211.json`：第一份粗报告的
两次消费其实都是超时，不能当范围触发；第二份虽触发但控制策略停在initial2，
不作为最终流程验收。改为依据实际队列存在推进后通过；两个旧捕获原样保留。
本阶段123文件、41327212字节，无整套资源副本或逐帧图像。所选地面type6队列
通过不等于其他方向／槽位、射击／技能队列、受击、换人清除和完整人物已验收。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-koishi-auto --case koishi-auto --combat-frames 2400 --frames 5200
python tools/qualify_native_koishi_queue.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/koishi-auto-complete-control --recording artifacts/koishi-auto-recording --live-gpu artifacts/koishi-auto-live-gpu --native artifacts/koishi-auto-native --original artifacts/koishi-auto-original --output artifacts/NEW-koishi-front-queue.json
```

## 恋：同类型队列取消及异类型替换

`native_koishi_queue_reinput_20261211.json`两项清单2/2通过，无游戏实现修改。
计数761首次设定slot0前方向type6；再次实际方向+A，821在预延时尚未结束时
将计数、预延时、类型、取消等级清零、回调引用变null，autoAttackTimes仍0。
875重新设定type6，改为实际下+A后，929直接替换成type2，仍占slot0，计数／
预延时恢复300／120、取消等级30；持续观察183更新，slot1／2不变。

原版 `CommonAutoAttackSet`先判断非零类型与当前槽位类型是否相等：相等调用
CommonAutoAttackReset并返回，不同则写入新参数。原版Atk_HighUnder_SetB还将
autoAttackTimes[0]直接设为180，原版实际数组与原生一致。因此该字段并非通用的
单调触发次数；上一组0→1→2结论仅限前方向用例。

真实双轨1112更新录像正常菜单播放，正式GPU逐更新与诊断原生状态一致，冻结
物理输入的保存／GPU事件也一致。原版自然返回并完成渐入，4448条演员、42256个
队伍值、全声明标量及20016个数组值均匹配。重新输入的原始录像字分别0x11、
0x18，主人全程9999生命，排除受击清除。第一次控制即完成两项，无失败游戏候选。
复用前组冻结诊断包，新增91文件、18569106字节，无整套资源或逐帧图像。

`qualify_native_koishi_queue.py --reinput`复用相同完整流绑定与数组检查，旧前方向
三项报告也使用新验证器复核3/3通过；未重复运行旧原版捕获。只验收所列地面slot0
分支，其他方向、空中、其他槽位、受击和换人仍需独立证据。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-koishi-reinput --case koishi-reinput --combat-frames 1600 --frames 4400
python tools/qualify_native_koishi_queue.py --reinput --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/koishi-reinput-control --recording artifacts/koishi-reinput-recording --live-gpu artifacts/koishi-reinput-live-gpu --native artifacts/koishi-reinput-native --original artifacts/koishi-reinput-original --output artifacts/NEW-koishi-reinput-check.json
```

## 恋：轻受击仅清除所选技能队列

`native_koishi_skill_hurt_queue_20261211.json`所选分支1/1通过，无游戏实现修改。
物理前+A于761设定slot0／type6，物理下+C的SP_F_Init于821消耗200 MP，829
在slot2设定type150、计数300、预延时0、取消等级60。消耗与实际队列登记相隔
8更新，不能在同一更新要求二者同时发生。

魔理沙普通B射击造成970首次生命9999→9624、动作200，原生反馈IsDamage为1；
973清除slot2的计数、预延时、类型、取消等级、autoAttackTimes并将autoAttack[2]
置null。此时slot0仍为type6、取消等级30、剩余计数218，回调引用仍非null，
排除通用的全队列清空路径。原版的演员姿态／生命、带类型队伍值和六数组原始字
直接配对；未在原版调用IsDamage getter。清除时combo_stun为20，生命仍大于0。

1021主人恢复，之后观察181更新，技能所选字段持续清零。普通slot0继续计时到
1198自然超时，autoAttackTimes[0]才从0变1；slot1始终保持初始值。真实双轨1202
更新录像正常菜单播放，4808条演员、45676个队伍值、全声明标量及21636个数组值
完全一致。冻结保存／GPU事件及正式GPU逐更新状态一致，原版自然返回完成渐入。

`native_koishi_skill_hurt_queue_inspection_20261211.json`保留审计：首次激光重受击
原生将两组队列都清空，不能算选择性清除；普通B才隔离本分支。第一版验收器错误
要求消耗和登记同帧，已依据原版源码顺序及实际队伍值修正，原失败报告保留，未
重跑原版或改游戏来通过。旧前方向3/3、重新输入2/2均复用捕获回归通过。
不包含其他受保护技能类型、空中、换人，以及玫瑰子对象内容、释放和析构时机。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-koishi-skill-hit --case koishi-skill-hit --combat-frames 1800 --frames 4400
python tools/qualify_native_koishi_queue.py --skill-hit --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --producer artifacts/koishi-skill-light-hit-control --recording artifacts/koishi-skill-hit-recording --live-gpu artifacts/koishi-skill-hit-live-gpu --native artifacts/koishi-skill-hit-native --original artifacts/koishi-skill-hit-original --output artifacts/NEW-koishi-skill-hit-check.json
```

## 恋：玫瑰生成更新及主人受击后的组移除／弱引用

`native_koishi_rose_owner_hurt_20261211.json`两项清单2/2通过，无游戏实现修改。
同一份已验收的1202更新真实录像，增加roseF有界引用数组观察，复用原有正式GPU
捕获；新观察器的全部顶层标量及六队列数组记录也与旧诊断逐字相同。

原版SP_F_Init按0至360、步长15生成24个SPShot_F（6050／take0）。计数821的
roseF按创建顺序出现24个引用，本例计数、flag2、cancelCount和所有坐标、动作、
take/key均与原版逐更新一致。原版配对9168条子对象记录，其中3624条仍在组内。
主人970首次受击，24个对象972全部移出组、roseF对应弱引用变null，但数组长度
仍为24，之后再观察230更新。技能队列到973才清除，故两条清理路径不能互代。

源码路径为SPShot_F状态188检查owner.IsDamage，转入func1／状态179，解除父子
关系并进入状态180的ReleaseActor路径。本例的组移除与弱引用变空发生在受击后
2更新，匹配原版。没有调用原版VM方法，也没有保留跨更新强引用。

冻结诊断沿用VS2015 Update3 24210 x86／fp:strict；新增47文件、15066071字节，
无资源副本或逐帧图像。组移除／弱引用null不等于已证明Squirrel或C++析构／GC
时刻；分离后的零坐标和null字段是观察器占位，不能说游戏把对象坐标清零。
本观察不包含alpha、旋转、缩放、自然自动开花、主动开花和其他花瓣对象内容。

```powershell
tools\build_script_state_audit.cmd --value-array autoCount --value-array preAutoCount --value-array attackType --value-array autoCancelLevel --value-array autoAttackTimes --value-array autoAttack --array-member roseF --array-field count --array-field flag2 --array-field cancelCount
python tools/qualify_native_koishi_roses.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-rose-native --original artifacts/koishi-rose-original --baseline evidence/native_koishi_skill_hurt_queue_20261211.json --output artifacts/NEW-koishi-rose-check.json
```

## 恋：玫瑰队列自然超时自动开花与组移除

`native_koishi_auto_bloom_20261211.json`自然路径1/1通过，无游戏实现修改。
物理下+C于761消耗MP并生成24个6050／take0玫瑰，769登记slot2／type150、
300等待计数、预延时0、取消等级60。之后无再次技能输入，主人全程9999生命，
队列计数从1耗尽时1068进入原版SP_F_AutoBloom_Init／动作3052，所选计数等字段
清零、autoAttackTimes[2]成为1；没有经过主动开花3051。

1079的动作回调逐个调用roseF对象func[2]，进入6052／take1，然后将roseF替换成
空数组。这时24个对象仍在对象组中，继续经过take2和take3，到1202才全部移出组。
数组清空与组移除相隔123更新，之后又观察78更新；不能以父数组变空作为已经释放
对象的证据。本例与受击时保持24个null弱引用的数组形状不同，两条原版路径均保留。

真实双轨1280更新录像正常菜单播放，正式GPU逐更新与诊断原生状态一致，冻结
保存／GPU事件一致，原版自然回浏览器完成渐入。5120条演员、48640个队伍值、
全声明标量、23040个队列数组值和12480条跟踪子对象记录全部匹配，其中10584条
仍在组内。比较包含每个对象的坐标、动作／take/key、count／flag2／cancelCount。
已跟踪对象离开父数组后仍继续观察，未将离开父引用误当作对象消失。

复用前组冻结诊断包，新增91文件、25324846字节，无资源副本或逐帧图像。
验证器增加 `--auto-bloom`，旧主人受击用例复用捕获回归2/2通过。组移除仍不证明
完整析构／GC时刻，也不涵盖alpha、旋转、缩放和其他派生花瓣／闪光对象内容。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-koishi-bloom --case koishi-skill-auto --combat-frames 1600 --frames 4400
python tools/qualify_native_koishi_roses.py --auto-bloom --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-bloom-native --original artifacts/koishi-bloom-original --producer artifacts/koishi-bloom-control --recording artifacts/koishi-bloom-recording --live-gpu artifacts/koishi-bloom-live-gpu --output artifacts/NEW-koishi-bloom-check.json
```

## 恋：主动再次输入开花及子对象退出

`native_koishi_manual_bloom_20261211.json`所选地面主动路径1/1通过，无游戏实现修改。
761生成24个玫瑰、769登记type150队列；再次实际下+C于833进入SP_F_Bloom_Init／
3051，等待计数尚未耗尽，autoAttackTimes[2]保持0，没有经过自动开花3052。
只有最初消耗200 MP，第二次开花未额外扣200；原始录像记录再次输入0x48。

844的动作回调调用各玫瑰func[0]并清空roseF数组，子对象进入6050／take1，
与自动路径6052不同。前一更新子计数82，原版的30+整数计数/6得到flag2=43，
子计数归零。之后经过take2、take3，到950全部移出组，父数组清空后仍存活106
更新；再观察96更新。没有以数组清空代替对象组退出验收。

真实双轨1046更新录像正常菜单播放，4184条演员、39748个队伍值、全声明标量、
18828个队列数组值和6864条跟踪子对象记录全部匹配，其中4536条仍在组内。
冻结保存／GPU事件及正式GPU逐更新状态一致，原版自然返回后渐入完成。
验证器增加 `--manual-bloom`，自动开花1/1、受击玫瑰2/2均复用旧捕获回归通过。
本阶段新增91文件、19732161字节，无资源副本或逐帧图像。

本例只涵盖所选地面早期主动输入、对应flag2值与24个原始玫瑰的所选字段；
flag2上限、空中、搭档、alpha／缩放／旋转、派生花瓣和完整析构／GC时机另验。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-koishi-manual-bloom --case koishi-skill-manual --combat-frames 1600 --frames 4400
python tools/qualify_native_koishi_roses.py --manual-bloom --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-manual-bloom-native --original artifacts/koishi-manual-bloom-original --producer artifacts/koishi-manual-bloom-control --recording artifacts/koishi-manual-bloom-recording --live-gpu artifacts/koishi-manual-bloom-live-gpu --output artifacts/NEW-koishi-manual-bloom-check.json
```


## 录像元数据枚举的 SDK 缺口

`native_replay_enum_entry_20261211.json`记录一项独立接口修复1/1。
原版replay模块function10的EnumFile(path,array)调用
manbow.InputRecorder.EnumFile(path,null,GetReplayVersion(),array)，而本地类原先缺少
该静态方法；旧host负向运行准确报缺少EnumFile，证据保留。

注册位置47051f..470526对应原版471390。该函数只在目标为数组时枚举当前目录文件，
读取有效录像头，将basename写入filename后追加，保留已有数组项，返回null。
补入NativeReplayHost.EnumReplayHeaders并由InputRecorder静态入口委托；这与普通
录像菜单既有的manbow.EnumFile目录树接口分开，不能据此说此前菜单无法播放。
资源准备器新增replay_host源文件哈希，复用原有银行，仅替换一个脚本并保留旧版本。
新manifest为9d7a805cb9ac9b73553c1927fe38823cf8a365c24bdf549ccab39635b9883567。

组件7/7检查保留原版471390和472960的数组判断、路径拼接和追加控制流；文件遍历、
头解码、内存和VM是宿主夹具。因此原版正则引擎、坏文件解析差异不在验收范围内。
既有原版脚本实际委托本地静态入口也通过；没有用组件检查代替自然菜单验收。
独立正式构建冷进程完成标题→录像菜单→1046更新播放→返回。复用原版Present证据，
4184演员行、39748个队伍值全部匹配。没有新做像素或完整标量摘要验收。

构建保持VS2015 Update3 190024210 x86、现有浮点选项。该组含保留的失败夹具共86文件，
约1.85MB，无完整资源副本或逐帧图像。初次夹具缺少config/network是在运行游戏前修正，
并非三轮游戏修复失败。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_replay_enum_oracle.cmd
python tools/check_native_replay_enum.py --game D:/Touhou-project/Game/th155-1.21b --output artifacts/NEW-replay-enum
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-manual-bloom-recording/recorded.rep --output artifacts/NEW-enum-playback --behavior-trace --team-detail-trace
```


## 当前正式构建的 CPU 接入核查

`native_local_integration_audit_20261211.json`的两项接入核查2/2完成，不能扩展成全部本地
系统完成。CPU一项重新验证当前构建：通过真实练习菜单开启CPU（难度0）、切到难度3、
关闭CPU，3/3通过；各保留至少108更新尾窗口。开启后实际位置／动作变化，难度3的
com_level=100并进入2010／3990等动作，关闭后cpuState为空且位置固定、motion0。
3552次物理输入更新后正常返回标题，未写入战斗状态或恢复内存。

同时绑定当前资源表，公共com_function、com_boss及19名角色_com共21份字节码均与
原版有效PAK资源逐字节相同。生产安装器经CompileFile加载这些原脚本，因此在C++里
没有找到AI类不代表缺少AI。该证据仍不接受完整原版AI轨迹、全角色AI条件分支、
原版同Present或像素结果；历史六项CPU难度验收独立保留，不冒充当前完整回归。
该组16文件、2353532字节，无完整资源副本及帧图像。

```powershell
# JSON计划：page2/player2=3 soak240；difficulty=3 soak300；player2=0 soak108
python tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-cpu --case-plan artifacts/cpu-integration-current/case-plan.json --frames 6400 --timeout 180
python tools/qualify_native_cpu_integration.py --game D:/Touhou-project/Game/th155-1.21b --producer artifacts/NEW-cpu --output artifacts/NEW-cpu/qualification.json
```


## 录像保存打开失败的返回行为

`native_replay_save_open_failure_20261211.json`记录一项真实差异修复1/1。
原版568f60在fopen_s失败时经569267返回false，本地NativeReplayVM::save原先抛出
Cannot create replay file。现仅将该打开失败分支改为返回SQFalse。

原版映射函数保留Save控制流，用宿主实际CRT访问私有测试目标：父目录不存在、目标
是目录、只读文件三项均返回false，且只读标记内容保持。修复前本地三项全抛异常，
修复后与原版一致。同一个recorder失败后仍能成功保存和加载，4/4通过；真实正式
th155-input.exe链接服务也执行相同四例。零轨迹成功文件的核心Save输出逐字节相同，
元数据编码由宿主提供，因此不宣称独立原版元数据编码等价。

自动64／手动64／EOF2的原有录制回归通过。未用菜单或像素验收名义描述这些组件调用，
也未涵盖磁盘满、短写、flush失败和不支持的元数据。首轮游戏候选即通过。

```powershell
cmd /c tools\build_native_replay_save_failure_oracle.cmd
python tools/check_native_replay_save_failure.py --game D:/Touhou-project/Game/th155-1.21b --driver bin/th155-input.exe --output artifacts/NEW-save-failure
```


## 存档嵌套容器与默认项合并

`native_savedata_recursive_merge_20261211.json`记录原版54c680及54cde0打开失败路径的
组件配对。原先先解析新表再替换顶层成员，会丢掉嵌套默认项、方法、数组尾部及对象
引用。现直接读入目标表，递归复用匹配容器，仅增长数组，null和方法标签不覆盖现值。
原版通过sq_get查找已有容器；委托表成员可复用且不创建遮蔽成员，也已对齐。

5项序列覆盖短数组合并、数组增长、null保留、缺失文件与目录目标失败。嵌套方法42、
默认项21、数组／表引用均保留，正式th155-input.exe也执行同样序列并一致。
现有自动／手动录制回归，以及自然标题→录像菜单→播放→返回均通过。
只接受所列组件状态和实际流程，不将其称为同Present或像素验收。

验证工具在游戏修改前审计了LTCG调用约定（ECX/EDX加调用方清栈）、数组快照复制和
sq_get桥接。初次夹具崩溃保留且未当作游戏差异；正式有效基准才用于候选修复。
压缩坏块、截断记录、option=true资源管理器分支及空数组编码不在本项完成声明内。
空数组编码已发现新的跟进点，须单独处理。

```powershell
cmd /c tools\build_native_savedata_merge_oracle.cmd
python tools/check_native_savedata_merge.py --game D:/Touhou-project/Game/th155-1.21b --driver bin/th155-input.exe --output artifacts/NEW-savedata-merge
```


## 空数组在原版与本地之间的格式互通

`native_empty_array_codec_20261211.json`已解决上项空数组跟进点1/1。原版54cfc0写数组
长度0后不写递归正文，54c680读长度0后也直接继续下个字段。本地原先额外写／读了
一个4字节结束标签；包含3个嵌套空数组的夹具，原版168字节、本地180字节。
修复前原版无法完整读取本地结果，本地也无法读取原版，只有本地自读通过。

现C++写／读均省略空数组正文，原版与本地原始字节流全部168字节相同，双向读取、
后续字段17、嵌套空数组和空表均一致。正式th155-input.exe读入原版压缩夹具、写出的
解压流也一致。tools/replay_info.py和tests/check_native_table.py的独立解析器原先
有同样误判，已一起修正并以实际原版写出的字节流验证。不是单纯让本地自读变绿。

递归合并／打开失败5项与自动／手动录制回归均通过，编译器仍为190024210 x86。
原版原始读写函数执行，VM、内存和压缩封装为宿主；不宣称原版zlib或界面像素验收。

```powershell
cmd /c tools\build_native_savedata_merge_oracle.cmd
python tools/check_native_empty_array_codec.py --game D:/Touhou-project/Game/th155-1.21b --driver bin/th155-input.exe --output artifacts/NEW-empty-array
```


## 当前构建连续录像后的状态清理

`native_local_sequence_cleanup_20261211.json`完成3份短录像的同进程顺序检查3/3。
使用既有恋主动开花、女苑空中灵异、猯藏命中录像，分别1046／1064／972更新，
先取得当前GPU冷进程基准，再在一个正常标题／录像菜单进程连续播放。
每次完整EOF与30更新退出渐变均通过，演员和队伍轨迹与对应冷基准一致。
初次空闲及三次返回的NativeActorHost演员／挂组／绘制连接／脚本固定数全为0，
旧录像器弱引用数均为0；每次实际角色输入命令仍为原版0..6，没有重复注册。

首轮游戏已跑完但分析器对默认EOF基准的空original_result_policy取字段时报错。
修工具时要求默认模式的目标就是两轨完整长度，并继续验证EndWithFade的30更新；
没有把空策略作为忽略结束条件。失败原始日志保留，新流程完整通过。

只证明这些有限对象和三次播放，不能据此声称无长期内存／音频／VRAM问题，也没有
新增原版画面或像素验收。公共战斗维持用户已接受的收口状态，本项是本地连续使用。
本轮本地系统三项清单现3/3；见`native_local_system_stage_20261211.json`，不是全游戏
或全部本地子系统的完成率。

```powershell
# 三个cold目录须由当前同一th155-native.exe与同一资源／配置生成；详见plan中的哈希。
python tools/check_native_replay_sequence.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --replay artifacts/koishi-manual-bloom-recording/recorded.rep --baseline artifacts/local-sequence-cold-koishi --replay artifacts/jyoon-air-recording/recorded.rep --baseline artifacts/local-sequence-cold-jyoon --replay artifacts/mamizou-duel-grab-positive-recording-final/recorded.rep --baseline artifacts/local-sequence-cold-mamizou --output artifacts/NEW-local-sequence --command-registry --timeout 180
```


## 菜单设备输入接入原版计数与合并器

`native_menu_system_input_20261211.json` 收口菜单原始设备路径：此前相反方向
被简化掩码抵消，摇杆轴与 POV 也先按位合并，设备来源与原版计数仲裁不一致。
现在冷启动时运行原版 input.nut，系统设备、全局合并器及选人舞台合并器使用
已经原版组件配对的原生输入后端。无头部的历史校准掩码入口保留原适配器。
玩家设备分配仍在 session 安装后接入，避免冷标题早期缺少分配接口。

原版输入组件240次更新、35667个字精确一致；当前 GPU 组件检查342个系统
设备、171个菜单合并器和89个全局合并器样本一致，包含相反方向、轴/POV
冲突、锁定与 Release。自然选人、开战和返回3738更新，无窗口/GPU轨迹一致；
另一次冷标题经录像菜单播放普通投技录像并返回通过。上述完整流程均为原生
流程检查，不能替代原版完整流程或像素验收；物理手柄热插拔尚未验证。

初始化修复连续三次失败后先审计验证器及资源版本，定位冷启动早于战斗服务
初始化。后续 GPU 组件助手曾返回空绘制包，已先修助手再统计通过。
设备/音频本阶段1/2；音频后移，先返回狸猫第11个特殊回调。

```powershell
python tools/check_native_system_input.py --assets build/prepared-resources --driver bin/th155-native.exe --gpu --fixture profiles/default --output artifacts/NEW-system-input
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-system-vs --case grab-control --combat-frames 1100 --frames 4000
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-native.exe --gpu --fixture profiles/default --output artifacts/NEW-system-gpu --producer artifacts/NEW-system-vs
```


### 菜单输入自然流程验收补正

回到狸猫检查时，发现旧双人控制器同时按键盘/手柄确认，在原版合并器的计数
平局规则下优先键盘，第二设备仍为-128。前述3738更新的进入/返回结果仅保留
流程观察，撤回双设备已可操作的含义。游戏输入实现无需为此修改。

控制器现在在选择页面空闲时单独按一次未用于选人操作的系统手柄b5；新增
选择设备[-1,0]、实际魔理沙1802/狸猫301抓取及随后扣血断言。当前无窗口和
GPU共2778更新均通过，轨迹完全一致。精简证据仍在
`native_menu_system_input_20261211.json`，旧捕获不删除。设备/音频阶段恢复1/2。
这次核对同时审查了原始物理输入、设备来源、脚本安装顺序及探针名称；此前
符卡诊断失败没有触发任何游戏逻辑候选修改。


## 狸猫符卡 A：受击重置执行链的集成检查

`native_mamizou_spellA_reset_integration_20261211.json` 验证回调已接通：当前独立
双设备输入在5082更新自然进入符卡4000/take3，实际 event_getAttack 等于
DamageLostRaccoon。诊断脚本调用演员的公共 GetDamageReset，资源4到3、清除
回调并生成一个5996狸猫子对象。同帧再调用一次不重复扣除；10512更新返回
标题时演员和该子对象均已清空。无调用对照保持4，GPU与无窗口的前后状态
逐项一致。原版PAK中的狸猫、狸猫基础及公共受击脚本与准备资源逐字核对。

此处是主动调用公共入口的集成检查，**没有自然攻击命中或新的原版进程配对**。
没有为使测试通过改变正常游戏数值、受击框或保护逻辑。它排除了“符卡挂接
后回调不会执行/没有接入”的怀疑，不能替代第11项的自然强制伤害触发证据；
原有清单维持10/11。本次定向集成检查1/1，两个分母不能混用。

验证器早期错误也保留：使用了不存在的LiveCount探针、把演员方法误当成
根/基础类槽，以及旧控制器未单独加入手柄。最终使用真实演员方法信息、
LiveActors、独立设备输入和实际符卡状态断言；没有游戏实现候选修改。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-spellA-input --case spellA --spell-attack grab --combat-frames 8000 --frames 11000
python tools/check_native_spellA_reset.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --producer artifacts/NEW-spellA-input --output artifacts/NEW-spellA-control
python tools/check_native_spellA_reset.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --producer artifacts/NEW-spellA-input --output artifacts/NEW-spellA-reset --reset
python tools/check_native_spellA_reset.py --assets build/prepared-resources --driver bin/th155-native.exe --gpu --fixture profiles/default --producer artifacts/NEW-spellA-input --output artifacts/NEW-spellA-reset-gpu --reset
```


输入组件原版对照可独立复现；该测试只映射只读原版镜像并运行选定输入例程，
不启动游戏或恢复战斗状态。构建入口强制VS2015U3 190024210、x86、/fp:strict：

```powershell
cmd /c tools\build_native_player_input_oracle.cmd
build/native/player-input-oracle.exe D:/Touhou-project/Game/th155-1.21b/th155.exe
```


## 河童第二符卡：延迟抓取伤害的原版正对照

`native_nitori_spellB_capture_20261211.json` 记录新的物理双设备输入。狸猫对河童，
河童在选人页选择第二张符卡；通过正常攻击积累SP，宣言、发动4010，再保持
中立。4019弹体实际抓中狸猫并产生周期伤害与收尾，不写演员状态或正常数值。
当前无窗口及GPU流程5232更新完全匹配，正确归档实际保存接口返回的录像。

原版用现有只读EXE/PAK共享输入、私有配置和存档，从自然标题进入录像菜单，
完整播放3422更新并返回。571个双方状态采样、740个狸猫事件/弹体采样无差异；
坐标仍按六位有效数字比较，不声明浮点位、同一Present或像素一致。原版观察
没有注入、VM调用或进程写入。观察器保留7次瞬态读取错误，所需150个连续
抓取更新及571个六帧采样点齐全。

原版战斗计数3112..3261、原生物理更新4790..4939，共150更新中，弹体take4
计数0..149，狸猫一直为301/201受控姿态，原生IsFree始终false，受击回调未挂接。
原版脚本202先检查玩家命中位1并抓取；203每30计数同步调用抓取和强制伤害；
退出时同步调用206的收尾伤害后释放。此普通抓取样本没有可先发动狸猫符卡A
的自由窗口，不能再把它当作该窗口的候选正例；任意改换目标/取消路径仍未排除。
定向验证1/1，不代表河童全部行为完成；狸猫回调清单继续10/11。

两处验证器补正不涉及游戏实现：新录像元数据的期望对手应为nitori；
原版SpellShot_B_Hit208也是4019/take3，但属于没有hitResult/cancelCount的自由
特效，不能把它误当作真正弹体。弹体配对保留take/count/hit/cancel四项字段。
未修改正常游戏代码或资源。本阶段新增70个证据文件，约24.1MiB，完整资源副本0。

```powershell
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --output artifacts/NEW-nitori-capture --case nitori-capture --combat-frames 7000 --frames 10500 --save-frame 5100
python tools/check_native_mamizou_duel.py --assets build/prepared-resources --driver bin/th155-native.exe --gpu --fixture profiles/default --output artifacts/NEW-nitori-capture-gpu --producer artifacts/NEW-nitori-capture
# 原版只读挂载、启动命令及冻结观察脚本：artifacts/mamizou-nitori-capture-original/plan.json、run.sh、frozen-tools/
python tools/qualify_retail_mamizou_spellA.py --case nitori-capture --original artifacts/mamizou-nitori-capture-original/reference --producer artifacts/mamizou-nitori-capture-recording --recording artifacts/mamizou-nitori-capture-recording --gpu artifacts/mamizou-nitori-capture-gpu --output artifacts/NEW-nitori-pair.json
```

## 狸猫符卡 A：现有录像筛选

`native_mamizou_spellA_corpus_screen_20261211.json` 记录1000份录像逐项哈希校验，
其中762份为当前1551210、238份为旧1551191。当前版本111个狸猫主角色槽中，
选第一张符卡的录像11份，逐份冷启动自然标题/录像菜单播放并返回，完成11/11。
只有3份实际发动该符卡，共6次；没有发现来源于该符卡挂接的资源扣除候选。
输入B+C边沿只用于筛选，不替代真实motion/回调状态观察。

这里使用现有 `--original-terminal` 的原版终止源契约处理比赛结束后的未消费
尾帧；首例严格EOF失败证据仍保留。它不代表这11份逐一新跑过原版，更不代表
人物完整验收。旧版录像没有强塞进1.21b。新增探针观察master（含退场状态），
不持有演员强引用，不改演员结果。狸猫自然受击路径仍为10/11（90.9%）。

```powershell
python tools/select_native_spellA_replays.py --corpus artifacts/replay-corpus --output artifacts/NEW-spellA-screen.json
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay PATH.rep --mamizou-trace --original-terminal --output artifacts/NEW-spellA-scout
```

## 狸猫符卡 A：实际符卡连携与换人清理

`native_mamizou_spellA_tag_cleanup_20261211.json` 保存定向检查1/1。从第二份人类
录像的真实命中窗口派生物理输入：元数据、对手轨道、己方8390前的输入不变，
8390..8401为前方向+换人，之后己方中立。派生录像不是未修改的人类录像。
战斗8383时回调挂接且Cancel_Check(200)允许；8393退场至3910时回调已清；
8404副角色符卡计数到2；8741狸猫返回后实际受伤，资源保持4、回调未挂接。
无窗口/GPU均20949更新完成并返回，1061行稀疏轨迹逐字相同。

原版 `mamizou_init.nut` 初始化器把change_reset绑定至直接子闭包3（展开函数5），
其内容为event_getAttack=null；公共Team_Change_Common在PC164/165调用该钩子。
原版与准备脚本逐字相同。此处没有新增原版动态配对、同一Present或像素比较。

验证器修正单独记录：初次中立换人输入缺少前方向，未发动连携；修正的是输入。
旧摘要spell_chain_samples统计的是退场后仍挂回调的样本，不是连携次数，已改名
retained_callback_while_inactive_samples，并增加退场记录。冻结发射器和TSV逐字
核对后只重算摘要，旧证据没有覆盖。另一个未攒够SP的控制器试验保留为失败记录，
实验控制器已撤回。此阶段没有游戏实现候选修改，不触发三轮游戏修复失败计数。

## 用户要求的网络检索：符卡发动与版本差异

`native_mamizou_spellA_web_research_20261211.json` 保存来源链接与结论边界。
原版TFCS卡表确认Spell_A是变化「分福热汤风吕」，选项0、SP1000。普通发动为
狸猫主角色选择此卡，攒够SP后B+C宣言，松开再B+C发动；现有6次实际发动已见证。
当前欠缺的是挂接DamageLostRaccoon期间自然受击的分支，普通发动不等于它通过。

[1.21更新记录](https://steamdb.info/patchnotes/11753922/) 明确记载暗转后至攻击
发生缩短5F并无敌化，同时修复攻势憑依后残留受击消耗手下状态。只读本地history.txt
的ver1.21 230721段一致；1.21b条目只改心的特效。旧版攻略不能直接套用。
[开发者beta说明镜像](https://thbwiki.cc/附带文档:东方凭依华/history_beta) 还说明
目标是提高预置迎击的可靠性，刻意没有做成按键瞬间就无敌。

未找到可信的当前版本特殊回调自然触发配方。结合PAT保护区和换人钩子，遗留回调
是值得审计的假说；现有材料仍不能证明全路径不可达，不能据此改成11/11。

```powershell
python tools/audit_native_mamizou_spellA_version.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --output artifacts/NEW-spellA-version-audit.json
python tools/check_native_spellA_reset.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --producer artifacts/mamizou-spellA-independent-join --cancel-probe --output artifacts/NEW-spellA-cancel
```

## 狸猫符卡 A：锤子抓取附近的缓冲输入

`native_mamizou_spellA_hammer_buffer_20261211.json` 保存有界输入实验7/7。
工具 `derive_native_replay_commands.py` 只修改明确时间段的录像按键字，压缩元数据
逐字保留，对手输入与轨道长度不变，并保存派生标记、哈希及生成器。
原版已配对的普通锤子录像作为输入来源；当前版本基线重新播放通过。

4660..4667提前宣言成功进入3990；4880..4887发动的正对照确实进入4000、挂接
回调，手下保持4。5056/5058/5060/5061/5062/5064六个发动起点均未进入符卡，
5062实际进入304抓取。该有限缓冲方案未提供自然回调触发。提前宣言也改变了
交互，5011已出现213受伤动作，因此不能把这些派生轨迹当作原版普通对照轨迹。
4990宣言失败和4750宣言改变走位导致预期抓取落空的准备实验另行保留。

全部通过自然标题/录像/战斗/返回路径运行，没有恢复战斗快照或改正常数值；
尚未逐例新跑原版、没有同一Present或像素配对，没有游戏实现候选修改。
该7/7仅为输入清单执行完成，狸猫自然受击路径仍10/11。用户要求的最新强制
回调检查另见 `native_mamizou_spellA_forced_confirmation_20261211.json`：自然
挂接后诊断调用GetDamageReset，4到3、生成一个子对象、重复不扣、标题清理通过。

```powershell
python tools/derive_native_replay_commands.py --source artifacts/sinmyoumaru-climax-recording/recorded.rep --output artifacts/NEW-hammer-buffer-input --side 0 --pulse 4660:4668:96 --pulse 5060:5068:96
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/NEW-hammer-buffer-input/derived.rep --mamizou-trace --original-terminal --output artifacts/NEW-hammer-buffer-run
```

## 当前音频：自然切换、重复使用及静音设备检查

`native_audio_lifecycle_20261211.json` 保存有限音频清单4/4：三份不同角色录像的
自然BGM/SE切换、同一份录像重复三次后的回收、原始单声道/立体声音效的静音
DirectSound播放、音乐循环/暂停恢复/后台渐隐的静音设备组件。设备/音频有限阶段
现为2/2，依据 `native_device_audio_stage_20261211.json`，不代表全游戏完成。

自然流程使用当前生产EXE和资源，从冷启动标题进入录像菜单，在同进程完整播放
三次并返回。两组均保持与当前冷启动基准的演员/团队轨迹相同；菜单音乐501、
战斗音乐105、返回501。七个音乐实例已被观察，四个菜单空闲点均只存活当前
音乐实例，观察器仅保留弱引用。同角色组三次返回后VM存活播放器均388；不同
角色组的373/374/388不能直接当作泄漏，因为角色音效集合不同。窗口报告里的
players/pcm_bytes是累计加载计数，也不能作存活对象数量使用。

实际声卡探针另行运行，始终静音：原版单/双声道PCM均成功创建并播放；音乐
暂停期间补充计数不变、恢复后增加，循环与释放后的后台渐隐完成。组件检查
不替代上述自然流程；没有新增原版动态配对、混音PCM或采样时钟一致的声明。
当前原版sound.nut与实际准备执行的audio-sound.bin逐字相同。

本轮修复的是构建入口：旧编译器检查错误依赖已经退休的native/archive_path.cpp。
现只编译独立架构/版本探针，仍强制190024210/x86，并核对PE Rich编译器及链接器
24210记录；增加/fp:strict。两个声卡探针与只读原版的指纹检查均通过，普通游戏
音频代码和生产EXE未修改。只读原版SHA校验已在检查器内直接完成，普通构建
不再依赖历史逆向工具模块。

本轮运行证据68文件约11.1MiB，无整套资源副本、逐帧图像或PCM输出录音。
实际手柄热插拔、所有设备组合、长时间浸泡及原版混音相位仍未证明。

```powershell
cmd /c tools\build_native_audio_test.cmd
cmd /c tools\build_native_music_test.cmd
build/native/music-device-test.exe
python tools/check_v140.py D:/Touhou-project/Game/th155-1.21b/th155.exe --original
# 自然三录像流程沿用 tools/check_native_replay_sequence.py，增加 --audio-trace；
# 本轮精确命令保存在 artifacts/audio-lifecycle-current/command.json 和两个流程report.json。
python tools/qualify_native_audio_lifecycle.py --mixed artifacts/audio-lifecycle-current/sequence --repeated artifacts/audio-lifecycle-current/repeated-roster --devices artifacts/native-audio-current-devices --output artifacts/NEW-audio-qualification.json
```

## 布都灵异技：九枚碎盘后的实际玩家命中

本项两步验收：实际命中并完成重建版/GPU对照，再完成原版同录像运行配对。
现已2/2通过，完整配对见 `native_futo_occult_hit_original_20261211.json`。原版
自然播放5390更新并返回，2024个人物采样、139个球采样和全部19个特殊停顿更新
零差异，所比较的浮点字段按binary32恢复后相同。原版命令观察2508/2509攻击
动作，后续2507淡出没有纳入这次对象配对；不能把它算作整个布都已完成。
重建版证据见 `native_futo_occult_hit_native_20261211.json`，原始条件字节核对见
`native_futo_occult_hit_source_20261211.json`。两轨输入均明确标记为派生录像：
目标3000..5189向右、5190后中立；布都3788..5173不再出盘，后续正常发动。
九枚碎盘由实际盘子碰撞累积，未写演员计数、伤害或命中结果。持续按后方向
只会形成防御，普通命中正对照必须松开方向。

5210球已记录玩家命中位1且flag1为true；5211原始回调使震屏幅度10、球停顿19，
flag1清为null。随后停顿逐项19到1；同一球后续命中位仍为1而不重复执行该分支。
该回调创建640/EF_SpeedLine，参数表count30、priority520；count30不是球的计数。
262行球状态在无窗口/GPU逐字相同，完整四演员轨迹也与不装观察器的对照逐字
相同。GPU无缺失绘制通道，但没有同一Present或像素一致声明。

观察器审计已保存：okltBall是整数；相同PAT编号还可能是烟雾，不能据此认球。
现在在原始SetShot所用的Actor2D.CreateActor2D返回时识别parameter.init，原参数、
调用顺序和返回值不变，只保存弱引用。安装须等真实ActorDefinition加载完成，
启动时的manager还是占位类型。原版读取端先后修复camera槽地址类型和flag1=null
的处理；完整返回不等于关键字段采集齐全。失败捕获保留，没有为此修改游戏实现。
本阶段包含失败审计共31个目录、442文件约74.8MiB；无整套资源副本、逐帧截图。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/futo-occult-hit-nine-stable-input/derived.rep --futo-trace --behavior-trace --original-terminal --output artifacts/NEW-futo-hit
# GPU用 bin/th155-native.exe --gpu；无观察器对照去掉 --futo-trace。
# 原版隔离启动、只读挂载和冻结观察器保存在 artifacts/futo-occult-hit-original-null-fixed/。
python tools/qualify_native_futo_occult_hit.py --native artifacts/futo-occult-hit-nine-stable-native --gpu artifacts/futo-occult-hit-nine-stable-gpu --control artifacts/futo-occult-hit-nine-unobserved --original artifacts/futo-occult-hit-original-null-fixed/reference --replay artifacts/futo-occult-hit-nine-stable-input/derived.rep --output artifacts/NEW-futo-hit-pair.json
```

## 单轨道录像：缺失槽位不应中断播放

`native_replay_missing_slot_20261211.json` 记录本项2/2通过。拥有合法头部和一条
输入轨道的文件被原版接受，完整播放972更新并返回菜单；它不应被笼统归为
必须拒绝的损坏录像。重建版此前同一文件在进入对战时请求BeginPlay(1)，因
vector.at越界而中断。原版569560以无符号槽位与轨道数比较，缺失槽位直接返回。
现在begin_play采用同一处理；有效槽位的计数、输入更新及文件解码不变。

修复使用VS2015U3 190024210/x86重编译，保留/fp:strict及既有EPA例外。普通双轨、
单轨、截断主体、仅含头部四例在无窗口和GPU均完成预期流程，逐状态一致。
单轨有324个人物采样与原版配对，生命/SP/动作/take相同，坐标恢复为binary32后
相同。另有独立映射原版569560的9例缺槽位检查，未挂钩、未调用文件解析或输入
回调；该组件不能替代自然播放验收。完整源构建报告冻结于本轮证据目录。

本次只新增一条启动时的槽位检查，不改正常每帧路径。没有扩大为所有损坏格式、
原版混音、同一Present或像素一致验收。原版观察器--allow-single-track仅放宽
试验的输入清单前置条件；没有改变游戏的加载或执行结果。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_replay_slot_oracle.cmd
build/native/replay-slot-oracle.exe D:/Touhou-project/Game/th155-1.21b/th155.exe
python tools/check_native_replay_boundary.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/local-sequence-cold-mamizou/assets/replay/phase1.rep --physical artifacts/audio-lifecycle-current/cold-mamizou/physical.bin --output artifacts/NEW-replay-boundary
# GPU用 bin/th155-native.exe --gpu；原版启动方案在 artifacts/replay-one-track-original/。
python tools/qualify_native_replay_boundary.py --native artifacts/replay-boundary-fixed --gpu artifacts/replay-boundary-fixed-gpu --original artifacts/replay-one-track-original/reference --oracle artifacts/replay-boundary-fixed/oracle.stdout --before artifacts/replay-boundary-current --output artifacts/NEW-replay-boundary-result.json
```


## 录像相邻接口：先核实原版槽位契约

`native_replay_slot_contract_20261211.json` 记录三项审查3/3：BeginPlay已有缺槽位
无操作修复；原版BeginRecord569590也有槽位范围检查；IsFinished绑定471850则
直接访问有效轨道，并以无符号cursor>=length判断结束，没有缺槽位保护。不能
据此猜测零轨道文件应当返回true/false，也不增加无依据的生产防御分支。

现有映射原版组件扩展为9项BeginPlay缺槽位、9项BeginRecord缺槽位及16项有效
轨道结束比较，全部通过。不执行越界IsFinished，不挂钩、不启动游戏；这不能
代替自然流程。原版录制轨道在SetDevice阶段建条目，当前适配层在Begin阶段建
条目，完整构造/设备等价尚未由本组件证明。生产EXE与资源均未变化。

```powershell
cmd /c tools\build_native_replay_slot_oracle.cmd
build/native/replay-slot-oracle.exe D:/Touhou-project/Game/th155-1.21b/th155.exe
```


## 当前版女苑：单更新换人输入后的延长观察

`native_jyoon_b3_tap_current_20261211.json` 两步验收2/2：当前生产版、GPU以及
不装女苑观察器的对照均自然播放1454更新并返回；原版同输入也完整播放并返回。
486个人物采样、243个女苑主人状态和243个紫苑引用对象状态零差异，坐标恢复为
binary32后相同。原版243个预定周期采样无缺口；读取期间的五次临时类型/实例
错误保留在报告中，没有把这些失败当成游戏差异或省略不报。

输入明确标记为派生：仅把原有录像P1第818个输入字改为B3(128)，后续819..823
仍保留A+B，其他所有输入及压缩元数据不变。原生计数821换为搭档，女苑3910、
紫苑5009；当前原版配对的是采样时刻，精确821首次转移仍引用历史完整配对。
不同于原来848更新持续B3用例，这次延长观察至1454并包含单更新按键；不应
由此声称全部按键组合、全部紫苑发射物或整个人物完成。

旧检查记录仍标B3待配对，但同日后续已有 `native_jyoon_b3_priority_20261211.json`
及完整证据。已验证其引用哈希并纠正旧pending标记；历史失败控制报告保留。
新增 --jyoon-trace 和原版 --observe-jyoon 都只读实际主人/子对象，无状态替换，
不装观察器的完整四演员和队伍轨迹与装观察器时逐字相同。游戏源码、EXE与资源
未改，因此无需重复全源编译。构建组合仍是5252850对应的原编译器x86生产版。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture artifacts/jyoon-occult-fixture/profile --replay artifacts/jyoon-b3-input/derived.rep --jyoon-trace --behavior-trace --team-trace --original-terminal --output artifacts/NEW-jyoon-b3-tap
# GPU用bin/th155-native.exe并加--gpu；对照去掉--jyoon-trace。
# 原版只读挂载与冻结工具：artifacts/jyoon-b3-tap-original/plan.json、run.sh。
python tools/qualify_native_jyoon_tap.py --native artifacts/jyoon-b3-current --gpu artifacts/jyoon-b3-current-gpu --control artifacts/jyoon-b3-unobserved --original artifacts/jyoon-b3-tap-original/reference --replay artifacts/jyoon-b3-input/derived.rep --output artifacts/NEW-jyoon-b3-pair.json
```


## 华扇灵异弹返回途中：主人实际受击后的回收

`native_kasen_return_owner_hit_20261211.json` 两步2/2通过。当前生产无窗口/GPU及
未安装华扇观察器的对照均自然播放1046更新并返回，完整四演员和队伍轨迹逐字
相同。原版同一输入也自然返回；392个人物采样、27个弹体采样及196次存在状态
对照无差异，所比较坐标恢复为binary32后相同。

仅改录像输入：华扇876..883提前松开A+B；魔理沙原854..859激光输入延后8更新
至862..867。原压缩元数据不变，没有演员、计数、生命、伤害、命中或结果写入。
第886更新弹体take2开始返回，891转take3，892主人实际受击降至9812，893回收。
原版866..893全部28个实际弹体生命周期/回收边界更新均采到，未用异步轮询漏帧
推测回收时刻。原始脚本return闭包113先查owner.IsDamage，再调func[0]/闭包105
回收；本例flag3为空，不计作已捕获目标的解锁分支。

第一份提前松键输入仍在884以出射take1受击，未满足目标，保留为未接受试验。
原因是主人至少保持20更新后才进入返回；延后激光后实际进入返回并受击。
原版轮询另漏采开场28，初版检查器因此拒绝。审计确认差异不是游戏行为，保留
失败检查器和JSON，并改为要求完整实际弹体生命周期的每个更新，同时继续公开
开场缺口和五次临时读取失败。没有声称全开场逐更新或全字段等价。

华扇路线有限清单现4/4，见 `native_kasen_occult_route_coverage_20261211.json`；
捕获中被强制伤害的释放仍未执行，普通弹幕因2501全程无受击框不能作为其方案。
游戏实现、EXE和资源没有修改，新增只读 --kasen-trace；原版对象读取增加明确的
flag3_nonnull，不把存在引用等同于完成捕获。没有新增整套资源或逐帧图像。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/kasen-return-hit-delayed-input/derived.rep --kasen-trace --behavior-trace --team-trace --original-terminal --output artifacts/NEW-kasen-return
# GPU用bin/th155-native.exe并加--gpu；对照去掉--kasen-trace。
# 原版只读挂载与冻结观察器保存在artifacts/kasen-return-delayed-original/。
python tools/qualify_native_kasen_return_hit.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/kasen-return-hit-delayed-native --gpu artifacts/kasen-return-hit-delayed-gpu --control artifacts/kasen-return-hit-delayed-control --original artifacts/kasen-return-delayed-original/reference --replay artifacts/kasen-return-hit-delayed-input/derived.rep --output artifacts/NEW-kasen-return-pair.json
```


## 本地接口限制：先核对实际调用参数

`native_local_guard_arguments_20261211.json` 两项静态审查2/2：491份唯一准备脚本
中，StopBGM唯一直接FadeBackground调用明确传float1.0；两个EnumFile直接调用
的第二参数明确为null。当前两个限制没有被这些调用触发，不为猜测的参数重写
游戏实现。此清单不排除动态拼接名称或别名，也不等于这些调用全部经过运行验收。

```powershell
python tools/audit_native_local_guards.py --assets build/prepared-resources --output artifacts/NEW-local-guard-arguments.json
```


## 当前练习宏：原生录制文件由原版自然加载

`native_practice_macro_original_interop_20261211.json` 两步验收2/2：当前无窗口
生产版以真实键盘和原始练习菜单录制、保存、播放、结束标记循环及停止，五步
5/5通过；原版冷启动后以实际菜单进入练习，加载这份相同字节的211更新宏，
观察416个实际录制轨道游标采样，完成两次游标回绕后停止并返回练习菜单。
输入共46个非零字，末字16384是正常结束提示；原版使用后文件哈希不变。
这只接受原生文件被原版读取，不是双向全部格式或所有角色宏的声明。

旧check_native_practice_macro.py每次overlay整套资源，现在复用共享Lease，
不再导入旧整套bank生成器。只归档录出的一个宏；已有同名私有文件会备份并在
finally逐字恢复，另以真实录制覆盖现有自有哨兵文件后验证恢复，两个自然录制
产生的宏字节也相同。其它宏槽位不扫描、不覆盖，已恢复两个私有工作区的输入。

原版导航前三次失败均保留，记录于navigation-audit.json，没有据此修改游戏：
初版标题就绪条件不足；其次在对战渐隐期间发送暂停；之后错误要求栈深度1。
只读诊断确认原版保留父场景，vs栈深度3；改为等待真实UpdateMain/active以及
渐隐清除和解暂停后，正常加载、两次循环、停止全部完成。游戏候选修改0次，
原版无VM调用、无进程内存写入或注入。当前EXE、资源及普通数值均未变化。

此项不包含全部九个宏槽位、新增GPU/像素验收或原版人物轨迹逐字段配对。
宏导航过程只读取原版内存，配置、存档与宏输入均在隔离副本中。

```powershell
python tools/check_native_practice_macro.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --play --output artifacts/NEW-practice-macro
# 原版运行入口与冻结读取工具：artifacts/practice-macro-current-original-loop/plan.json、run.sh。
python tools/qualify_native_practice_macro_interop.py --native artifacts/practice-macro-current-shared --preservation artifacts/practice-macro-existing-preservation --original artifacts/practice-macro-current-original-loop --output artifacts/NEW-practice-macro-interop.json
```


## 练习宏反向：原版录制文件由当前原生菜单读取

`native_practice_macro_bidirectional_20261211.json` 两个文件方向2/2，范围仍限定
Marisa/Reimu的一个槽位和本次移动/攻击输入。沿用已通过的原生211更新文件被
原版读取证据，本次另由原版以实际Right/Z/中立/Escape操作录出52更新、19个
非零输入的版本0文件。原版自己完成两次游标回绕并停止，97个播放游标采样均
有效。时长来自实际记录，不将墙钟按键时长当作精确帧数。

当前生产版从冷启动经练习菜单直接加载这份原始文件，没有重新录制或写回。
52个字和元数据不变；两个播放检查点的游标/总长/非零消费数均[26,52,13]，
期间BeginPlay从1到3，确认实际完成两次结束标记循环；最终停止回练习菜单。
消费数独立按原版文件前26字复算。正常211更新录制模式也回归，通过且输出
宏文件与上一轮相同，新增参数未改变原有输入序列或正常运行。

check_native_practice_macro.py增加--source-macro，仅在该模式复制指定自有
输入到私有目标，加载/循环/停止后恢复旧文件；仍复用共享Lease。原版观察器
增加--record，实际让原版完成录制和保存，随后读取实际轨道长度验证播放，
未调用VM、写内存或恢复演员状态。两个私有宏路径已恢复，未动原版游戏目录。
游戏源码、生产EXE、编译器和资源组合均未变化。

此项不接受其它八槽、任意损坏元数据、全部设备组合或原版/原生人物轨迹配对；
它补足当前选定文件样本的双向自然UI使用，不是整个练习系统已完全验收。

```powershell
python tools/check_native_practice_macro.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --source-macro artifacts/practice-macro-retail-record/reference/recorded.mcr --output artifacts/NEW-retail-macro-native
# 原版录制入口及只读挂载：artifacts/practice-macro-retail-record/plan.json、run.sh。
python tools/qualify_native_practice_macro_reverse.py --original artifacts/practice-macro-retail-record --native artifacts/practice-macro-retail-to-native --regression artifacts/practice-macro-source-mode-regression --output artifacts/NEW-macro-reverse-pair.json
```


## 恋恋正向自动队列：普通换人保留、冻结与恢复

`native_koishi_partner_queue_20261211.json` 两步验收2/2。Ground slot0/type6在
761更新建立；821普通换人使恋恋进入3910，队列仍在，autoCount/preAutoCount
固定300/69。821..1182共362更新的六组三元数组全程不变，1183换回时保留，
随后恢复递减，1551超时清除并使autoAttackTimes[0]增为1。原版自然播放1652
更新并返回，整段362更新及换出/换回/超时的前后边界全部采到且相同。

3302条当前角色状态、1651组队列及29718个数组值配对无差异，坐标按binary32
恢复比较。无窗口和GPU的完整四演员/队伍/队列逐字相同，未安装恋恋观察器的
对照也有相同完整演员和队伍轨迹。原版初始count0没有既有actor trace对应，
两条未消费输入的演员状态不计入配对；另漏采非关键开场185，均保留在报告。
初始化检查器曾误索引count0而报错，原文件和审计保留，没有为此改游戏实现。

输入为明确标记的派生录像：去掉目标890..1009靠近输入，恋恋818后中立，仅在
818..823与1180..1185按B3换出及换回。原始压缩元数据不变，没有演员、计时器、
资源或结果写入。原版koishi_init的change_reset为空，与实际保留结果一致；
冻结/恢复时机以本次真实运行配对为依据，不能仅凭空回调推断其它队列也相同。

新增--koishi-trace与原版--observe-koishi只读六组实际数组和主从状态。autoAttack
只比较条目存在，不比较不透明闭包身份。其它方向、slot1/2、空中及进攻换人
仍须独立证据；此项不是完整恋恋还原或全场像素验收。生产源码、EXE和资源
未变化，没有新增整套资源bank或逐帧图像。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-partner-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-partner
# GPU用bin/th155-native.exe并加--gpu；对照去掉--koishi-trace。
# 原版只读挂载、派生输入哈希及冻结观察器：artifacts/koishi-partner-original/。
python tools/qualify_native_koishi_partner_queue.py --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-partner-native --gpu artifacts/koishi-partner-gpu --control artifacts/koishi-partner-unobserved --original artifacts/koishi-partner-original --replay artifacts/koishi-partner-input/derived.rep --output artifacts/NEW-koishi-partner-pair.json
```


## 原版Print Screen截图热键接入

`native_screenshot_20261211.json` 两步2/2。旧窗口主循环没有VK_SNAPSHOT或PNG
导出操作，boot适配层也未建立原版ss输出目录。原版EXE40e223..40e2f9在Present
之后读取GetAsyncKeyState(0x2c)高位，按下计数1时才截图、松开归零；每次从
ss/00001.png查找至99999，选第一个未占编号。原版隔离运行真实按住Print键两次，
占用1/3后仅生成2/4，长按期间不连发，旧占位文件逐字保留，格式1280x720 RGB PNG。

当前窗口入口采用相同全局按键和边沿、目录/编号规则；编码直接使用已有zlib
生成RGB PNG，不依赖Python或外部程序。源帧取实际渲染frame，原RGBA诊断导出
接口不变。物理输入测试以DIK_SYSRQ0xb7走相同边沿/命名/导出路径；稀疏绘制时
截图更新强制绘制，避免导出上一个采样帧。纯render-packet工具不创建ss目录。

21更新长按及松开重按在当前生产GPU程序中仅生成2/4，保留1/3内容，最后PNG与
同一当前原生帧的RGB全部相同。原版/重建版只比较格式、尺寸和操作，不声称两边
场景像素相同。组件覆盖无目录/非目录、最后99999编号和全满；全满只模拟100000
次属性读取，不创建十万文件。原版错误标题和两条提示的CP932字节也逐字核对。
原生模态错误UI和原版启动目录创建失败弹窗仍未验收，不能把组件当全UI验收。

以190024210/x86完整重建165单元，保持/fp:strict及既有EPA例外。当前1652更新
恋恋换人录像GPU回归的四演员、队伍、队列与旧原版配对基准逐字一致，无缺失绘制。
新EXE哈希来自本次构建，历史报告仍保留旧哈希。本轮原版只读，两个私有ss测试
目录只移除本次已归档且哈希确认的四个输出，无整套资源副本或逐帧捕获。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_screenshot_test.cmd
# 组件需要一个新的自有空目录，写两个占位小文件。
build/native/screenshot-test.exe artifacts/NEW-snapshot-component
python tools/check_native_screenshot.py --assets build/prepared-resources --driver bin/th155-native.exe --output artifacts/NEW-snapshot
# 原版Print键实际运行及冻结只读工具：artifacts/snapshot-original/plan.json、run.sh。
python tools/qualify_native_screenshot.py --game D:/Touhou-project/Game/th155-1.21b --native artifacts/snapshot-native-qualified --original artifacts/snapshot-original --component artifacts/snapshot-path-final --regression artifacts/snapshot-regression-koishi --output artifacts/NEW-snapshot-qualification.json
```

## 启动必需目录错误流程

`native_boot_directories_20261211.json` 阶段2/2：原版base脚本依次检查ss/replay/macro，
缺失则建立、重查属性，失败则调用libact.MessageBox、ExitGame并关闭主窗口。
当前窗口入口补齐三个目录和同名文件失败处理，复用截图目录的属性检查；纯render-packet
诊断仍不创建运行目录。原版se_libact.dll的10018dec调用参数确认空标题和MB_OK，
提示字节来自有效PAK的base脚本。已有ss失败不再写stderr/退出3，而是与原版一样
弹窗确认后退出0；replay/macro失败在加载UI资源前同样处理。

原版/当前EXE实际运行三例同名文件冲突，配对空标题、提示、控件和退出码，未注入
或写游戏内存。验证工具仅在隔离Wine前缀中运行；它会确认一个OS模态框，不能在
用户桌面上盲目运行。原版/当前测试处于同一ACP1252环境，原始CP932字节仍逐字核实；
这不是日文Windows布局或弹窗像素验收。自然创建三个缺失目录、正常启动一更新及
450更新截图回归另列证据；一次启动更新不能代替完整菜单流程。

最初工具超时的根因尚未完全确定，未将它计作游戏候选修改失败。工具审计发现空标题
搜索不能依赖非空标题正则、超时前的输出应直接落盘；中间审计因未安装xwininfo失败，
已改用已有xdotool。最终验收使用成功捕获的三例原版和三例当前真实弹窗，不用超时猜测。
只有一轮游戏候选修复；未触发三轮失败阈值。旧失败日志保留，不重复展开全录像回归。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_dialog_query.cmd
python tools/check_native_boot_directories.py --assets build/prepared-resources --driver bin/th155-native.exe --output artifacts/NEW-boot-directories
# 原版及当前三例隔离运行入口/冻结工具见artifacts/boot-directory-reference和boot-directory-native。
python tools/qualify_native_boot_directories.py --game D:/Touhou-project/Game/th155-1.21b --original artifacts/boot-directory-reference --native artifacts/boot-directory-native --positive artifacts/boot-directory-positive-restored --snapshot artifacts/boot-directory-screenshot-regression --output artifacts/NEW-boot-directories-pair.json
```

## 恋恋空中队列跨普通换人

`native_koishi_air_partner_queue_20261211.json` 2/2。从已配对地面输入仅修改P1：
730..735上方向4，换出B3从818..823提前到809..814；原有758..763前A、1180..1185
换回保留，元数据、P0输入、人物状态和结果不改。第一份探路输入虽空中登记，
但到换出时已回中心，未当作空中换人通过；最终要求实际y和搭档空中换人动作。

当前生产无窗口、GPU和去队列观察器对照全流程一致。原版自然标题/录像菜单进入，
完整1652更新返回；761登记1234，812换出时y312.224915、搭档3942，812..1182
全部371更新冻结300/68，1183换回后恢复，1250队列在剩余计时大于0时执行地面1230。
原版koishi.nut的空中登记回调实际包含地面/空中两种自动入口；本例只证明落地分支。
3304条当前角色、1652组队列及29736个数组值配对，全1..1652更新均采到；count0
两个人物样本不在既有行为日志范围，未强行配对。原版7次初始化读取竞争保留。

共享队列资格检查器新增--air断言，旧地面362更新/超时1551证据复算仍通过；这项
只改验证工具，没有游戏候选修复，未触发三轮失败阈值。进攻换人、保持空中时自动
发动和其它槽位仍不由此完成；不作同Present或像素结论，不新增资源bank。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-air-tag-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-air-tag
# GPU改为bin/th155-native.exe并加--gpu；对照去掉--koishi-trace。
python tools/qualify_native_koishi_partner_queue.py --air --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-air-tag-native --gpu artifacts/koishi-air-tag-gpu --control artifacts/koishi-air-tag-control --original artifacts/koishi-air-tag-original --replay artifacts/koishi-air-tag-input/derived.rep --output artifacts/NEW-koishi-air-tag-pair.json
```

## 恋恋换回后再次上升的空中自动回调

`native_koishi_air_auto_queue_20261211.json` 2/2。在上一派生录像仅增加P1
1208..1213上方向4，不写角色/资源/计时器。原版与当前同在1250预延迟归零，
1250..1274队列保持，1275以1231在y320.874817发动；前一更新autoCount仍276，
故此处是等待范围后自动发动的空中回调，不是300计时耗尽或上一例的地面1230。
371更新待机和25更新范围等待全部采到，原版1..1652无漏采，3304条当前角色和
29736数组值无差异。count0两个人物仍不强行配对；5次初始化读取竞争已披露。

当前无窗口/GPU/去队列观察器对照一致，旧地面回调资格复算通过。新增--air-auto
明确要求空中动作与位置，并用旧地面记录验证不能冒充本分支；该反例最初暴露
检查器对不存在等待区间的StopIteration，已改明确拒绝。没有游戏修复候选，
没有重编译或新增资源bank，也没有原版/当前同Present或像素比较。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-air-auto-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-air-auto
python tools/qualify_native_koishi_partner_queue.py --air --air-auto --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-air-auto-native --gpu artifacts/koishi-air-auto-gpu --control artifacts/koishi-air-auto-control --original artifacts/koishi-air-auto-original --replay artifacts/koishi-air-auto-input/derived.rep --output artifacts/NEW-koishi-air-auto-pair.json
```

## 恋恋命中确认后的地面进攻换出

`native_koishi_offensive_partner_queue_20261211.json` 2/2。在空中登记slot0队列后，
让P0实际右移接近，不写坐标。P1取消809普通换人，在830..835按A16、845..850按
前方向D129，保留1180..1185普通换回。元数据/随机种子不变；两侧输入变更分别
保存派生记录。839地面1000命中，848主人3918/搭档灵梦3913构成真实进攻换人，
队列848..1182全部335更新冻结300/36，1183换回，1218自动1230。

原版和当前3300条当前角色、29700队列值、62700个十九项队伍资源/停顿/连段/符卡
状态值及3945个当前恋恋centerStop/hitResult/flagState配对零差异，保留实际SQ类型。
OP在849从1000减至996，之后泄漏至0及换回停顿的轨迹也包含在资源配对中。
188和1229未采到，count0两个人物不强配；主命中、登记、进攻换人、换回、回调
关键边界与整个待机区间无漏采。原版七次初始化读取竞争保留。当前无窗口/GPU/
去队列观察器对照一致；没有同Present、像素、全人物或空中进攻换人结论。

四份输入探路均未当作通过：缺少前方向、未命中，或落地恢复后变成普通换人。
三份未触发后先审计实际cancelLV/flagState/hitResult及原版Input_Master条件，
随后加入前方向与实际接触，未为迎合输入修改游戏。队列观察器增加四个只读值。
新原版--observe-team-resources初版沿用scalar，丢失Bool类型，造成6600项纯类型
差异；审计确认数值均相等且仅sp2_enable/spell_active两字段。已改读取一次SQ标签
和原始值，明确保留Bool/Integer/Float，并重新完整运行原版；未放宽比较器。
旧失败记录与审计保留，零游戏候选修复，不涉及三轮游戏修复失败后继续盲改。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-offensive-close-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-offensive
# GPU改生产窗口EXE并加--gpu；原版冻结入口见artifacts/koishi-offensive-typed-original。
python tools/qualify_native_koishi_partner_queue.py --offensive --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-offensive-close-native --gpu artifacts/koishi-offensive-close-gpu --control artifacts/koishi-offensive-close-control --original artifacts/koishi-offensive-typed-original --replay artifacts/koishi-offensive-close-input/derived.rep --output artifacts/NEW-koishi-offensive-pair.json
```

## 恋恋空中命中后的进攻换出

`native_koishi_air_offensive_partner_queue_20261211.json` 2/2。保留空中正向1234登记，
让P0在743..748上升，匹配原版PAT1234/take2实际攻击盒；P1去掉旧地面A和前D，
改778..793前D129，不写坐标/演员/资源值。一次较晚跳跃加额外A的探路落地前未
命中，不计空中进攻通过。原版PAT攻击盒窗口摘要和输入链均保留。

当前/原版均775空中命中，786主人3918退场、灵梦空中3914入场，786..1182共397
更新冻结300/105；1183普通换回，1287自动1230。原版1652更新及返回，3300当前
角色、29700队列值、62700带SQ类型队伍值、3759个当前恋恋centerStop/hitResult/
flagState零差异。81/242开场漏采和count0两人物未配对均披露，六次初始化读取
竞争保留；全部397待机更新、登记/命中/换人/返回/回调关键边界齐全。

无窗口/GPU/去队列观察器对照一致；--offensive-air额外要求空中位置、centerStop
和3914动作，旧地面进攻记录明确被拒绝，旧地面模式复算仍通过。零游戏修复候选，
未重编译或复制整套资源，无图像捕获及同Present/像素结论。恋恋进攻入场、其它
队列与完整投射物/引用回收仍是独立范围。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-offensive-airhit-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-air-offensive
python tools/qualify_native_koishi_partner_queue.py --offensive --offensive-air --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-offensive-airhit-native --gpu artifacts/koishi-offensive-airhit-gpu --control artifacts/koishi-offensive-airhit-control --original artifacts/koishi-offensive-airhit-original --replay artifacts/koishi-offensive-airhit-input/derived.rep --output artifacts/NEW-koishi-air-offensive-pair.json
```

## 恋恋作为地面进攻搭档入场

`native_koishi_offensive_incoming_queue_20261211.json` 2/2。原版koishi_team的
Team_Change_AttackB入口清标签/命中/速度，但不调用队列重置；本例以真实运行另证
保留，不能只凭静态无重置调用就通过。原先从进攻换出路线探路因OP已降至212，
不满足Input_Slave的OP>=1000门槛，未计通过。改复用普通空中换出的满OP路线：
P1在908..947左移、980..985按A、992..997按前D，去掉旧1180普通换回；P0和
元数据不变，无演员/坐标/计时器写入。

当前/原版990灵梦命中，996恋恋3913入场，997 OP从1000到0、入场停顿120，
1012入场攻击实际命中，1102保留队列自动1230。812..995全部184更新冻结300/68，
超过剩余预延迟68，证明待机期间未消费。新分支不要求旧进攻换出样本的>=300
待机长度，旧路径门槛未改；要求完整待机采样、满OP返回、实际进攻入场及命中。
3302当前角色、29718队列值、62738带类型队伍值、4953个当前角色centerStop/
hitResult/flagState零差异，count217开场漏采、count0两人物未配对及七次初始化
读取竞争均披露；关键登记/普通换出/命中/进攻入场/入场命中/回调齐全。

队列观察器新增实际当前角色的只读动作和取消字段，区别于待机恋恋的旧hitResult；
原版当前角色仍直接读取实际实例。无窗口/GPU/去观察器对照一致，旧进攻换出
资格复算通过，普通换出不能冒充进攻换出。零游戏候选修复，不重编译、不复制
整套资源，无同Present或像素结论；空中进攻入场和其它队列仍待独立证据。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-incoming-ground-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-incoming
python tools/qualify_native_koishi_partner_queue.py --incoming-offensive --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-incoming-ground-native --gpu artifacts/koishi-incoming-ground-gpu --control artifacts/koishi-incoming-ground-control --original artifacts/koishi-incoming-ground-original --replay artifacts/koishi-incoming-ground-input/derived.rep --output artifacts/NEW-koishi-incoming-pair.json
```

## 恋恋空中进攻入场与有界前缀证据复用

`native_koishi_air_offensive_incoming_queue_20261211.json` 2/2。双方957..962上升，
保留灵梦980..985的A，将前D从992..997移至1000..1011，元数据不改。当前/原版
994空中命中，1005恋恋以3914在中心线上方进攻入场，1023入场攻击实际命中；
队列保留，1092落地后自动1230。OP消耗、停顿和十九项SQ类型队伍状态一并比较。
无窗口/GPU/去观察器对照一致，旧地面入场模式仍通过且不能当空中入场通过。

主原版全流程完成，但漏采待机847，最初严格资格记录保持失败。为避免为一个已有
同前缀观察点再跑整段，新增--prefix-original/--prefix-replay：只允许取另一份已完成
自然原版运行里、实际输入首次差异之前的缺失点，不能替换主运行已有样本。要求
EXE/两PAK/配置/两存档哈希、观察器源码、压缩元数据字节及解码输入前缀相同，
并核实全部共同前缀的原版队伍状态相等。本例首次差异957，共同955状态全相同，
仅补847；该点随后也按当前原生人物、队列和带SQ类型资源值严格配对。另一份700
即分叉的原版记录不能补847，反例仍失败。没有把捕获状态应用到任何运行实例。

最终合并3304当前角色、29736队列值、62776队伍值、4956当前角色取消相关值零差异，
193待机及关键边界齐全；两个人物count0未配、六次主运行初始化读取竞争保留。
必须注明单点来自另一运行，不能声称主运行一次全采齐。零游戏修复候选、无重编译/
新资源bank/逐帧画面，也没有同Present、像素或完整人物结论。其它队列、中心线下方
入场仍独立；七份有限slot0换人见证的历史版本汇总见front_partner_matrix索引。

```powershell
python tools/check_native_production_replay.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --replay artifacts/koishi-incoming-air-input/derived.rep --koishi-trace --behavior-trace --team-detail-trace --original-terminal --output artifacts/NEW-koishi-air-incoming
python tools/qualify_native_koishi_partner_queue.py --incoming-offensive --incoming-air --prefix-original artifacts/koishi-incoming-ground-original --prefix-replay artifacts/koishi-incoming-ground-input/derived.rep --game D:/Touhou-project/Game/th155-1.21b --assets build/prepared-resources --native artifacts/koishi-incoming-air-native --gpu artifacts/koishi-incoming-air-gpu --control artifacts/koishi-incoming-air-control --original artifacts/koishi-incoming-air-original --replay artifacts/koishi-incoming-air-input/derived.rep --output artifacts/NEW-koishi-air-incoming-pair.json
```

后续验证密度收缩：本组连续零差异的七份见证作为复用基线，不再逐个穷举相近队列/
换人分支。优先实际缺失的原生绑定和逻辑，只有新API、公共运行时变更或真实差异
需要必要原版对照。少量流程检查不能冒充完整验收，未覆盖范围照实保留；减少重复
验证也不表示整体Goal或完整人物已完成。

录像槽位创建修复现2/2（100%），见 `native_replay_slot_binding_20261211.json`。
原版569450在SetDevice建立槽位，569590对缺失槽位BeginRecord直接返回；旧原生实现
恰好将创建拖到Begin。旧EXE同一夹具三个检查均false；本轮一个候选修复后均true。
生产replay_host对原生设备和手动mask适配器统一建立槽位，null仅是内部适配器标记，
不宣称原版接受null。130更新检查原生录制/回放64、手动回放64、EOF2及手动录制追加，
保存的两路输入词精确符合独立预期。原版依据复用已执行组件oracle和本轮SetDevice静态
反汇编，没有新自然原版、同Present或像素结论；稀疏空洞/非法SetDevice不在范围内。
VS2015 U3 190024210 x86重建通过。源资源pin同步；共享录像bank仅替换replay_host，
运行目录同时补齐先前player_input/select的已声明版本，旧变更文件存resource-history，
私有存档不变。无完整资源副本。复验命令见evidence；原始IO辅助脚本同步显式绑定槽位，
该旧辅助脚本未作为本轮验收证据。整体Goal继续，继续压缩重复零差异测试。

窗口消息接入修复现2/2（100%），见 `native_window_messages_20261211.json`。
当前窗口过程此前将普通WM_KEYDOWN、系统按键和屏保/显示器休眠命令全部交给
DefWindowProcW；原版423a70已初始化分支会拦截普通keydown和syskeyup，syskeydown
只放行F4，并精确拦截SC_SCREENSAVE/SC_MONITORPOWER，不掩掉低位。现在按原版
接入，仍先保留IME及专用viewer按键处理。DXGI交换链使用所属factory关闭自动Alt+Enter，
模式切换继续由config.Apply控制，依据Microsoft MakeWindowAssociation文档。
原版私有PE组件18例通过（拦截10/转发8）；只替换其DefWindowProcA导入依赖作
参数记录并设置私有初始化标志，未修改指令或运行中的原版。实际硬件renderer隐藏窗口
初始化、空MENU绘制和一次Present通过。没有自然原版按键、真实Alt+Enter转换、
同Present或像素结论；其它焦点/光标/计时行为仍未在这次修改中接入或验收。
首次可选WARP探针加载完整资源时Create native texture view报0x8007000e；硬件
路径通过，未为过测缩减资源或添加生产回退。构建仍为VS2015 U3 190024210 x86。
本轮精简捕获5文件15039字节，无图片/完整资源副本；命令和哈希见evidence。

复验（先更新生产对象，再构建两个有界组件）：
```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_window_messages_test.cmd
build\native\window-messages-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
build\native\window-device-test.exe build\prepared-resources
```

窗口光标流程接入现2/2（100%），见 `native_window_cursor_20261211.json`。
原版423a70在窗口模式鼠标活动后用id1、100ms计时器和10次倒计时隐藏光标；
倒计时活动中鼠标消息只重置10，不重开计时器，也不查询模式。到期记录屏幕位置并
转为客户区锚点、停止计时器，隐藏后任一轴相对锚点至少移动10像素才重新显示；
全屏下到期后的鼠标移动仍隐藏。初始锚点为原版数据(-90,-90)，计数为0。
保留ShowCursor(FALSE)返回>0才继续的边界、TRUE返回<0才继续的边界，以及
原版按窗口模块加载32512光标的调用；没有改成额外fallback。WM_SETCURSOR默认
处理保留。模式查询接到实际swap-chain GetFullscreenState，不使用最后请求的配置值。
原版私有PE组件49消息、51 API调用及状态变化匹配；仅替换其导入依赖和COM接口
作记录，未改原版指令或运行中游戏。另一个隐藏HWND实收10次Win32计时消息并到期
停表，光标/坐标依赖仍被记录，测试不读取或更改用户桌面光标。当前真实硬件renderer
窗口态查询、空MENU绘制/Present通过；VS2015 U3 190024210 x86重建通过。
没有自然原版鼠标交互、真实全屏切换、同Present或像素结论；其它焦点行为独立。
本轮捕获4文件329字节，复用既有窗口反汇编，无资源bank副本或逐帧图像。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_window_cursor_test.cmd
build\native\window-cursor-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_native_window_messages_test.cmd
build\native\window-device-test.exe build\prepared-resources
```

截图文件打开失败修复现2/2（100%），见 `native_screenshot_open_failure_20261211.json`。
原版4376eb fopen_s后若FILE为null，4376f7跳到4378e1释放读回存储，仍返回true；
40e2d2调用者不检查返回值，继续循环。原生capture_png此前在同样失败点抛异常，
会被窗口main映射为退出3。现在只将该失败分支改为返回，保留自动存储清理。
实际隐藏硬件renderer对现存目录调用PNG写入（确定无法fopen）：旧代码抛异常由
组件捕获为5，新代码同一夹具继续Present并正常0退出。该组件不是执行完整窗口main，
也不是正常截图选择器会选择目录的声明；原版依据为固定EXE反汇编，没有新自然Print
只读目录实验。正常PNG成功、热键/路径证据复用；磁盘写满/部分写失败仍不由此完成。
VS2015 U3 190024210 x86重新构建通过；没有生成截图、整套资源副本或长录像。
复验：先 `cmd /c tools\build_delivery.cmd --jobs 4`，再
`cmd /c tools\build_native_window_messages_test.cmd`，最后
`build\native\window-device-test.exe build\prepared-resources`。
本轮其它候选只做只读排查：468项原版脚本清单中SetCommonTrail/SetTrailEffect无直接
调用者，故未补CreateActor2DTrail；ActorTimeStop虽被TalkActionA2引用，但未找到
PE原生注册字面量，不能仅按调用名猜测新增绑定。已有输入合并/清理组件覆盖继续复用，
没有为这些未确认缺口扩展重复录像；它们不被本次截图修复计作完成。

窗口模式请求被拒绝的处理修复现2/2（100%），见
`native_window_mode_refusal_20261211.json`。原版SetWindowMode的实际入口为40e6e0，
它缓存请求模式（8dae7c为Windowed），先改缓存再调用SetFullscreenState，并忽略
HRESULT，随后更新89af01/8dad2d两处vsync值。重复相同请求不会按实际模式重新发起。
原生此前将HRESULT交给check，失败会在更新缓存/同步值前抛异常，使窗口main退出3。
现在把相同的请求缓存规则抽入native_window_mode.h并保留原版调用顺序/错误处理。
原版私有PE和生产helper的10次请求对照通过，共6次setter调用，其中3次返回失败
（E_FAIL和DXGI_ERROR_NOT_CURRENTLY_AVAILABLE），缓存/同步值/实际模拟状态匹配。
仅用受控COM依赖，未改原版指令/桌面显示模式；这是组件证据，不是真实驱动拒绝或
自然Alt+Tab/全屏验收。当前隐藏硬件renderer执行普通窗口态/vsync请求、查询、绘制/
Present通过。构建仍为VS2015 U3 190024210 x86。没有长录像、图片或整套资源副本。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_window_mode_test.cmd
build\native\window-mode-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_native_window_messages_test.cmd
build\native\window-device-test.exe build\prepared-resources
```

本修复还纠正诊断字段：fullscreen_observed在窗口销毁前成功查询时为0/1，无窗口或
查询失败为-1；display_mode_applied现在要求观察有效且与请求模式一致，弃用此前
仅有HWND即true的含义。is_fullscreen保留布尔接口供光标流程使用。真实生产main的
单次离屏MENU更新验证请求计数1、fullscreen_requested0、vsync0、observed-1且
applied=false；复用共享worker Lease，临时入口及原文件恢复证据在同一artifact目录。
该检查不是自然菜单启动；本轮没有真实驱动拒绝、自然全屏切换或像素验收结论。

SE缓冲运行时失败处理现2/2（100%），见 `native_sound_buffer_failure_20261211.json`。
原版475c40在cue的SetCurrentPosition失败后仍执行播放节流及后续Play；56a110也
忽略SetVolume返回值。原生此前三处check会抛异常并使窗口main退出3。现将SE事件
派发抽入native_sound_event.h，保留VM的cue/start门控、调用顺序和计数，忽略这三种
运行时HRESULT。资源创建、PCM上传及音乐线程的处理未改。
原版函数与实际原生VM产生事件的8步组件对照通过：6次播放请求、3次Play尝试、
4次seek尝试、2次volume尝试，其中7次操作返回E_FAIL/DSERR_BUFFERLOST，
后续调用及原版播放clock均一致。原版额外GetFormat查询由夹具提供，不声称该只读
查询的调用次数也匹配。另以16-bit零PCM和-10000音量运行真实DirectSound两路
缓冲检查，设备/加载/继续派发通过；starts仍是调用尝试计数，不证明每项HRESULT
成功或真实可听输出。没有自然对战声卡故障、混音/音乐或完整人物验收结论。
VS2015 U3 190024210 x86生产重建通过，无原版数据复制、长录像或逐帧图像。
本轮检查过的shader零getter保留；未据不完整的Open可选参数分析改BGM包装器。

```powershell
cmd /c tools\build_delivery.cmd --jobs 4
cmd /c tools\build_native_sound_failure_test.cmd
build\native\sound-failure-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe artifacts\sound-buffer-failure\silence.tfwa
cmd /c tools\build_native_audio_test.cmd
build\native\audio-device-test.exe artifacts\sound-buffer-failure\silence16.tfwa artifacts\sound-buffer-failure\silence16.tfwa
```


## 2026-12-11：非对战 UI 像素复验与花瓣 RNG

本轮限定清单为启动加载、标题、设置（含按键配置）、选人、过渡五类。
原版自然输入捕获已覆盖五类，共八个 Present；尚未据此验收整类自然流程。
先前大面积标题差异来自 OP 回调时序未配对。三次原版冷启动证明 OP 首次更新
既可能在初始化当帧，也可能在下一帧；光标亦有不同的首轮任务访问情况。
不能给正式游戏固定增加一帧延迟，或仅按固定帧号比较两个进程。

花瓣专项见 `evidence/native_ui_petal_rng_20261211.json`，四项4/4。
原版从 Present0 的24个未消耗发生器（索引全624）开始记录，覆盖所有先前调用。
初始种子2107，1109次真实64位返回及24份最终状态与生产 SFMT 算法一致。
未配对运行第9次调用开始用途不同：原版为A间隔初始化，原生为B纹理准备。
继续核对发现该原版样本在初始化帧没有访问 cursor.Update；这不是 RNG 算法错误。
曾试验 effect.Create 延后一轮，随后配对光标访问次数证明它错误地再晚一帧，
已撤回候选，正式 host、manifest、生产 EXE 均未改。失败候选和报告保留在 artifacts。

在诊断中重放原版 OP/光标**回调次数**、脚本时钟和初始种子，实际 C++ 随机数
及其分配没有被替换：1109次调用、263个用途组、273个生成粒子字段全部一致；
506更新处标题的921600像素 RGBA 完全相同。未带观察宏的正式 th155-input.exe
生成了字节完全相同的 packet。此结果是同一调度下的生成和渲染验证，不能冒充
独立自然启动的逐帧验收。原版注入观察器也可能影响线程交错，证据保留此限制。

复现入口（OUTPUT 必须为 artifacts 下新目录，复用既有 worker）：

```powershell
cmd /c tools\build_draw_capture.cmd
cmd /c tools\build_retail_ui_pixel_capture.cmd
cmd /c tools\build_ui_rng_trace.cmd
python -X utf8 tools/check_retail_ui_pixel_capture.py --output artifacts/NEW-original --observer observe_ui_pixel_sequence.py --ui-trace --rng-trace
python -X utf8 tools/check_native_ui_pixel_sequence.py --original artifacts/NEW-original --output artifacts/NEW-native --replay-op-visits --replay-cursor-visits --driver build/native/ui-rng-trace/input-trace.exe
python -X utf8 tools/compare_ui_effect_rng.py --original artifacts/NEW-original --native artifacts/NEW-native --output artifacts/NEW-native/rng-audit.json
python -X utf8 tools/compare_native_ui_pixel_sequence.py --original artifacts/NEW-original --native artifacts/NEW-native --output artifacts/NEW-pixels
```

RNG诊断构建只重编观察用 runtime/input 两单元，复用当前 `build/delivery/headless.rsp`
的 VS2015 U3 24210 x86 对象；先有当前正式构建才能链接。观察宏只在诊断 EXE
启用，保留并行调度，最多16384次记录。默认正式构建不启用。
`effect-window-trace.exe` 可用现有 `tests/native_effect_window_trace.cpp` 按相同
编译器、`/fp:strict` 编译。该独立检查核对原版每次返回和完整发生器终态。

生产者现在严格校对每次 clock read 所属帧、OP current 和光标旋转，不再将超出
捕获的末尾更新算入样本，也不再耗尽时默默重复最后一个时钟值。像素比较器核对
producer、packet、manifest 来源。仍须单独配对其余选人动画，不能把其不同姿态
产生的 RGB 差93误称渲染误差3。下一项先收集选人的同 Present 脚本字段和姿态。


## 2026-12-11：第二个选人帧像素差归零

本次清单为两个状态配对的选人Present，完成2/2（100%）；标题花瓣回归1/1。
VS2015 Update3 24210 x86、/fp:strict正式重建后，两个选人帧各706个数值字段
全部相同，RGBA像素均零差、缺失绘制通道0；标题花瓣亦RGBA零差。证据见
`evidence/native_ui_select_pixel_alignment_20261211.json`。

先修正PAT矩阵运算分组、alpha提交条件及UI字节采样/混合，首帧归零。
第二帧剩8个RGB、5个Alpha差异像素，最大差1。连续候选失败后先审计验证工具；
最终只读观察原版Mesa实际JIT三角形setup，原函数照常执行，不替换其像素着色器。
105个三角形中两处双重裁剪角点的U相差1 ULP。端点差值保持double直到插值
结束才转float后，105/105顶点输入及系数逐位一致，第二帧归零。未采用失败的
取消XY裁剪方案，也未向游戏注入捕获的顶点/系数。观察宏不进入正式构建。

选人检查恢复捕获前的脚本/PAT状态，再执行真实脚本一轮；原版定相位观察含
临时暂停和只读旋转值门控。标题检查重放OP/光标回调次数。这是组件/调度配对
证据，不能代替自然启动或完整菜单交互验收。比较器现在要求RGBA全通道相同且
无缺失绘制；loading-early当时全屏921600个像素仅Alpha不同，最大差34，未修复，不计入本次通过项。
私有文件已恢复，没有新增完整资源库；artifacts数量/逻辑体积见证据中的盘点。

正式构建与复核（从th155_native运行；NEW输出须尚不存在）：

```powershell
cmd /c tools\build_delivery.cmd
python -X utf8 tools/check_native_select_same_present.py --original artifacts/ui-select-state-original06 --output artifacts/NEW-first
python -X utf8 tools/check_native_select_same_present.py --original artifacts/ui-select-prefix-original07 --output artifacts/NEW-second
python -X utf8 tools/check_native_ui_pixel_sequence.py --original artifacts/ui-petal-rng-original01 --output artifacts/NEW-title --replay-op-visits --replay-cursor-visits
python -X utf8 tools/check_ui_renderer_packet.py --packet artifacts/NEW-title/rng-title.packet --reference artifacts/ui-petal-rng-original01/reference/rng-title/draw/framebuffer.bin --window bin/th155-native.exe --output artifacts/NEW-title-pixels
```

原始artifacts仅在本机保留，不随Git分发；缺少它们须重采，不能凭汇总报告假称
重新运行。setup观察器使用已有离线Podman参考镜像Mesa22.3.6/i386/LLVM15，
不是原生游戏依赖，不改变游戏编译器。重新捕获示例：

```powershell
python -X utf8 tools/build_mesa_ui_setup_trace.py
cmd /c tools\build_retail_ui_pixel_capture.cmd
python -X utf8 tools/check_retail_ui_pixel_capture.py --output artifacts/NEW-original --observer observe_ui_pixel_sequence.py --ui-trace --select-state --select-only --gate-rot-word 0x3f05637a --mesa-setup-trace
```

`tools/build_ui_renderer_candidate.py --gpu-input-trace`仅生成独立诊断候选，须在
固定v140 x86环境调用。以TH155_UI_TRIANGLE_TRACE记录后，可运行
`tools/compare_ui_setup_coefficients.py --native TRACE --original ORIGINAL --output REPORT`
逐位对照，配对仅按输入。正式运行入口仍为`run.cmd`。公共UI渲染路径已有修改；
集成时保持host、资源manifest及新shader配套，不能只复制EXE或沿用旧host。

本次变更的MenuParticlePS固定头随源码保存于`shaders/`，正式构建优先包含该目录，
避免导入旧Release后又使用旧shader。生成命令与哈希见`shaders/menu-particle.json`；
日常构建不额外要求FXC，修改HLSL时才按该命令更新固定头（/O3 /Gis）。


## 2026-12-12：神社待机整帧复核与部分修复

Goal顺序与背景清单见`evidence/pixel_alignment_goal_20261212.json`：先神社4项，
再ROUND 1的3项，最后33个其他背景，完成后停止。当前神社整帧尚未验收，0/4。
部分修复及有限像素结果见`evidence/native_idle_ui_pixel_repairs_20261212.json`。

使用明确派生的两个人类玩家、全零输入录像，经正常标题/录像浏览器进入神社，
原版在battle.count1200→1201的同一Present保存状态和RGBA；必须state8且双方
motion0。原生从冷进程逐帧更新并绘制1941次，61个数值字段及实际绘制进程状态
一致，没有恢复战斗状态或注入捕获粒子。启动时钟是显式夹具，不冒充未控制的自然时序。
初始派生录像保留了CPU模式，不能作为待机样本，已弃用而保留失败证据。
类型标签随字段值在Present边界捕获，不能用初始整数类型解释后来变成float的相机目标。

自然HUD此前的Number和status-slot Sprite仍连接旧提交列表，计时和双符卡缺失。
现已接入NativeUI：Number包类型-8包含数值/位数/间隔/补零/过滤状态，并保留排序。
左右符卡内部各4988像素、左右血条内部各8100像素RGBA零差；不扩成整项HUD验收。
发现旧交付BlurVS已预偏移八组UV，固定BlurPS却仍只用UV0并再次偏移，现固定匹配
当前源码的BlurPS。同时更新与当前C++接口匹配的HudPS、PresentPS固定头。
普通构建优先`shaders/`，不会被旧Release的`generated/shaders/`覆盖；日常编译无需FXC。
StageVS的旧指令列表可在原版EXE中找到相同候选，未盲目用/Gis重编替换它。

整帧平均RGB每通道误差从约2.86降到0.538/255，仍有568148个RGB像素不同，
Alpha差7061像素，passed=false如实保留。原版为Wine/Mesa，当前原生为Windows显卡；
独立执行原版DXBC的Mesa光晕组件与原版实际捕获RGBA零差，Windows同组件仍有
最大2个RGB单位差异。此组件证据不能冒充完整流程。Windows原版捕获失败、原生
软件后端资源分配失败均保留，未因此修改正式PE地址空间标志或宣称跨后端全帧通过。
本轮两个既有选人帧和标题花瓣回归3/3继续RGBA零差，仅属于原先状态/调度配对范围。

复现（原始捕获仅本机保留；NEW输出必须不存在，复用原有worker）：

```powershell
python -X utf8 tools/prepare_idle_battle_replay.py --source validation/replay/phase1.rep --output artifacts/NEW-fixture
cmd /c tools\build_retail_ui_pixel_capture.cmd
python -X utf8 tools/check_retail_idle_battle_pixels.py --replay artifacts/NEW-fixture/idle.rep --output artifacts/NEW-original --prefix-draw 56 --prefix-draw 57 --prefix-draw 58 --prefix-draw 59 --prefix-draw 60
cmd /c tools\build_delivery.cmd
python -X utf8 tools/check_native_idle_battle_pixels.py --reference artifacts/NEW-original/reference/idle --replay artifacts/NEW-fixture/idle.rep --output artifacts/NEW-native --layers
```

完整原生软件后端目前不能作为验收入口。`--settle`是冻结状态额外Present的诊断，
`--large-address-diagnostic`只改私有EXE副本的PE标志，均不能冒充正式自然流程。
没有新建完整资源树；本阶段文件数量和逻辑体积保存在证据中，未删除旧证据。


## 2026-12-12：按需纹理上传解除软件验证阻断

原生此前预先上传所有背景贴图，软件后端在x86地址空间内分配失败。准备包纹理现在
保留文件偏移，首次实际绑定才用同一字节、尺寸、格式和pitch建立GPU视图。所有
普通、3D、EFT、复合材质和全屏UI绑定入口统一通过该入口，运行时角色纹理仍保持
其既有路径。不是删除资源或新建另一套资源库；资源文件在渲染期间须保持不可变。
证据见`evidence/native_lazy_texture_upload_20261212.json`：Windows实际1941更新的
完整帧SHA与修改前逐字节一致，正式x86 EXE无LAA修改即可在原版相同Wine/Mesa
后端完成冷启动、录像浏览、神社待机。3D原图、光晕、合成背景全部RGBA零差。
整帧仅284个差异像素，全部位于右上FPS角，full passed=false仍保留；其余921316
像素RGBA零差。当前神社四项3/4，整张不排除区域的验收仍未完成。FPS已经提交
绘制，观测到其数值固定60；下一步配对原版实际FPS来源，不能把数值差当作字形丢失。


## 2026-12-12：神社完整RGBA画面通过，转入ROUND 1

证据`evidence/native_shrine_idle_pixel_exact_20261212.json`。原版GetFPS代码40ea20
为`mov eax,[8dacf8];ret`，参考端只读捕获该实际源值，目标Present前后均33。
正常会话的GetFPS此前仍读离线HUD局部默认60，现返回会话已经收到的实测fps参数。
对照把观测的33作为原生既有AdvanceLocalBattle第三参数输入；没有给数字对象赋值、
替换包或遮盖FPS。正式EXE冷启动、标题、录像浏览与1941更新/绘制完整执行，
62个数值字段零差异，1280x720整帧921600像素RGB和RGBA均零差，没有排除区域。
限定相同Wine/Mesa后端和明确配对的初始脚本时钟/FPS输入，不宣称独立实时时钟、
全部显卡平台或全游戏验收。神社本样本四项4/4，Goal继续ROUND 1，再33个其他背景。

```powershell
python -X utf8 tools/check_retail_idle_battle_pixels.py --replay artifacts/idle-pixels-fixture03/idle.rep --output artifacts/NEW-fps-reference
python -X utf8 tools/check_native_idle_battle_pixels.py --reference artifacts/NEW-fps-reference/reference/idle --replay artifacts/idle-pixels-fixture03/idle.rep --output artifacts/NEW-fps-native --wine --pair-fps-source --layers
```

## 2026-12-12：ROUND 1 屏幕投影修复

原版 count300→301 的字幕 EFT draw63..70 使用屏幕投影；重建 PAT6 分支丢弃了所属
render slot 的投影，转用了世界特效相机的两倍缩放。现将连接槽投影传递到嵌入 EFT
的 point/ring/orb/shine/spark/spiral 及辅助材质，保留世界调用的既有默认相机。
证据 `evidence/native_round1_slot_projection_20261212.json`：正常冷启动、标题与录像流程，
62 个状态字段一致，同 Wine/Mesa 后端、实测 FPS 输入28配对，整帧921600像素RGBA零差。
这仅通过一个字幕样本，尚未完成出现/消失时序验收。字幕阶段2/3；后续继续时序与其他背景。

## 2026-12-12：开局滑入 BGM 横条的4个像素修复

ROUND首帧 count280→281 在右下角出现4个RGBA差异像素，最大1。
矩阵80字节、3/3个原版实际Mesa JIT三角形输入和插值系数均一致。
只读UV/采样诊断得到u=0x3d2aaabc、v=0x3f068000，原版源alpha取225；
重建误走浮点插值，225.501686取整226。ObjectRenderer.Set复制的静态源kind2
此前丢掉对象类型，现以-9包标签保留，并使用现有字节过滤/混合路径。
新增-9与-1行布局相同，仅标识静态ObjectRenderer；公共渲染集成需同时迁移
select_host.nut、ui_render.nut、native_renderer.cpp，不能仅迁移一端。
证据 evidence/native_bgm_banner_byte_filter_20261212.json：正式EXE自然冷流程
首帧整张921600像素RGBA零差，63个数值字段一致；遮挡前完整背景目标也RGBA零差。
两个选人组件和标题花瓣回归RGBA零差，组件恢复状态的限制仍明示，未据此宣称自然菜单全验收。
资源仅原位原子替换2个宿主脚本并保留此前子集，没有新建整套资源树。

## 2026-12-12：ROUND 1 阶段完成，继续其他33个背景

证据 evidence/native_round1_pixel_alignment_20261212.json。首帧280→281、早段281→282、
中段300→301、后段350→351整帧RGBA零差；首帧最终构建另确认遮挡前完整背景目标RGBA零差。
原版Present0..500记录中177条已进入活动组的字幕动画时钟逐项匹配，ROUND1最后活动帧389，
390起不在组中。新建对象的渲染连接早于活动组刷新：281/381不能把原版组列表与原生注册表
直接当作同域比较；此边界由实际首帧像素、后续原始时钟和原版立即Update字节码共同约束。
没有恢复战斗状态或替换输出包，不宣称逐帧图像全穷举、真实独立时钟或全部GPU平台一致。
字幕阶段3/3。其他背景清单33项尚未验收，继续相同后端的冷流程和完整背景目标对照。
此阶段新增1779文件、277318518逻辑字节，完整资源树0；后续常量改为单容器文件。
