# 接手说明与完成边界

本说明区分 2026-12-05 的历史交付快照与当前仓库。构建和安装命令以根目录 [README](../../README.md) 和[开发指引](development.md)为准；设计与验证原则见[整体还原思路](restoration-approach.md)。

## 交付包和仓库的关系

Release 的 `th155-delivery-20261205.zip` 是固定快照，提供编译器、SDK、固定着色器输入、源码和程序快照、三个验证夹具及当时的交接证据。当前仓库用于继续修改源码；导入器只取指定本地输入，不覆盖仓库源码。

原版游戏和完整提取素材不在 ZIP 内。历史上匹配的资源清单 SHA-256 为 `dcdf4928cb6cab41484200d2acb30fac9815b278013f84e0ea01a3b36af4e72f`。历史证据出现的 `D:/CODE/th155-rebuild` 等绝对路径只是来源记录，不应写成新开发环境的依赖。

资源恢复期间发现历史清单残留了早期固定对战诊断入口 `replay-battle-entry.nut`，其源码没有随交付返回；当前源码入口和三个交付流程均不再引用它。当前本地恢复清单将其排除，其余 13,454 个资源及两个附加绘制文件按历史哈希恢复。这是资源清单迁移，不是旧诊断接口已恢复的声明；旧版固定战斗探针不能直接据此宣称兼容。生成入口整合完成后会一并记录当前清单和迁移说明。

## 历史覆盖的实际含义

历史交付记录包括以下覆盖项，分母代表各自的有限清单：

| 清单 | 已记录覆盖 | 不代表什么 |
| --- | --- | --- |
| 初始人物输入入口 | 1,085/1,085 | 不代表每个命中、搭档、取消及内部条件分支完成 |
| 可选符卡入口 | 57/57 | 不代表所有实际对战条件与画面已验收 |
| 默认 Last Word 生命周期 | 19/19 | 不代表每种状态及资源组合都经过完整流程验证 |
| 完整录像的基础演员及团队资源字段 | 19/19 | 不代表全部对象、全部字段或任意录像均一致 |
| 默认剧情路线 | 11/11 | 不代表全部难度和自然解锁条件均完成 |
| 选定 UI 模块迁移 | 8/8 | 不代表所有交互与每一帧像素一致 |

34 个舞台、70 个模型及选定 TAK 路径有资源准备或单项证据。这些里程碑不能相加算成全游戏完成百分比。部分条目已经实现但仍缺完整验收；另一些仍有实现缺口。

## 必须保住的开发基线

1. VS2015 Update 3 build 24210，x86；默认 `/fp:strict`，EPA 单元延续既有 `/fp:fast`。
2. 原版目录只读；运行配置、成绩、录像和测试夹具隔离。
3. 三个有限闭环：对战并保存录像后返回、录像菜单播放后返回、女苑 OD 最终阶段伤害倍率测试的结局及返回。
4. 修改后的行为由原包脚本、VM 和 C++ 服务计算；不使用捕获状态或录像画面代替游戏逻辑。
5. 同一差异三轮候选修改及重测仍失败时，先审计版本、输入、更新次数、时钟、Present 配对与验证工具，再继续改实现。

女苑用例仅在专用验证入口将己方伤害放大 100 倍，检查伤害结算击杀、原始 `BeginEnding`、结局页面和返回标题。普通运行没有该倍率；这不证明普通数值下的完整通关打法或平衡。

## 接下来优先做什么

先维护清洁构建、资源可重建和三个闭环，再按真实触发条件补人物内部状态、搭档与命中分支、取消变化、对象生命周期及实际原生调用缺口，随后补模式和系统边界。已通过的内容优先复用，避免从头重写。

联机由团队其他成员处理。全游戏像素一致、网页移植、函数及二进制匹配、原版 EXE 哈希一致均未完成。局部像素一致、入口覆盖或无缺失绘制通道不能代替这些验收。

## 文件体积与协作

源码、资源处理配方和说明进入 Git；开发输入 ZIP 放 Release；原版数据、提取资源、个人存档、录像语料、构建缓存及大捕获留在本地。不可变资源可复用，配置与成绩必须私有。不要复制大量完整资源 bank，也不要擅自清理其他开发者的工作目录或已有证据。


## 当前公共战斗验收约定

用户已明确采用“现有检查未再找到差异即可完成”的收口标准。公共战斗工作项因此记为
1/1完成，依据`evidence/native_public_battle_acceptance_20261211.json`及其引用的现有
ProcGroup修复、完整录像状态配对和当前构建零差异回归；不再为此扩展更多随机录像。
这属于已接受的有限验收标准，不是全输入空间或全部对象字段的数学等价证明。
后续优先推进录像／存档错误处理和本地连续使用清理；人物专用条件仍属于整体Goal。


本轮本地系统清单现3/3，依据`evidence/native_local_system_stage_20261211.json`：录像
保存打不开文件改为原版false返回；存档递归合并保留默认项／方法／引用，并修复
空数组每项多4字节的原版互通错误；当前构建同进程三次录像的演员和录像器清理通过。
这不等于全部本地设备、音频、模式边界或所有人物条件完成，后续仍按Goal推进。

设备/音频有限清单现2/2，见 `evidence/native_device_audio_stage_20261211.json`：
原版输入合并/独立设备进入，以及选定自然BGM/SE切换、重复播放回收和静音
DirectSound组件均已验证；实际热插拔、全设备组合和原版混音时钟仍未证明。

布都九枚碎盘灵异技的实际命中分支已2/2通过，见
`evidence/native_futo_occult_hit_original_20261211.json`。同一派生输入在重建版、
GPU和原版完整运行，人物、球、震屏及19更新停顿零差异。它补充了原先仅生成/
回收的证据，不是整个人物完成。狸猫符卡受击回调的自然触发仍10/11；强制
公共入口执行检查另已通过，不应混为自然命中。当前Goal继续其他实际行为缺口。

后续单轨道录像检查发现并修复了实际差异：原版忽略缺失槽位的BeginPlay，重建版
此前抛出数组越界。现已按原版行为播放并返回，4例无窗口/GPU边界回归及324个
原版人物采样通过，见 `evidence/native_replay_missing_slot_20261211.json`。此修复
已重编译生产EXE；较早证据中的旧EXE哈希保留为历史组合，不代表全部已重跑。


相邻录像槽位契约审查3/3见 `native_replay_slot_contract_20261211.json`，没有猜测
越界IsFinished的返回，也未更改生产代码。女苑单更新B3派生输入延长观察至1454
更新，当前无窗口/GPU/未装观察器对照和原版采样配对2/2通过，见
`native_jyoon_b3_tap_current_20261211.json`。旧inspection的B3 pending标记已按
已有完整历史证据纠正，不能把旧标记继续当未完成项。自然狸猫特殊回调仍待证。


华扇未捕获灵异弹返回途中主人受击的回收已2/2通过，见
`native_kasen_return_owner_hit_20261211.json`；有限路线清单现4/4。原版完整1046
更新返回，866..893弹体生命周期每更新均配对，892受击/893回收与当前原生一致。
捕获中强制伤害解锁仍不计完成，亦未改变普通数值或游戏实现。开场轮询漏采28
及检查器审计保留在报告，不能由此称全开场采样齐全。


当前练习宏录制文件被原版自然加载、循环两次并停止的验收2/2通过，见
`native_practice_macro_original_interop_20261211.json`。原生菜单五步5/5；只验证
一个Marisa/Reimu槽位的原生到原版方向，不能称九槽全格式或人物轨迹全配对。
旧宏探针已改复用共享工作区，并实测恢复原有同名文件。前三次原版导航失败
及验证工具审计保留；未修改游戏行为以迎合测试，也未新增整套资源树。


选定练习宏文件方向现2/2，见 `native_practice_macro_bidirectional_20261211.json`：
原生211更新文件由原版读取，以及新增原版实际52更新文件由当前原生自然菜单
读取、两次循环、停止。实际原生消费计数按原版输入字复算，文件未写回；已有
211更新录制模式回归相同。只接受一个槽位的这组样本，不推及全部练习系统。


恋恋slot0正向队列普通换人生命周期2/2通过，见
`native_koishi_partner_queue_20261211.json`：原版与当前重建版同在821换出、1183
换回，362更新保留/冻结300/69，随后恢复并在1551超时清除。29718个数组值及
3302条当前角色状态无差异；全部换人期间及关键边界都配对。其它队列、空中、
进攻换人不由此自动完成，普通游戏实现未修改。


新增原版Print Screen截图功能，见 `native_screenshot_20261211.json`，阶段2/2：
保持长按去重、首个空编号、1280x720 RGB PNG，截图像素等于当前原生帧。窗口
程序输出到当前运行资源目录ss；原RGBA诊断capture不变。本次已用原编译器
完整重编译生产EXE，1652更新对战回归轨迹不变。新增原生模态错误UI和原版启动
目录失败弹窗尚未验收；不声称原版与重建版场景像素相同。

