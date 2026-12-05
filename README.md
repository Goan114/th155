# th155

《东方凭依华 ～ Antinomy of Common Flowers》1.21b 的 Windows x86 原生运行时重实现。C++ 提供输入、战斗、渲染和音频服务，Squirrel VM 执行本地游戏资源中的脚本。

## 目录

- `th155_native/src/` 包含 C++、HLSL 和 Squirrel 宿主源码。
- `th155_native/reference/` 包含构建所用的 Squirrel、Bullet、zlib 源码和资源路径字典。
- `th155_native/tools/` 包含构建、资源准备和验证工具。根目录 `tools/` 提供本地输入导入器。

## 构建和运行

在 Windows 上安装 Python 3.11 或更新版本，通过配套开发交接 ZIP 导入固定版本的 VS 2015 x86 工具链和着色器输入，然后从源码构建。在仓库根目录打开 PowerShell 并执行以下命令，将示例路径替换为本地输入路径。

```powershell
python tools/import-local-inputs.py "C:/path/to/development.zip"
.\th155_native\build.cmd
.\th155_native\configure-resources.cmd "C:/path/to/prepared-bank"
.\th155_native\run.cmd
```

运行需要对应版本的预处理资源。原版数据、导入的工具链和着色器、构建产物及存档均由本地工作区提供。资源准备和回归入口见[开发指引](th155_native/docs/development.md)。

## 许可证

项目自有源码采用 [MIT 许可证](LICENSE)。第三方许可与对应源码一同分发，见[第三方声明](th155_native/THIRD_PARTY_NOTICES.md)及[许可文本](th155_native/LICENSES/)。
