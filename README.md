<p align="center"><img src="web/beagle.svg" width="76" alt="BeagleAgent"></p>

# BeagleAgent

**让多个 AI 成员围绕一个问题独立思考、互相质疑，再交给你审核。** 在浏览器中开一个群聊，给不同成员分配模型、职责和运行设备。可以只用一台电脑，也可以让自己的 Linux 服务器接手调度。

[快速体验](#快速体验) · [真实模型](#接入真实模型) · [服务器和手机](docs/SERVER.md) · [备份与换机](docs/RECOVERY.md) · [隐私与费用](SECURITY.md) · [MIT](LICENSE)

**版本 0.9.2** · 主要界面为中文 · Python 标准库 · 自托管，单用户

## 快速体验

准备 Python 3.11 或更高版本。下文在 Windows PowerShell 中使用 `python`，如果系统只有 `py` 或 `python3`，相应替换即可。也可以在 GitHub 选择 **Code → Download ZIP**，解压后直接进入含 `beagleagent.py` 的目录。

```powershell
git clone https://github.com/LLLLincoln/BeagleAgent.git
cd BeagleAgent
python -X utf8 -B tools/preview09.py
```

用同一台电脑打开 [桌面演示](http://127.0.0.1:8812/) 或 [手机排版预览](http://127.0.0.1:8811/)。桌面端选择“离线演示 · 预测误差”。可以发一条消息观察三位成员的回复，也可以切换面板。演示中的回复、图片和额度均为虚构样例，运行 6 分钟后退出。按 `Ctrl+C` 可提前关闭。演示无需账户、服务器、密钥或模型调用。

## 接入真实模型

### 1. 检查本机工具

Windows 是主要桌面环境。使用本机 CLI 时，先安装并登录你要使用的客户端。至少准备一个可用渠道。仅使用一种模型也可以给多个角色分配不同职责。

| 运行位置 | 渠道 | 工作台如何使用 |
| --- | --- | --- |
| Windows | Codex CLI | 从 `PATH` 查找 `codex.exe`，检查 ChatGPT 登录、临时会话及模型目录 |
| Windows | Antigravity CLI | 从 `PATH` 查找 `agy.exe`，读取已登录账户可用的模型 |
| Linux 服务器 | Codex、Claude Code、Antigravity | 使用服务器自己的订阅登录。Claude 走 Claude Code，Antigravity 在服务器上提供 Gemini |
| 桌面工作台 | 自定义兼容接口 | 可选，默认关闭。需支持 `/models` 和 `/chat/completions`，按使用者的服务条款计费 |

Windows 端的 CLI 调用需要 WSL 提供内存工作目录。先检查已有发行版，再把示例中的名称换成自己机器上的名称。

```powershell
python --version
wsl --list --quiet
$env:BEAGLE_WSL_DISTRO = "Ubuntu-22.04"
wsl --distribution $env:BEAGLE_WSL_DISTRO --exec /usr/bin/findmnt -n -T /dev/shm -o TARGET,FSTYPE
```

最后一行应显示 `/dev/shm tmpfs` 或 `/dev/shm ramfs`。工作台还要能从 Windows 访问对应的 WSL 共享目录。如果缺少内存盘，先处理 WSL 环境。工作台不会将会话临时目录改到普通磁盘。

根据已安装的 CLI 选择执行下面的检查。若尚未登录，先在自己的终端完成对应的 `codex login` 或 `agy login`，再检查。

```powershell
Get-Command codex.exe
codex login status
Get-Command agy.exe
agy login --status
```

### 2. 启动本机工作台

```powershell
python -X utf8 -B beagleagent.py ui --local --port 8795 --open
```

浏览器会打开 [本机工作台](http://127.0.0.1:8795/)。保持终端运行。`--local` 强制使用本机调度器。首次使用无需 SSH、Google Drive 或 API Key。

**默认会话只在内存里。** 关闭浏览器后可以重新打开同一地址，退出 Python 进程会丢失还没备份的本机会话。希望保留记录时，请在新建会话前先[连接自己的 Drive](docs/RECOVERY.md)。

### 3. 发起第一次协作

1. 打开“连接与设置”，检查本机工具和可用模型。在“通讯录”中为不同职责选择已连接的模型和思考等级。模型目录取决于 CLI 与账户。
2. 选择“新建 → 自由讨论”，选两位或更多在线成员，指定负责人。若只安装了 Codex，可选择同一渠道的不同角色。
3. 把下面的问题直接发到群里。**不要在前面加 `@all`**，普通文本会自动进入完整讨论。

> 一个模型的三次预测误差为 +2、0、+1。请分别计算平均误差，指出证据边界，然后讨论还缺哪些信息。最后只给一个建议，不执行实验。

等待成员各自提交首轮观点，接着看“回应分歧”和“主持汇总”。发言下方显示渠道、运行设备、模型、耗时等信息。如果 CLI 没有返回实际模型或思考等级，页面会标注请求值和“未回报”。

| 你想做什么 | 操作 |
| --- | --- |
| 只让一位成员回答 | 在群聊输入 `@成员名 问题`。成员分屏里的回答仍然对群内可见 |
| 只听每个人各说一次 | 纯文字使用 `@all 问题`。这会点名所有人，答完即结束 |
| 让成员独立看同一张图再讨论 | 在自由讨论中粘贴或选择截图，直接发送或配图使用 `@all`。需要所有人支持直接读图 |
| 临时改变方向 | 选择“打断并发送”。已提交的发言保留，当前未完成任务和原待发队列会被取消 |
| 等本轮完成再补充 | 选择“排队”。需要暂时停下时用“暂停”，排查后选择“继续” |
| 私下询问成员 | 新建“单聊”。如已启用备份，新单聊也会同步到自己的 Drive |
| 让成员独立审核 | 选择“独立盲审”或“跨模型核验”，确保成员符合界面给出的模型组合要求 |
| 形成一个可审批方案 | 选择“科研自治”，至少四位成员。核对并锁定任务书，查看质疑、修订与表决，再决定是否采纳 |

科研模式下，采纳方案只记录决定。当前版本用于讨论和评审，不会因为通过审批就执行实验或修改你的项目。

### 4. 使用终端操作

在工作台运行时，另开一个终端进入同一目录，端口与启动时保持一致。

```powershell
python -X utf8 -B beagleagent.py status --port 8795
python -X utf8 -B beagleagent.py tui --port 8795
```

## 可选功能

- **服务器常驻、电脑关机、扫码续聊**请看[服务器和手机配置](docs/SERVER.md)。界面里的 Server2 是使用者自行配置的 Linux 节点。
- **换机、导入已有记录、恢复演练**请看[备份与恢复](docs/RECOVERY.md)。
- **自定义模型**可在连接设置里添加自己的兼容接口根地址和密钥，连接成功后再给成员更换模型。仅向你信任的服务发送内容。图片能力有独立限制。
- **费用和数据边界**请先阅读[隐私与费用说明](SECURITY.md)。软件不赠送模型额度，服务商的额度和费用需由账户持有人核对。

## 常见问题

| 现象 | 先检查什么 |
| --- | --- |
| 没有可选模型 | 确认 CLI 可执行文件位于启动终端的 `PATH`、已用订阅登录、模型目录可读，再在设置里重新检测。只有 `codex.cmd` 时需要提供可用的 `codex.exe` |
| 某个成员迟迟不回复 | 首轮要等所有成员完成。检查成员卡的设备、调用状态和暂停提示。某位成员出错时整组可能暂停。确认原因后再继续，重试可能消耗额度 |
| 三位成员都回了却没有汇总 | 检查本轮是否显示“点名回复”。希望完整讨论时直接发普通文字 |
| 关机后还有成员等待 | 只有服务器角色可以独立运行。需要本机 CLI 或本机接口的步骤会等桌面重新连接 |
| 换机后看不到历史 | 检查登录的 Google 账号、OAuth 应用和备份状态。不要勾选初始化新空间，先尝试离线恢复 |
| 版本更新后界面不一致 | 使用新版工作台地址，保存未发草稿后重新加载。配对失效时重新生成二维码 |

## 开发与测试

```powershell
python -X utf8 -B -m unittest discover -q
```

测试使用虚构数据和模拟服务，覆盖协作调度、单聊隔离、角色交接、截图、移动设备配对、审批和恢复。测试不验证真实供应商的计费、账户权限或特定 CLI 版本的兼容性。

| 入口 | 作用 |
| --- | --- |
| [beagleagent.py](beagleagent.py)、[web/studio.js](web/studio.js) | 本机 HTTP、终端和浏览器工作台 |
| [team.py](team.py)、[collab.py](collab.py) | 成员、讨论阶段、调度和审批 |
| [server2/launcher.py](server2/launcher.py)、[server2/resident.py](server2/resident.py) | Linux 入口、常驻协调器和桌面连接 |
| [portable08.py](portable08.py)、[local_workspace.py](local_workspace.py) | 便携归档、本机内存模式和恢复 |

## License

BeagleAgent 使用 [MIT 许可证](LICENSE)。[二维码生成库](qrcodegen.py) 由 Project Nayuki 提供，文件内保留其 MIT 版权和许可声明。第三方 CLI、模型、存储和网络服务各自遵循其许可与账户条款。