启动目录失败流程现已补齐2/2，见 `native_boot_directories_20261211.json`，覆盖原版
`base.nut::CheckDirectoryExisted` 和当前生产窗口入口。三个目录按ss、replay、macro
顺序检查；缺失时建立，已有同名文件时显示原版CP932提示、空标题、MB_OK，确认后
正常退出0。修复前ss仅写stderr并退出3，其它两个目录没有对应启动阻断。
隔离原版和当前生产EXE的三种同名文件冲突均实际弹窗并确认，文字/控件/退出码相同。
当前正常启动缺失三个目录时全部创建，450更新截图长按/空编号/PNG内容回归通过。
这补齐上段的启动错误验收；截图过程中目录消失和99999编号全满的模态UI仍未自然验证。
未做OS弹窗像素对齐，也不声称其它系统或全部人物完成。新增证据135文件约15.54MiB，
复用原版和原生工作区，无整套资源副本；私有目录和原有内容已恢复。

恋恋空中slot0正向队列跨普通空中换人现2/2，见
`native_koishi_air_partner_queue_20261211.json`：761空中1234登记，812在y312.224915
换出、搭档3942入场，371更新冻结300/68，1183换回，1250落地自动1230发动。
原版完整1652更新及返回，3304条当前角色状态和29736个数组值零差异；待机及所有
关键更新齐全。当前无窗口/GPU/去观察器对照一致，无游戏修改，不声称整个人物完成。
进攻换人、保持空中时的自动回调及其它队列仍独立；全场画面不由此验收。

保持空中时的slot0自动回调随后已2/2，见 `native_koishi_air_auto_queue_20261211.json`。
仅在上一输入增加换回后的上升：1250预延迟归零，等待25更新，1275以空中1231发动，
y320.874817、前一更新计时仍276，区别于落地1230及超时。原版1652完整更新/返回、
3304条角色状态、29736个队列值零差异，371待机及整个等待区间齐全；旧落地记录
作为“空中发动”反例被明确拒绝，无游戏修改。进攻换人和其它队列仍独立。

地面命中确认后的进攻换出与队列保留现已2/2，见
`native_koishi_offensive_partner_queue_20261211.json`。839地面A命中，848恋恋3918
退场、灵梦3913进攻入场；335更新冻结300/36，1183普通换回，1218自动发动。
原版完整1652更新返回，3300条角色、29700个队列值、62700个带类型队伍状态值及
3945个当前恋恋取消相关值零差异。待机/关键更新齐全；188/1229两更新漏采已披露。
输入探路和布尔读取工具问题均已审计，无游戏候选修复。空中进攻换出、恋恋作为
进攻入场搭档及其它队列仍未由此验收；新增217个精简证据文件约27.93MiB，无资源副本。

空中命中后的进攻换出随后2/2，见 `native_koishi_air_offensive_partner_queue_20261211.json`。
775空中1234命中，786恋恋3918退场/灵梦空中3914入场，397更新冻结300/105，
1183普通换回，1287自动发动。原版完整1652更新返回，3300角色、29700队列值、
62700带类型队伍值和3759个当前恋恋取消相关值零差异；81/242开场漏采已披露，
所有关键边界及待机区间齐全。旧地面进攻记录不能冒充本项，无游戏修改。
恋恋作为进攻搭档入场和其它队列仍独立，不表示完整人物或全场画面已验收。

恋恋地面进攻入场现已2/2，见 `native_koishi_offensive_incoming_queue_20261211.json`。
812普通空中换出保留满OP，990灵梦命中，996恋恋3913进攻入场，1012入场攻击
实际命中，队列保留并在1102自动发动；184更新待机冻结300/68。原版3302角色、
29718队列值、62738带类型队伍值及4953个当前角色取消相关值零差异。OP1000到0
及120停顿同样配对，只有217开场漏采；关键边界和全部待机齐全。空中进攻入场、
其它队列仍独立，无游戏修改或像素结论。

恋恋空中进攻入场现2/2，见 `native_koishi_air_offensive_incoming_queue_20261211.json`。
994灵梦空中命中，1005恋恋3914入场、1023入场攻击命中，队列保留并在1092落地
自动发动。主原版完整1652更新返回、所有已采字段零差异，但漏采待机847；该点
明确复用上一份完整原版运行的相同前缀。两录像957才首次输入分叉，元数据/版本/
配置/存档相同，955个共同前缀状态全相同；较短700分叉的反例不能补847。
合并证据3304角色、29736队列值、62776带类型队伍值和4956个当前角色值零差异，
193待机更新覆盖完整；不能称全部采样来自单次运行。无游戏修改、内存恢复或像素结论。

所选slot0正向队列/换人七个场景现7/7，索引
`native_koishi_front_partner_matrix_20261211.json`逐项列证据及版本边界。包含普通地面
换人、普通空中换人后地面回调、再次升空回调、地面/空中进攻换出与地面/空中进攻入场七份有限
见证；这是历史匹配快照汇总，未将七份全部重跑最新EXE，也不是完整恋恋或整体Goal完成。

后续工作调整：近期同一队列/换人机制连续零差异，继续逐个扩展相近分支的收益很低。
本组先收口，优先查真正尚未接入的逻辑、原生API和实际运行错误；复用已有原版证据。
新原生API、公共运行时修改或真实差异才安排必要原版对照，不再为相近脚本分支默认
展开完整录像配对。未覆盖项继续标记未覆盖，不因减少测试而宣称完成；整体Goal仍继续。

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
STORY动态命令审计现2/2（100%），见 `evidence/native_story_function_calls_20261211.json`。
51份有效剧情.pl的预处理文件与原版逐字节相同；原版解析核心与生产解析器输出
9,139行、40,497个单元格的完整行流相同，1,099条Function单元格均由当前原生
Squirrel编译器编译成功。此前临时用标准CSV统计的1,082条不能作为正式计数。
35种词法调用名未发现名称缺口，但未执行闭包，不证明接收对象或全部运行分支正确。
原版解析器在私有映像中使用宿主内存、I/O及记录式VM写入钩子；不是自然启动、
完整原版VM、人物或像素验收。本轮游戏源码未改，不扩大同类零差异录像矩阵。
后续仅为未接入路径、具体差异及相关代码变更补必要验证；未测路径保留未验证状态。

复现依赖：先构建生产对象，再运行以下命令。名称辅助扫描复用原有
`artifacts/mamizou-spellA-original-wine/effective-callback-routes-final.json`的468项
原版编译资源索引并逐项验证哈希；该历史实验索引不随本次新增文件打包。
输出目录须为尚不存在的artifacts子目录。临时对话原文/行流在审计结束后回收，
本次仅保留7个文件18,814字节，没有图片、整套资源副本或新录像。

```powershell
cmd /c tools\build_native_story_function_audit.cmd
python tools/audit_native_story_function_calls.py --game D:\Touhou-project\Game\th155-1.21b --assets build/prepared-resources --output artifacts/story-function-calls-new
```
2026-12-11 BGM运行时操作失败处理现2/2（100%），见
`evidence/native_music_buffer_failure_20261211.json`。流式播放器原版56a8a0/56a8c0
忽略Play/Stop结果，56aa10忽略SetVolume，后台完成56b1e9同样忽略Stop结果。
原生此前这些check会抛异常或令后台线程记录永久failure；现保留后续操作。
修正流式对象夹具布局后，旧实现负控制退出6，新实现8步组件对照通过，其中
6次返回E_FAIL/DSERR_BUFFERLOST；覆盖渐隐完成停止以及最终释放。原版只在
私有映像执行短函数，COM缓冲是受控记录器，不修改原版指令或磁盘。
两次夹具崩溃及审计记录保留；仅一次游戏候选修改，没有三轮失败游戏修改。
真实静音设备的循环、暂停/恢复和后台渐隐现有回归通过，VS2015 U3 190024210
x86生产重建通过。创建、上传及游标查询失败处理未改。缓冲游标在失败组件中
保持静止，因此不推及真实停止失败后的环形缓冲进度、混音或声卡故障自然流程；
请求侧playing诊断及原有音量缓存也不作为设备成功证据。不新增长录像/图像。

```powershell
cmd /c tools\build_native_music_failure_test.cmd
build\native\music-failure-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_native_music_test.cmd
build\native\music-device-test.exe
cmd /c tools\build_delivery.cmd --jobs 4
```
2026-12-11 BGM写入游标与环形补充现2/2（100%），见
`evidence/native_music_write_cursor_20261211.json`。原版56d59c请求
GetCurrentPosition(NULL,&write)，原生此前取的是play游标。现改为write，并按
56d59f..56d5c9的环形偏移区间补充16KiB块；删除按播放/停止请求禁止补充的门控。
仅换游标仍会在游标回退时误判整圈，负控制在write=8192时多补8块；现一并修复。
原版短函数和实际原生消费者在15个边界/绕回/回退检查点的整环PCM一致，9次补充
一致，其中7次发生于Stop返回E_FAIL之后。受控解码器提供合成PCM，不声称原版
Vorbis解码、线程时序或可听混音一致。loops诊断现统计已解码PCM的循环跨越，
与GetPos同属预读侧，不再用可能回退的硬件游标累计推断可听循环。
上一项8步/6次失败回归及真实静音设备暂停/恢复/后台渐隐回归均通过，VS2015 U3
190024210 x86生产重建通过。夹具预加载计数误用“两次上传”的失败及修正保留；
仅两轮游戏候选修改，未达到同一差异三轮失败阈值。旧证据哈希保留为历史构建。
原版只读，没有新资源bank、录像或截图。

```powershell
cmd /c tools\build_native_music_cursor_test.cmd
build\native\music-cursor-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```
2026-12-11 音频缓冲描述差异现2/2（100%），见
`evidence/native_sound_buffer_description_20261211.json`。原版43d970是SE与BGM
共用的创建函数，固定flags=0x18088；原生两处原为0x18080，现补齐
DSBCAPS_LOCSOFTWARE。原版也含GLOBALFOCUS，本轮没有修改焦点行为。
私有原版映像的创建描述与实际原生BGM加载的完整DSBUFFERDESC及PCM格式一致。
记录器在创建入口返回E_FAIL以避免分配/QueryInterface；该结果不是失败路由
等价或实际原版声卡分配验收。SE同一flags表达式已修，真实静音两路缓冲加载
通过；未替换/注入NativeAudio的工厂。BGM真实静音循环、暂停/恢复及后台渐隐
回归通过，VS2015 U3 190024210 x86生产重建通过。只用一次游戏候选修改。
这不证明当前系统听感曾有差异或混音已一致；打开失败/替换契约仍待确认，未据
本轮结果改动。不新增资源bank、录像或截图。

```powershell
cmd /c tools\build_native_sound_description_test.cmd
build\native\sound-description-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```
2026-12-11 BGM资源表外路径失败返回现2/2（100%），见
`evidence/native_music_open_failure_20261211.json`。原版公开Open56a4d0在内部
Open失败时于56a65d返回false。原生适配器此前对music-files表外路径直接throw，
现返回false；已有播放器不替换。组件执行真实当前原生VM、生产audio_host以及
与原版逐字节相同的sound.nut：新对象未知打开、已打开对象失败重开、原版
PlayBGM/PreLoadBGM失败及恢复成功均通过，有效MusicLoad/Play请求各2次。
原版短函数检查把私有映像56a680改跳到失败夹具，公开失败分支保持原样；不声称
原版解码器、资源I/O或自然缺失文件流程也已执行。原生组件用固定PLAY状态跳过
成绩写入，不是录像或自然UI流程；未连接实际音频消费者/声卡。已声明但损坏或
缺失的预处理文件仍保留原有诊断，本次仅修正资源表查找失败。
资源生成器新增audio_host源哈希，13,470项资源/附加文件检查通过。生成资源、
runtime/assets、共享worker已仅替换audio_host及清单，旧脚本/清单保留在各自
resource-history，没有整套资源复制。当前清单SHA-256为
ad90b433aee51da22990f241e2d30ff68b2f5df7efa28450bedc2bddb0f93402。
复用3ef3fb1的VS2015 U3 190024210 x86生产EXE；本次只改运行脚本，无需重编译
生产C++。夹具补齐NativeAudioPlay前的失败保留，仅一次游戏候选修改。

```powershell
cmd /c tools\build_native_music_open_failure_test.cmd
build\native\music-open-failure-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe F:\CODE\th155\th155_native\build\prepared-resources F:\CODE\th155\th155_native\src\audio_host.nut
```
2026-12-11 本地键盘轮询契约现2/2（100%），见
`evidence/native_keyboard_poll_20261211.json`。NativeInputHost.Active是物理输入与
旧mask适配器之间的选择标志，非窗口焦点；保留其含义。实际键盘路径按原版
43b84a初始化Acquire一次，43b850先GetDeviceState，仅失败时Acquire并清空
全部256字节；成功且任一Alt字节非零时清除Enter。此前原生每帧先Acquire、
忽略失败后的部分写入、未屏蔽Alt+Enter。现去掉正常帧多余Acquire及预清零。
旧实现6步中4份按键状态、全部6份调用顺序不一致；单次修改后6/6完整256字节
和GetDeviceState/Acquire序列一致。独立失焦guard检查保持物理provider并返回零键。
测试编译实际native_input.cpp，只在测试翻译单元替换DirectInput工厂及前台窗口
查询；原版短函数用私有全局COM记录器，不改原版指令。未读取/操作实际键盘或
桌面焦点，不代表完整原版激活流程、真实热插拔或所有设备已验收。手柄路径未改。
VS2015 U3 190024210 x86生产重建通过，脚本与资源清单仍为ad90b433开头的版本。

```powershell
cmd /c tools\build_native_keyboard_poll_test.cmd
build\native\keyboard-poll-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_delivery.cmd --jobs 4
```
2026-12-11 手柄阶段三项清单现1/3（33.3%），见
`evidence/native_directinput_pad_poll_20261211.json`：普通DirectInput转换已通过；
XInput路由、系统接入与必要回归两项待办。原生此前直接输出原轴值，现按原版
前60次成功读取持续更新六轴基准，之后扣除基准；换用80字节DIJOYSTATE，按
GetCapabilities的按钮数保留原始字节，修正POV轴在四个正方向处的区间判断。
轮询先Poll，仅Poll失败时Acquire；GetDeviceState只有S_OK才接收，其余清零。
旧实现72步仅1份完整64字节状态相同，调用顺序全部不同；单次修改后72/72状态及
调用序列相同，包含60次基准采样、POV边界、Poll失败及E_FAIL/S_FALSE读取。
键盘6/6回归及VS2015 U3 190024210 x86生产重建通过。测试编译实际NativeInput，
工厂/COM/前台窗口查询均是受控夹具；原版只替换XInput IAT为未连接的提供者并
设置私有全局数组，没有改原版指令。不涉及真实手柄、热插拔、完整初始化或UI。
本次能力字段取12按钮、输出全32字节比较，不推及超过32按钮的设备。原生原有
device-wide轴范围设置尚待复查，不能由本项称原版逐轴属性枚举或XInput已完成。

```powershell
cmd /c tools\build_native_pad_poll_test.cmd
build\native\pad-poll-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```
2026-12-11 手柄三项清单现2/3（66.7%），见
`evidence/native_xinput_routing_20261211.json`。新增匹配原版的XInput9_1_0路径：
WMI PnP标识识别对应DirectInput产品、按可用槽位路由、六轴/扳机/方向与十按钮
转换、断开清零且保留编号、发现新槽位时先追加零状态下一更新采样。原版代理
安全设置失败后仍枚举、VID/PID缺失默认零的分支亦保留。不是强制所有手柄走DI。
旧源码在同一受控XInput输入下仍读DI、轴值0而原版-1000；新源码8个单槽状态及
1个双槽状态完整64字节和查询顺序一致，XInput项无DI读取/Poll。WMI分类器11个
受控正常/失败场景的结果、关键COM参数及CoUninitialize次数均与原版一致。
普通DI72/72、键盘6/6回归及VS2015 U3 190024210 x86生产构建通过。新增依赖是
SDK的Xinput9_1_0、ole32及oleaut32库；XINPUT9_1_0.dll与原版导入相同。
轮询原版不改指令；分类组件在私有映像替换COM/OLE导入并钩住两处CRT文本助手，
分类器主体保持不变。组件未访问真实WMI、手柄或焦点。新槽发现的原版动态分配
路径没有执行；第二个原版槽位显式配置后才比较映射状态，不宣称原版自然热插拔。
最终“系统接入与必要回归”仍待办，包括逐轴属性初始化和原版系统设备/菜单接线；
不能由此宣称真实设备、自然UI或整个Goal完成。

```powershell
cmd /c tools\build_native_xinput_poll_test.cmd
build\native\xinput-poll-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_native_xinput_classification_test.cmd
build\native\xinput-classification-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```
2026-12-11 手柄阶段仍2/3（66.7%）；最后接入项中的逐轴初始化差异已修，见
`evidence/native_pad_axis_initialization_20261211.json`。原版EnumObjects按DIDFT_AXIS
枚举，43c320用DIPH_BYID和对象dwType设置-1000..1000。属性失败仅结束轴枚举，
43c0a6外层不因其返回丢弃设备。原生此前用DIPH_DEVICE一次设置且失败就移除。
三项受控组件对照现通过：三轴成功、第二轴失败停止枚举且保留设备、纯按钮设备。
原版回调完整24字节DIPROPRANGE与实际NativeInput枚举回调请求一致；原版外层
保留设备的依据是调用点静态证据，没有执行原版完整设备枚举。无原版指令修改。
普通手柄72/72及XInput状态/顺序回归、VS2015 U3 x86生产重建通过。夹具未读取
真实设备/输入/焦点，不推及全部驱动属性；正常菜单和对战接入仍待验收。

```powershell
cmd /c tools\build_native_pad_axis_test.cmd
build\native\pad-axis-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```
2026-12-11 本地手柄有限阶段现3/3（100%），汇总索引
`evidence/native_controller_stage_20261211.json`逐项保留原版/原生组件和版本边界。
最终接线验证复用已有2778帧冷启动输入，通过真实NativeInput转换及生产VM，
每帧键盘256字节+手柄64字节均与冻结输入完全相同，共888,960字节。流程完成
键盘与手柄以[-1,0]分别选人、进入对战、退出并返回标题（演员清理为0）。
随后追加16更新，在标题接入第二个XInput槽位，模拟断开/重连；原版input.nut
系统任务实际纳入新设备，GetLastDevice=1、上下输入和标题光标移动均见证。
没有往VM写设备/演员/胜负状态；只提供受控SDK输入。观察器复用已有固定16ms
时钟、关闭字体绘制序列化的脚本，因此是无窗口正常启动/菜单/对战逻辑，不是
GPU画面或原版自然过程新对照。原版系统模块已有动态添加设备任务，无需改写。
共享worker私有文件、原始fixture全部恢复；未复制整套资源或2778帧输入文件，
只引用其哈希。XInput夹具抽出共用头后组件回归通过。生产C++复用9773159的
VS2015 U3 190024210 x86构建，本次仅新增接线验证及证据。
真实WMI/物理驱动、实际拔插及所有设备组合仍未验收；上述3/3只覆盖列出的有限
阶段，不是完整人物、本地系统或整个Goal完成。后续恢复实际行为缺口，不展开
更多相近零差异手柄矩阵。

复现需要保留的历史输入/观察器
`artifacts/system-menu-input-independent-join/{entry.nut,physical.bin,plan.json,report.json}`。
工具默认使用这些不可变输入、profiles/default及共享worker，不创建整套资源目录。

```powershell
cmd /c tools\build_native_controller_flow_test.cmd
python tools\check_native_controller_flow.py --output artifacts/NEW-controller-system-flow
```

2026-12-11 存档有效流附加字节兼容性阶段2/2（100%），见
`evidence/native_savedata_suffix_20261211.json`。原版54cde0按头部声明长度交给
433060解压，54c680读到表终止键后即结束，不要求文件、压缩流或解码表恰好耗尽。
原生三处额外检查导致三种带后缀的有效存档返回false；解码表后缀还会在已经修改
目标表后报失败。现按声明长度读取、允许deflate剩余输入及表终止后的字节。
原版加载器、原版解压器及原版表解析实际执行；文件传输、堆、VM及表对象包装为
宿主适配。有效文件/三类后缀/文件不存在五例，原版与原生返回和目标值均一致；
实际生产th155-input.exe亦通过，既有五例递归合并/文件打开失败回归通过。
这是组件和实际C++文件加载调用证据，没有新增自然菜单、Present或像素验收。
任意损坏压缩、截断记录、失败回滚及资源管理器选项true仍不能据此宣称完成。
VS2015 U3 190024210 x86及既有浮点选项重建通过。新增捕获42文件42,642字节，
没有完整资源库或逐帧图像。整个Goal及猯藏自然回调待验项仍未完成。

```powershell
cmd /c tools\build_native_savedata_merge_oracle.cmd
python tools\check_native_savedata_suffix.py --output artifacts/NEW-savedata-suffix --driver bin/th155-input.exe
```

2026-12-11 录像头部兼容性阶段2/2（100%），见
`evidence/native_replay_header_compatibility_20261211.json`。原版5692a0读取整段
声明的头部，4715dd..471650调用433060解压、54c680读取表；三者实际执行确认
头部尾字节、元数据尾字节及解码缓冲区大于实际数据均可接受。原生额外要求三处
长度恰好相等，导致有效录像被查询、列表及Load同时拒绝。现允许这些情况，并在
Load读取轨道数量前跳到整段头部的结束位置。Python录像解析工具有同类额外限制，
也按原版组件结果修正。7例查询/加载/枚举及生产可执行文件均通过：4种有效头部，
错误标识、错误版本、文件不存在三个拒绝对照；存档后缀五例必要回归通过。
验证器先修过一处问题：原版表读取器在末端会扩容，原先测试缓冲区适配器却直接
abort；实现保留内容的扩容后，才取得有效原版对照，再修改游戏。游戏候选只有
一轮且通过，未达到三轮失败阈值。失败夹具记录保留，不计游戏差异或验收通过。
自然接入只新增一次：原有358字节录像组合三种头部变化，保持两条1046更新输入
不变，冷启动经标题/录像列表/播放/返回完成2653更新，96条流程事件与原有基准
一致。复用旧观察器及物理输入，没有复制资源库、输入流或保存逐帧图像；共享
worker的私有配置、入口及录像都恢复。原版组件的文件/堆/VM为宿主适配；自然
流程是原生无GPU过程，没有新增原版完整流程、Present或像素对照。任意损坏、
截断、奇数轨道及回滚行为未由此覆盖。VS2015 U3 x86既有浮点选项重建通过。

```powershell
cmd /c tools\build_native_savedata_merge_oracle.cmd
python tools\check_native_replay_header_suffix.py --output artifacts/NEW-replay-header --driver bin/th155-input.exe
python tools\check_native_replay_header_natural.py --output artifacts/NEW-replay-header-flow
```

2026-12-11 秦心第一张符卡旧蓄力目标核对2/2（100%），见
`evidence/native_kokoro_spell_contract_20261211.json`。旧情绪证据把
spellA_Charge非零列为未验条件，但当前原版data/spell/kokoro.csv第一行实际是
id1000、Spell_A_Init、func空字符串、SP1200；没有配置旧Spell_A_Func。原包全部
468个有效编译资源中保留该函数定义，但没有对该名称的PREPCALLK/GETK读取。
因此不得为了制造非零计数而额外接上该函数。此结论只约束当前可选符卡配置，
不排除任意动态拼名、外部脚本或改表调用，也不是整个秦心已完成的声明。
本轮新增5736更新正常VS输入：自然攒SP、宣言、情绪2→0→1，再实际进入4000
释放第一张符卡并返回标题。charge始终0、aura始终null。最初控制器错要求charge
达到3，其报告保持failed；没有据此修改游戏。原先输入策略差异保存在该捕获的
controller-candidate.diff，冻结输入和观察器也保留；错误目标未添加到常驻控制器。
专用核对工具独立读取原包符卡表/编译脚本、绑定捕获及当前版本，复用旧原版与
原生各1328个零值观察；这些旧原版观察仅覆盖普通情绪流程，并不是新符卡流程
的原版配对。新增捕获13文件5,143,791字节，没有整套资源库或逐帧图像。
此证据修正此前“必须做出非零旧蓄力”的待办解释，不添加原版未配置的行为。
其他情绪消耗、命中/防御/取消、搭档和符卡组合仍按实际触发条件保留未验边界。

```powershell
python tools\qualify_native_kokoro_spell_contract.py --output evidence/native_kokoro_spell_contract_20261211.json
```

2026-12-11 键盘协作标志修复2/2（100%），见
`evidence/native_keyboard_cooperative_flags_20261211.json`。原版43b7f0初始化中
43b830..43b83b传0x16（FOREGROUND|NONEXCLUSIVE|NOWINKEY），原生漏掉NOWINKEY，
传0x06。现补齐键盘标志；手柄配置不变。原先测试的cooperation模拟器只接受
原生已有0x06，无法发现这处差异；改为记录原版完整初始化和实际NativeInput的
SDK请求后，修复前22对6、修复后22对22。窗口、数据格式、初始化Acquire亦一致，
原有6次完整256字节键盘状态及读取/重获顺序回归通过。VS2015 U3 x86生产构建、
复用2778更新的冷启动菜单/对战/返回接线回归通过。这里使用受控SDK，不宣称
已实测Windows键或系统开始菜单；失焦时整个输入服务的行为继续单独核对。

2026-12-11 手柄初始化顺序/失败处理阶段2/2（100%），见
`evidence/native_pad_initialization_order_20261211.json`。原版43bfe0先CreateDevice，
再SetDataFormat、SetCooperativeLevel(0x05=FOREGROUND|EXCLUSIVE)、GetCapabilities、
逐轴EnumObjects。原生此前先能力/轴枚举、再格式/协作，并使用0x06，设置失败则
丢弃设备；CreateDevice失败还会继续枚举。现恢复原版顺序、标志和两种失败处理。
四例原版前半段SDK请求与实际NativeInput初始化比较由0/4变4/4：正常双设备、
格式失败、协作失败、首设备创建失败停止后续尝试。最后一例原版失败返回实际
执行，其余执行到逐轴初始化后跳到原版收尾；43c8c0能力存储为宿主适配，后续
名称/持久容器/XInput分类未在这份原版前半段实验中执行。不能据此声称所有真实
驱动都能成功Acquire。原生拒绝设置后保留设备的分支与SDK调用顺序已验证。
必要回归通过：轴属性3例、普通DI手柄72完整状态及调用顺序、XInput8单槽+1双槽。
VS2015 U3 190024210 x86既有浮点选项生产重建通过。新捕获5文件4,625字节，没有
资源库或逐帧图像。没有重复正常菜单长流程或增加原版GPU/像素验收声明。
窗口失焦仍待独立核对：43d390本身无条件调用键盘/手柄叶函数，尚不能仅据此
推断整个原版应用在后台的调度；不要把本次初始化修复当作失焦行为已完成。

```powershell
cmd /c tools\build_native_pad_initialization_test.cmd
build\native\pad-initialization-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
```

2026-12-11 输入失焦阶段2/2（100%），见
`evidence/native_input_background_20261211.json`。原生此前在前台窗口不等于游戏
窗口时直接清零所有设备并返回，跳过DirectInput重获及XInput查询/发现。现删除
此额外门槛，失焦键盘/普通手柄由原版同样的FOREGROUND协作设置和SDK读失败处理，
XInput继续采样。原版输入任务注册43b709..43b712，更新43d390调用键盘与手柄；
隔离原版进程的IAT观察器转发XInputGetState参数、输出与返回值，不改VM/输入值。
Xvfb中前台→后台→前台三阶段均实际完成，约1.5秒后台区间仍观察376次SDK查询。
第一次原版夹具漏建注入就绪标记，第二次只有XSetInputFocus不足以让Wine重新
激活游戏；两次保持failed。补上标记及仅在私有虚拟显示中的普通点击后，第三次
完整通过，没有删掉恢复前台这一阶段。不是实际Windows桌面或真实手柄操作。
完整原版43d390及实际NativeInput的五步受控比较由2/5变5/5：前台、后台、后台
断开、后台重连、恢复前台；全256键盘字节、64手柄字节及SDK顺序均一致。键盘旧
测试的“后台必须跳过SDK”断言没有原版依据，已改成原版失败读/Acquire/清零对照。
必要回归通过：键盘、轴设置、初始化四例、普通手柄72步及XInput路由。复用2778
更新冷启动接线，再模拟失焦16更新，第二槽位发现、断开重连、标题光标移动通过。
原版worker的11条私有路径及原生worker全部恢复。VS2015 U3 x86生产构建通过。
真实Windows驱动/手柄、最小化、挂起及任意焦点竞争不由本有限阶段推及；没有
原版实际手柄按键驱动菜单、GPU或像素对照。后续继续录像/存档异常和本地系统边界。

```powershell
cmd /c tools\build_native_input_focus_test.cmd
build\native\input-focus-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe
cmd /c tools\build_retail_input_focus.cmd
```

2026-12-11 存档校验尾部兼容阶段2/2（100%），见
`evidence/native_savedata_integrity_20261211.json`。若完整类型表已解出，原版
54cde0在54cf20忽略433060解压返回值，即使zlib校验和错误或缺少最后一个
校验字节，仍合并表并返回true；此前重建版要求Z_STREAM_END，返回false并保留
旧值。现移除此额外限制，仍保留类型读取边界及inflate初始化失败处理。
原版组合函数与重建版四例（正常、校验错误、校验截断、缺失文件）配对通过，
实际生产EXE四例及嵌套合并五例回归通过。私有损坏system.dat自然冷启动2778
更新完成启动、选人、对战、返回标题；463状态行和34流程事件与正常存档基准
完全一致，私有文件恢复。原版函数配对使用文件/堆/VM适配器；没有新增完整
原版进程启动对照或像素验收，不推及任意损坏类型记录。VS2015 U3 x86生产
构建通过。证据不复制资源库或逐帧图像。

```powershell
python tools\check_native_savedata_integrity.py --output artifacts\<new-case> --driver bin\th155-input.exe
python tools\check_native_savedata_boot.py --output artifacts\<new-case>
```

2026-12-11 录像校验尾部兼容阶段2/2（100%），见
`evidence/native_replay_integrity_20261211.json`。原版4715eb元数据链以及
568c10轨迹读取在568eaa忽略433060返回值；完整数据已解出时，损坏或缺少
校验字节不影响其加载。原生file_block此前因uncompress非Z_OK而拒绝，现按
原版单次Z_NO_FLUSH解压，保留声明长度的初始化输出。六例正常/头校验坏或短/
轨迹校验坏或短/两者皆坏，由1/6变6/6；缺失文件仍拒绝，已有七例合法尾部及
签名/版本负例回归通过。原版完整轨迹解析函数本体执行，文件/堆/VM及轨迹
所有权、vector分配使用适配器，没有宣称原版shared_ptr生命周期等价。
生产EXE同例通过，修改既有小录像的三个校验尾字节后，正常冷启动进入录像菜单、
播放及返回2653更新通过，96流程事件与未损坏基准完全相同，worker恢复。
Python replay_info保留严格校验作为诊断工具；损坏流兼容以C++运行时配对为准。
没有原版新进程/GPU/像素对照，任意损坏主体、奇数轨迹长度、旧录制器失败后
状态等仍需独立证据，不能由本项推及。没有资源库或逐帧图像复制。

```powershell
python tools\check_native_replay_integrity.py --output artifacts\<new-case> --driver bin\th155-input.exe
python tools\check_native_replay_header_natural.py --output artifacts\<new-case> --checksum-errors
```

2026-12-11 BGM游标查询失败阶段2/2（100%），见
`evidence/native_music_cursor_failure_20261211.json`。原版56d580在56d59c调用
GetCurrentPosition后直接消费写游标，不测试HRESULT；NativeMusic此前会抛出
异常，后台查询失败还会永久记录failure，使后续事件失败。现移除此额外门槛，
继续轮询/补充。受控COM在E_FAIL和DSERR_BUFFERLOST时仍提供有效游标，原版
函数与真实原生音乐consumer十五步、九次增量补充和完整ring PCM一致，恢复
S_OK后正常；两次20ms保持使后台worker也实际运行。正常游标十五步、八步
播放/停止/音量失败及释放回归、静音真实DirectSound SE和BGM循环/暂停恢复/
渐退回收组件均通过；既有编译器生产构建通过。查询次数由线程调度决定，不
作为逐次时钟等价。真实驱动失败不写输出时，原版局部值未初始化；原生置零
避免未定义读取，本项不声称此类输出像原版。没有真实拔插或自然流程/像素
对照，创建、上传、运行时Lock/Unlock失败仍是独立合同。无资源库复制。

```powershell
cmd /c tools\build_native_music_cursor_test.cmd
build\native\music-cursor-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe --cursor-failures
```

2026-12-11 录像早期失败旧状态阶段2/2（100%），见
`evidence/native_replay_failure_state_20261211.json`。原版568c10持有两条已有
轨迹，夹具预设游标2，连续遇到缺失文件、错误签名及错误版本时都返回false，
录制器对象、元数据缓冲、轨迹字段及轨迹字节不变。原生同三条原始API路径
返回null，Snapshot保留，下一输入仍是第三帧[4,3]；重新加载有效录像后从
[1,0]重新播放，实际生产EXE结果相同。无需修改运行时代码。
初版验证器误把手动Next当作自动设备回调，预期active计数2/1；Next只移动
cursor，已修正为0/0并保留首轮failed证据，没有为测试去改游戏。原版调用
用文件/堆/所有权适配器，并非自然播放；本项不推及userdata门面、菜单弹窗、
中途损坏回滚、像素或任意异常输入。继续保留这些范围区别。

```powershell
cmd /c tools\build_native_savedata_merge_oracle.cmd
python tools\check_native_replay_failure_state.py --output artifacts\<new-case>
```

2026-12-11 BGM运行时缓冲提交失败阶段2/2（100%），见
`evidence/native_music_unlock_failure_20261211.json`。原版56d580在56d649
调用Unlock后忽略HRESULT并推进解码位置；原生此前抛异常并可能永久停止音乐
worker。现仅运行时补充按原版忽略Unlock返回，初始化预填仍保留既有检查，
Lock和设备创建处理未由本证据更改。十五步中七次E_FAIL/DSERR_BUFFERLOST
提交失败时，原版及原生九次增量补充、偏移及完整ring PCM一致；随后恢复成功，
后台线程也运行。游标失败/恢复与正常游标回归、静音真实设备循环/暂停恢复/
渐退回收、VS2015 U3 x86生产构建通过。受控Lock始终提供有效内存，不宣称
真实设备会播放失败提交的数据，也不推及Lock失败、驱动拔插或原版混音时钟。
没有资源库/逐帧图像复制。

```powershell
cmd /c tools\build_native_music_cursor_test.cmd
build\native\music-cursor-test.exe D:\Touhou-project\Game\th155-1.21b\th155.exe --unlock-failures
```

2026-12-11 真实Windows设备拔插/默认音频切换验收按用户“先跳过”暂缓，见
`evidence/native_hardware_deferred_20261211.json`。只有PnP初步盘点，不把Xbox
虚拟总线当已连接实物手柄；未禁用设备、改系统默认输出或安装驱动。模拟SDK
及静音真实DirectSound组件通过不替代这批实物验收，四项接受数仍为0/4。

2026-12-11 群友replay_181158.rep核对3/3，见
`evidence/native_mamizou_friend_replay_20261211.json`。1551210，猯藏/铃仙对CPU
天子/布都，10780更新、第一符卡，哈希4dbe41e4...57b8e6d67。原生与隔离原版
都完整播放并返回，三次施放在2985/5450/9589；原版绑定期间无受击形状、资源
保持4。没有自然回调触发；按用户要求不再阻塞主线，等待真正的新触发证据，
10/11不改成11/11，也不宣称所有强制伤害都不可能。
首轮异步读取在9452处spell_time读到-1、原生-2（原生9453为-1），保留failed
比较。原观察器只检查首尾count，可能读到同一次更新的中间态；新增可选
--stable-snapshots，两次独立读取相隔2ms完全相同才接受。重播排除6481次变化
读，2278角色行、43282队伍类型值及901个狸子/复活状态样本无差异，305绑定样本。
重播未采到9452，不能声称单点已修复，继续记录采样疑点。资格工具原任意3500
样本门槛不适合更稀疏稳定读取，改为非空配对+完整原版返回+三次实际施放，
明确只比较捕获范围；旧门槛failed报告保留。游戏实现候选0，不改计时器消差。
原版外部只读轮询，无注入/VM调用/时钟替换/像素；原生与原版worker均恢复。

2026-12-11 用户明确要求直接删除“开大掉狸子”检查项。当前猯藏资源/受击路径
清单已移除actor-definition170/function334，剩余10/10（100%），见
`evidence/native_mamizou_spellA_requirement_removed_20261211.json`。这是验收
范围删除，绝不是自然回调成功，也不是完整猯藏验收。已有兼容实现及所有历史
捕获保留，移除前两个清单快照在artifacts/mamizou-spellA-requirement-removed。
不再为本Goal寻找触发、要求群友重录或跑普通攻击试验；第二份replay_184747
已保存原生播放结果，不再为此项追加原版实验。后续人物/本地行为继续推进。

2026-12-11 神子普通灵异抓取披风两种选择2/2（100%），见
`evidence/native_miko_mantle_choices_20261211.json`。两份独立冷启动各2994更新，
正常双设备输入使对手选择0/1，实际style分别1/2，styleTime1000、一个时间光环，
保持至少180更新并返回标题清空对象。生产GPU冻结输入的全部状态/事件一致，
无缺失图像；各实际保存1172更新录像，隔离原版完整播放/返回，两例166/198
个原版style/time/光环数/选择/左右随机手势样本与原生一致。源脚本直接读原包，
与当前prepared四份神子脚本相同。没有修改游戏行为、像素对齐或完整神子声明。
最初控制器错误等待1000自动过期：原版仅在0<time<1000倒计时，1000为普通选择
哨兵；第二次同场两选择/方向判定错误，均保留failed。最终分开冷启动按原版输入
极性选择。资格工具一度用“只在改变时输出”的事件测180更新，已改用每六更新
常规状态，初版failed资格报告也保留。没有改游戏制造通过，游戏候选0。
原版只读异步稳定采样，不代表同一Present/全帧；低于1000计时、LastWord消耗、
换人及其它招式另算。两工作区的私有文件均恢复，无资源树复制。
原版启动器现已内置相同shell模板，不再依赖旧artifacts里的run.sh；已完成捕获
的旧runner.py冻结并保留。

2026-12-11 神子当前第三符卡披风消耗3/3（100%），见
`evidence/native_miko_third_spell_mantle_20261211.json`。原包miko.csv第三项
id1002、Spell_D_Init、SP1000；原脚本根据已有披风走4031，否则4030，然后将
styleTime置零、SetMantType(-1)。无披风、style1、style2三个独立正常输入流程
各5112/4230/4230更新，正常攻击攒气/宣言/释放，无数值修改。无披风例自然经历
一回合转换后释放；两种已有披风则在原回合消耗。生产GPU冻结状态/事件相同、
无缺失图像；各导出3174/2292/2292更新真实录像，原版完整播放并返回。
三个捕获分别221/209/222个共同count，所列角色/队伍18256个值及神子披风状态
无差异；原版4030/4031样本25/26/27个，style/time均清零。坐标按原生Squirrel
tostring六有效数字比较，其它所列值直接比较；不声称全部类型槽或全帧、同一
Present、像素、整个人物完成。源码只增加验证接线，没有游戏实现候选或改动。
两工作区均恢复，无整套资源树/逐帧图像。按用户最新要求：接着处理剩余已列
本地异常路径，完成后停止，不再展开人物分支。

2026-12-11 本轮本地异常收尾3/3（100%），见
`evidence/native_local_errors_closeout_20261211.json`。有限清单是坏存档、严重截短
录像头、启动后截图目录消失；不代表任意损坏输入、全部本地异常或全游戏完成。
唯一游戏修复在`src/native_replay_vm.cpp`：LoadTable采用原版54ceae的零初始化
0xfa000解压缓冲，并忽略一次inflate返回值；缺失字段为零、未知标签按初始化
null处理、bool非零即true。空文件、短文件、无效zlib、未知标签、缺终止、部分
整数及非标准bool等11例与原版54cde0/54c680的返回、默认值和随后有效加载相同。
原版组件仍使用宿主文件/堆/VM接口，未把它当自然启动。生产EXE也跑同11例；
现有嵌套存档合并/引用身份及正常录像/后缀/负例回归通过。原编译器VS2015 U3
190024210 x86、165个编译单元，浮点strict及既有单文件fast例外保持。

自然流程分别启动原版和当前生产GPU EXE，均从空system.dat/score.dat进入标题，
在录像菜单看到三份无有效header的坏文件和有效phase1.rep；选中有效文件后
完整播放1046更新并返回。三个坏头及缺失文件的原版568c10检查确认失败仍保持
旧录像缓冲/游标；native继续消费及有效重载也匹配，无需修改录像实现。
两边均在标题实际运行后移走私有ss目录、触发PrintScreen错误弹窗，确认后恢复
原目录，第二次保存1280x720 PNG，原有截图不变。仅保存两张必要恢复截图，
不声称两者同一Present或像素匹配；Wine1252与本机932分别按实际码页核对同一
原始日文MessageBoxA字节。游戏截图实现无需修改。

本轮先审计了验证器：stderr可能缓冲，不能靠日志到达时间移目录，已改私有
文件握手；文件浏览器all包含坏文件，拒绝的是header而不是文件条目；本机
错误框的唯一按钮id为2，旧helper硬发IDOK1不能关闭，已按自有PID和实际按钮
处理。失败尝试保留。游戏候选仅一轮且未失败，不存在三轮失败后继续盲改。
两个共享有锁工作区的私有配置/存档/录像及截图目录已恢复，无新整套资源树。
最新两个阶段：神子当前第三符卡3/3，本地异常3/3；按用户要求停止，后续不自动
展开新人物或硬件验证。真实设备拔插仍由用户跳过；已移除的狸猫开大掉落检查
不恢复为待办。历史异步定时观察不构成这三项自然交互的失败或同帧验收声明。

复验入口（使用新输出目录，先恢复共享资源和构建原编译器）：
```powershell
python tools/check_native_savedata_malformed.py --output artifacts/NEW-save --driver bin/th155-input.exe
python tools/check_native_replay_malformed.py --output artifacts/NEW-replay
python tools/check_native_local_error_flow.py --output artifacts/NEW-native
python tools/check_retail_readonly_replay.py --replay artifacts/savedata-merge-final-natural/assets/replay/phase1.rep --output artifacts/NEW-original --container th155-main-local-error-new --timeout 100 --empty-profiles --invalid-replays artifacts/replay-malformed-closeout --screenshot-missing-dir --stable-snapshots
python tools/qualify_native_local_errors.py --savedata artifacts/savedata-malformed-production --replay artifacts/replay-malformed-closeout --native artifacts/local-error-flow-native04 --original artifacts/local-error-flow-original --output evidence/native_local_errors_closeout_20261211.json
```
`check_native_local_error_flow.py`固定使用保留的1046更新phase1及坏头夹具目录，
只生成一份输入和少量脚本；缺这些本地输入时应取回对应原始录像/夹具，不能
恢复战斗内存来替代。原版工具需要本机既有离线Podman镜像cc7f941f1a2d。

本轮本地异常全部尝试与回归共181个文件、6256069字节；最终四份捕获75个文件、1951513字节。未清理既有证据。


2026-12-11 原生接口与渲染路径有限排查6/6（100%），见
`evidence/native_runtime_routes_20261211.json`。六类为原生绑定、独立动画控制器、
PAT图层、内嵌EFT、舞台模型/材质及UI传输；这是排查完成数，不是全游戏还原率。
468份生效原版closure中的字面调用名与源码、原EXE字符串比对后，筛出20项原生
导出候选：8项网络相关排除，6项由图形适配器和C++渲染循环承担，2项字体图集
生成由现有字体实现承担，版本INI读取由固定启动入口承担，LoadPlugin定位到
标题回调17的se_trust.dll/TRUST/网络初始化支线；另2项是未证正常可达的旧工厂。
源码没有名字不自动等于漏接。没有发现已证实正常使用但未实现的新缺口，游戏
源码未改，未继续人物组合穷举。

纠正旧记录：SetCommonTrail并非完全没有调用者；usami.nut匿名函数207使用
DLOAD/PREPCALL优化调用它，父链为Shot_OkultCollectBall，向上到Shot_OkultCore。
但468份生效closure没有对Shot_OkultCore的字面读取/调用；SetTrailEffect和
SetAfterImage也未找到字面读取。因此CreateActor2DTrail和Afterimage仍是未实现、
正常入口未证两项，不能写成完成，也不为了旧定义而接上新行为。动态拼名不由
本次静态扫描排除。ActorTimeStop所在TalkActionA2也缺字面入口，未找到原生注册
名字，不根据旧剧情动作定义猜加绑定。

206份带原生纹理来源表的PAT已解析：纹理仅0/1/128，图层与混合模式均在现有
处理集合内；裁剪来源图像头为支持格式。四份当前原生UI/舞台2D PAT仅有普通
图层；选人Stencil走既有预处理UI传输，不会碰到原生动画Stencil未实现的绘制
分支。原包字面shader赋值只有两处，均为现有传输支持的1。154份现存PAT6 EFT
通过当前生产构造器的描述符/材质检查；_.eft和“なし”在原包也不存在，继续由
既有不可用门控处理。构造成功不等于每个粒子内核、时序或像素已逐一对照。

34份原版背景脚本与预处理字节相同，70个模型、5个TAK均有绑定。新增同一冷启动
生产GPU进程的stage.Load组件巡检：经正常标题/录像上下文后，受控ID调用原版
Load，逐舞台运行12更新；2653更新/2653绘制、8159次舞台网格及30次动态材质
绘制、缺失通道帧0、全部34舞台加载成功。未恢复演员或战斗内存，私有文件恢复；
这不是34条自然剧情切场、原版动态运行、同一Present或像素验收。只有已声明
组件调用，没有改人物数值、初始化方法或绘制结果。

首次证据核对被select_host.nut的源/资源原始哈希差异挡下；确认只有CRLF后，
验证器分别保留原始SHA并检查资源符合manifest及仅换行归一后相同，原failed
报告保留，没有替换生效资源或把它记成游戏失败。原工具冻结到捕获目录。
复验入口见上述evidence.commands，必须用新输出目录；复用共享Lease工作区。
本轮无游戏候选修复，未达到三轮失败审计阈值；不重跑已通过的人物矩阵。


2026-12-11 用户新录像replay_195030.rep的有限检查2/3（66.7%），见
`evidence/native_mamizou_friend_195030_20261211.json`。版本1551210，狸猫/铃仙对
圣白莲/神子，第一符卡，两路17516/17515输入词。观察器原来多加了等长限制，
现只要求两路非空；原版本身与已有录像槽契约支持不等长。游戏实现未改。
当前生产原生完整播放/返回通过，19123次物理更新；胜利流程在battle.count17514
结束，不能要求强行消费录制尾部。五次4000分别始于3540、7653、11734、14381、
16681；均无受伤状态，变身活动阶段未扣狸子库存，窗口外有真实普通扣库存对照。

原版从自然启动进入录像，外部只读稳定采样。隔离软件渲染播放较慢，350秒观察
上限只到11205；passed=false/returned=false如实保留，不称原版完整验收通过。
已经采到前两次4000共599个状态、其中368个已绑定活动窗口样本；与原生对应
动作/take/库存/恢复/绑定状态无差异。活动窗口3610..3793及7723..7906均受击框0，
生命分别恒为3308、9999，窗口外有正常掉血对照。后面三次未取得原版证据，不重跑。

直接读取原包mamizou.pat确认：4000的take1/2带0x1a000拒绝碰撞掩码，take3/4/5
所有key无hurt描述；CalcContactTestHit原脚本明确使用65536/32768/8192三个掩码。
因此新录像支持“大狸子变大后的主要活动阶段，普通碰撞攻击无法命中”的判断。
起手take0及收招take6/7有受击框，不能扩成整招从起手到结束全无敌，更不证明
任意脚本强制伤害都无效。原版/原生工作区私有文件已恢复，用户录像未改。
原先已删除的开大掉狸子验收项不恢复；本次仅核对新证据，没有游戏候选修复。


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

## 2026-12-12：ROUND 1 阶段完成，继续其他33个背景

证据 evidence/native_round1_pixel_alignment_20261212.json。首帧280→281、早段281→282、
中段300→301、后段350→351整帧RGBA零差；首帧最终构建另确认遮挡前完整背景目标RGBA零差。
原版Present0..500记录中177条已进入活动组的字幕动画时钟逐项匹配，ROUND1最后活动帧389，
390起不在组中。新建对象的渲染连接早于活动组刷新：281/381不能把原版组列表与原生注册表
直接当作同域比较；此边界由实际首帧像素、后续原始时钟和原版立即Update字节码共同约束。
没有恢复战斗状态或替换输出包，不宣称逐帧图像全穷举、真实独立时钟或全部GPU平台一致。
字幕阶段3/3。其他背景清单33项尚未验收，继续相同后端的冷流程和完整背景目标对照。
此阶段新增1779文件、277318518逻辑字节，完整资源树0；后续常量改为单容器文件。


## 2026-12-12 非对战 UI 六个已知差异

按同状态、同 Present 统计，早期加载、标题、设置、按键配置、选人返回渐变、返回标题共 6/6。
加上 OP 加载和选人主画面，正式输入程序及窗口渲染器的配对流程 8/8，1280×720 全帧 RGBA
差异与缺失绘制通道均为 0。范围限于这八个样本，详细证据见
`evidence/native_nonbattle_ui_20261212.json`。音乐室、录像浏览和练习菜单等已有记录
未作为本轮逐帧验收。没有测试联机或实体设备。

* 交互从冷进程开始，原版通过按键进入设置和按键配置，两次退出后进入双人选人再返回。
  原生复用初始种子、实测时钟和有效输入，不恢复中间脚本状态。私有文件已恢复。
* 配对检查使用隔离进程中的串行特效开关、OP 和光标访问次数及目标更新先后关系。
  1,260 次更新的页面、光标旋转和可读的位置、缩放一致，1,112 次脚本时钟读数所在帧一致。
  另用诊断版核对 4,824 次随机调用及 1,184 组用途。生产默认并行逻辑保持原样。
* 选人动画首次更新受任务表遍历顺序影响。先依据原版旋转值配对，随后才比较画面。
  前两次冷启动落后一轮，第三次旋转为 0x3eb14ac4。目标值由独立捕获的脚本字段和
  该帧第 6 号绘制的 80 字节常量一致确认。不要向渲染器写入捕获值。
  三次独立选人组件检查各有 706 个字段匹配，像素全等。组件检查恢复过状态。
* 自然任务顺序另测。原版初始种子 2107 的第 506 次更新中，正式版未重放回调次数，
  光标轨迹相同，标题 RGBA 零差。45 至 68 次更新间有 12 次 OP 读时钟的帧号不同。
  严格全程时序检查仍返回失败。该样本仅说明后续标题画面可一致。
* 另一个并行标题样本在第 425 次更新仍有 160 个 RGB 像素不同。相同正式程序、输入、
  时钟及回调顺序的两次并行对照分别有 78、83 个不同像素，绘制包间只有三条光标花瓣
  的粒子数据变化。避免固定延时、固定粒子或改动正式版的随机数分配来匹配某次启动。

正式构建优先使用 shaders 下固定的 MenuFadePS 和 MenuParticlePS。旧资源包中的渐变
字节码会把目标透明度混入输出。选人页还需先把 UV 与纹理宽高的乘积舍入为单精度，
再减去半个纹素。两处修复分别见 `evidence/native_ui_fade_20261212.json` 与
`evidence/native_ui_select_texel_20261212.json`。

从 th155_native 执行以下复核。每个输出目录使用新名称。保留同一套共享资源，完整
随机数记录在末次绘制才关闭，常量缓冲按帧打包。重新捕获的任务顺序和选人姿态可能变化。
先对照报告中的 select_poses 与原版 state-after.txt 的 script/data/6/rot。

```powershell
cmd /c tools\build_delivery.cmd --jobs 8
python -X utf8 tools/check_retail_ui_pixel_capture.py --output artifacts/NEW-ref --observer observe_ui_pixel_sequence.py --ui-trace --full-flow-rng --serial-effects --select-state
python -X utf8 tools/check_native_ui_pixel_sequence.py --original artifacts/NEW-ref --output artifacts/NEW-flow --serial-effects --replay-op-visits --replay-cursor-visits --replay-cursor-order
python -X utf8 tools/compare_native_ui_pixel_sequence.py --original artifacts/NEW-ref --native artifacts/NEW-flow --output artifacts/NEW-pixels
```

独立自然任务检查省略所有 serial 和 replay 参数。需要只检查标题时，原版用
`--ui-trace --rng-trace`，原生用 `--through rng-title`。完整时序未通过时禁止用单个
packet 的像素结果替代全程验收。现有证据中的未配对结果已保留。


## 2026-12-12 OP 任务注册与时钟复核

原版帮助栏通过 Set/Reset 自行注册，在 In/Out 中退出。已移除 menu_host.nut
提前注册的帮助栏任务。第 1、15、45 次更新的异步任务数从 3、5、14 改为
原版的 2、4、13。既有资源库只需通过准备工具更新这一份脚本和清单。

正式输入程序使用原版初始种子、按键及脚本时钟返回值，按自身顺序执行任务。
最后一次 506 更新样本中，666 次读取所在帧和 462 个 OP 状态均一致，光标旋转
仍有 449 次不同，全流程严格检查未通过。另一次启动在第 67 次更新多读一次，
其后 439 个按序号配对的读数错位。工具现另报每个更新的请求数差异，保留严格判定。
不同原版启动也有漏访或当帧正常访问的区别。不要固定补一帧延迟。

在已构建正式版的 v140 x86 环境中，可用两份带 task-layouts.bin 的既有样本复核。
专用临时 VM 只在 AddTask/DeleteTask 格式化时配对键名，正常执行遍历和删除。
两份样本共 2,099 次读取所在帧、876 个 OP 状态全部匹配。这项诊断不进入正式版。
启动至按键配置配对回归 5/5。本轮未重新验收选人和返回渐变，三次扩展流程的选人
旋转均比参考早一次更新。详见 evidence/native_op_task_clock_20261212.json。

```powershell
cmd /c "call tools\v140_x86.cmd && python -X utf8 tests/check_native_op_task_keys.py --original artifacts/ui-petal-rng-original01 artifacts/ui-tail-petal36 --output artifacts/NEW-op-keys"
```

## 2026-12-12　换人、选人动画和离线菜单的受控回归

本轮覆盖 33 个同一 Present 的 1280×720 全帧 RGBA 样本。换人和切回 4 个，标准菜单与选人 8 个，选人动画与返回 8 个，音乐室和录像弹窗路径 10 个，练习暂停、翻页和恢复 3 个。部分路径重复覆盖启动与标题。汇总见 `evidence/native_paired_ui_practice_20261212.json`。换人像素使用该项修复后的构建，最终构建另复核了 3,297 次特效随机调用。换人复现命令见 `evidence/native_tag_screen_20261212.json`。

原版在隔离工作区运行，按键进入各场景，串行派发特效。原生端从冷启动开始，配对初始种子、输入、时钟和回调访问顺序，不写回目标坐标、随机状态或粒子。选人同时比对页面计数与动画旋转。进入音乐室时横坐标会直接重置，可用仍在插值的纵坐标判断先后。两次回归的音乐室和录像路径 10 张图及随机调用均相同，6 个绘制包的字节仍有不同，包括对象编号。不能据此推断自然并行调度或内存布局完全一致。

普通 UI 使用诊断驱动产生的绘制包，由 Windows 正式版渲染。练习在 Wine/llvmpipe 与原版同环境连续绘制 1,066 帧，3 个采样点均相同。另用 Windows 驱动对照同一份 Wine 参考，暂停和翻页相同，恢复后的场景有 460,155 个 RGBA 像素不同。尚缺 Windows 原版同环境对照。练习的 CRT 轨迹和特效随机流分别比较，先前的普通 UI 采样只记录了特效随机流。

在 th155_native 目录使用已配置的资源和私有工作区。首次更新 title_host.nut 后按资源准备流程刷新 manifest 和 replay-worker。下例的输出目录需尚不存在。原版新一次启动的帧号、种子和任务顺序会变化，两端须使用同一份参考。

```powershell
cmd /c tools\build_delivery.cmd --jobs 8
cmd /c tools\build_ui_rng_trace.cmd
cmd /c tools\build_retail_ui_pixel_capture.cmd
python -X utf8 tools/check_retail_ui_pixel_capture.py --output artifacts/NEW-ref --observer observe_ui_pixel_sequence.py --ui-trace --full-flow-rng --serial-effects --route practice-random
python -X utf8 tools/check_native_ui_pixel_sequence.py --original artifacts/NEW-ref --output artifacts/NEW-native --serial-effects --replay-op-visits --replay-cursor-visits --replay-cursor-order --driver build/native/ui-rng-trace/input-trace.exe --replay-select-order --replay-practice-order
python -X utf8 tools/compare_native_practice_pixels.py --original artifacts/NEW-ref --native artifacts/NEW-native --output artifacts/NEW-pixels
```

普通菜单将第一条 Python 命令的路线换为 `standard`、`animation` 或 `browser`，第二条去掉 `--replay-practice-order`，第三条改用 `tools/compare_native_ui_pixel_sequence.py`。每条路线使用独立的输出目录，串行复用同一工作区。录像菜单使用隔离原版目录里唯一的 `replay/phase1.rep`，只打开确认弹窗并取消。

## 剧情入口和首段对话（2026-12-12）

见 [剧情模式采样记录及运行命令](../evidence/native_story_menu_pixels_20261212.json)。更新资源和共享工作区后，沿用上述练习流程的三条验证命令，原版路线换成 `--route story`，原生轨迹命令去掉 `--replay-practice-order`。最后仍用 `compare_native_practice_pixels.py` 连续绘制。每次实验指定新的输出目录。

默认路线从标题进入，按原版输入、时钟、FPS、随机种子和任务顺序配对。Wine/Mesa 下连续绘制 973 帧，对难度、队伍、关卡、符卡和两次对话共 6 个指定 Present 做全屏 RGBA 比较，全部一致。练习暂停、翻页、恢复另测 3/3 一致。这里只覆盖剧情开头，后续战斗、过场、结局、演职员表和其他驱动均未计入。

## 剧情首战和动画注册帧（2026-12-12）

[首战对照和入口复测记录](../evidence/native_story_fight_20261212.json) 使用 `--route story-fight`。额外采样对话关闭、碰撞启用和开战后画面。重建轨迹命令增加 `--replay-story-order`，短路线 `--route story` 也支持该项。画面命令不变。

原版剧情选人动画在注册当帧可能执行 0 次或 1 次。两份独立记录分别在更新 558 和 453 进入剧情选人。用队伍选择页面的纹章朝向推断这一位调度信息，重建端调用原有动画更新，不设置旋转、计数器或像素。两种候选都不符合时工具会中止。第二次启动若省略这项配对，队伍、关卡、符卡页会出现偏差。这个方法只验证相同调度下的渲染，不能证明自然调度恒定。剧情首战只核对公共 UI 阶段、时钟、随机轨迹和指定帧画面，未套用双人录像的 47 字段判据。
