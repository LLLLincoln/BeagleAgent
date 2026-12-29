# 在自己的 Linux 服务器上运行 BeagleAgent

[返回使用说明](../README.md) · [备份与恢复](RECOVERY.md) · [隐私与费用](../SECURITY.md)

只想用一台电脑时，直接按首页运行 `--local` 即可。本页适用于 Windows 桌面连接一台 Linux 主机。界面上用 **Server2** 标识这台机器。仓库没有预设任何可访问的服务器。

服务器模式下，Linux 进程持有会话数据库、调度任务并写入 Drive。Windows 前端通过 SSH 接收界面状态，也能为群聊提供本机模型。**当前服务器版需要先连接 Google Drive 才能新建会话。** 请使用你有权部署服务的普通用户账号，不要使用 root。

## 1. 在 Linux 终端准备程序

需要 Git、支持 SQLite 的 Python 3.11+、可用的 `/dev/shm`、OpenSSH 服务和能够访问相应模型及 Google 的网络。示例使用 `/usr/bin/python3`。先检查版本和路径，确保目标目录及命令名未被其他安装占用。

```bash
/usr/bin/python3 --version
umask 077
mkdir -p "$HOME/.local/bin" "$HOME/.local/share"
git clone https://github.com/LLLLincoln/BeagleAgent.git "$HOME/BeagleAgent"
cd "$HOME/BeagleAgent"
chmod u+x server2/launcher.py
ln -s "$HOME/BeagleAgent/server2/launcher.py" "$HOME/.local/bin/Beagle"
export PATH="$HOME/.local/bin:$PATH"
Beagle --help
```

`ln -s` 遇到已有同名文件会失败。请先检查已有安装，不要覆盖它。新开终端后如果找不到 `Beagle`，可用 `"$HOME/.local/bin/Beagle"`。工作区 `~/.local/share/beagleagent` 首次使用时自动创建，必须由当前用户拥有且权限为 `700`。源码及 `server2/` 也必须归当前用户且不允许组或其他人写入。

## 2. 在服务器登录自己选用的工具

将自行安装、验证过的可执行文件放在 `~/.local/bin/`，或在这里给相应文件建立同名符号链接。当前后台只搜索固定路径。若 CLI 是需要 Node.js 的包装器，也应确保它能从 `~/.local/bin:/usr/local/bin:/usr/bin:/bin` 找到所需运行时。

| 文件 | 在自己的服务器终端完成登录 | 验证 |
| --- | --- | --- |
| `~/.local/bin/codex` | `codex login --device-auth` | `codex login status` |
| `~/.local/bin/claude` | `claude auth login` | `claude auth status` |
| `~/.local/bin/agy` | `agy login --no-browser` | `agy login --status` |
| `~/.local/bin/rclone` | 由 BeagleAgent 的 Drive 流程提供访问令牌 | `rclone version` |

只需要安装你实际使用的模型工具。Drive 传输另需 `rclone`。各 CLI 版本有差异，使用前请核对本机的 `--help`。验证码只在对应服务商的正式授权页面输入。

```bash
Beagle --status
```

首次查询会按需启动后台进程。查看 `agents` 中的布尔值和 `drive.state`。启动器使用内部协议 `0.8`，桌面界面显示产品版本 `0.9.3`。如果已有服务在运行，启动器会复用同一用户的套接字。

### 更新已有服务

无限时等待需要桌面端和 Linux 端都使用新版。先确认没有正在执行的任务、备份队列已清空，退出桌面端。按自己的进程管理方式正常停止空闲的 BeagleAgent 后台进程，在干净的源码目录执行 `git pull --ff-only`，再运行 `Beagle --status`。更新源码后仍在运行的旧进程会继续使用原来的设置。

v0.9.3 的状态中应包含 `"max_turn_seconds": null`。重新连接后可以在「连接与设置 → 等待模型回复」核对「不限时」。手机需重新扫码。无需重新初始化 Drive。服务商限额、网络断线和手动停止仍会影响任务。

## 3. 连接自己的 Drive

按[授权步骤](RECOVERY.md)完成首次初始化。服务器上只在全新空间使用 `Beagle --drive-init`。已有工作空间需要重新授权时使用 `Beagle --drive`。确认 `Beagle --status` 中 `drive.state` 为 `ready` 后再创建会话。

## 4. 让 Windows 连接服务器

以下操作由使用者自行在有权限的机器上完成。本项目不自动改写 `authorized_keys` 或系统 SSH 配置。

1. 在 Windows 安装 OpenSSH 客户端。新建专用的 Ed25519 密钥，已有同名文件时先停下核对。私钥只留在电脑上。使用口令时需先通过系统 SSH Agent 解锁，工作台采用非交互连接。
2. 编辑当前用户的 `~/.ssh/config`，用自己的地址、用户名和端口替换示例。先通过自己已有的管理连接核实主机指纹，建立可信主机记录。
3. 仅把新密钥的 **公钥** 加入服务器。给这条公钥单独绑定固定命令，并保留已有条目。

在 Windows PowerShell 中生成专用密钥并查看公钥的命令如下。

```powershell
ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519_beagleagent" -C beagleagent
Get-Content -LiteralPath "$HOME/.ssh/id_ed25519_beagleagent.pub"
```

SSH 配置示例使用保留的示例域名。

```sshconfig
Host beagle-host
    HostName compute.example.org
    User your-linux-user
    Port 22
    IdentitiesOnly yes
    IdentityFile ~/.ssh/id_ed25519_beagleagent
```

在 Linux 端 `~/.ssh/authorized_keys` 中新增下面这一整行。将 `PUBLIC_KEY_DATA` 替换成专用公钥第二列的内容，保留行首限制。`~/.ssh` 和 `authorized_keys` 应由本人拥有，建议权限分别为 `700` 和 `600`。

```text
restrict,command="$HOME/.local/bin/Beagle --stdio" ssh-ed25519 PUBLIC_KEY_DATA beagleagent
```

这把密钥允许操作该账号的 BeagleAgent 工作台，包括会话和模型调用。不要将它当成只读访客密钥。不要通过该别名为管理员打开普通交互终端。

从 Windows PowerShell 测试受限连接。严格校验失败时先核对主机指纹，避免关闭主机校验。

```powershell
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes beagle-host beagle-status-v1
$env:BEAGLE_SSH_HOST = "beagle-host"
$env:BEAGLE_SERVER2 = "1"
```

使用 Windows 单文件版时，在 EXE 所在目录的同一 PowerShell 窗口中运行下面的命令。省略 `--server` 时，可在启动器中点「连接服务器」。EXE 只负责 Windows 端，不会自动安装或修改 Linux 服务。

```powershell
.\BeagleAgent-Windows-x64.exe --server
```

从源码连接时，在源码目录用同样的两个环境变量运行下面的命令。两种入口选一个即可。

```powershell
python -X utf8 -B beagleagent.py ui --port 8794 --open
```

连接成功后，在 Windows 上打开工作台 `http://127.0.0.1:8794/`，在连接设置中查看 Server2 的成员。之后可以从另一条普通 SSH 登录会话运行 `Beagle`，通知已连接的 Windows 工作台打开页面。Windows 接收程序退出后，需要先重新运行上面的启动命令。

如果两端的 Codex 确实使用同一账户，可在启动工作台前设置 `$env:BEAGLE_SHARED_CODEX = "1"`，让界面复用 Server2 的额度信息。不同账户请保留默认关闭状态。

## 5. 手机扫码与离线工作

可选的手机入口通过 Cloudflare 临时 HTTPS 隧道提供。第三方会处理传输，链接可能在重启后改变。请先确认所在网络允许这样做。无需公开工作台端口或 SSH 端口。

- 本仓库不分发 `cloudflared`。当前入口仅接受 [edge09.py](../server2/edge09.py) 顶部 `BIN` 指定的实际文件名和 `SHA` 指定的 SHA-256。安装来源可信、适合主机架构且校验一致的二进制文件到 `server2/`，授予本人执行权限。此处不接受符号链接。无匹配版本时请保留手机入口关闭，不要跳过完整性检查。
- 从目标群聊或科研课题打开“手机续聊”，确认启动临时入口，生成单次配对二维码。在手机浏览器扫码并完成配对。单聊不支持此入口。
- 邀请有效期 10 分钟，单个设备授权最长 7 天。手机可查看和参与所配对会话、打断讨论、处理相应审核，不提供普通终端。设备列表可以撤销配对。不要公开二维码或完整链接。
- 关闭 Windows 前检查本轮所有必要成员是否运行在服务器上。需要本机 CLI、自定义接口或本机审批操作的步骤会等待。Linux 账户若在退出 SSH 后被系统清理后台进程，需由主机所有者提供允许的常驻运行方式。重启机器后用 `Beagle --status` 重新启动，并核对暂停任务再继续。

## 最小验收

新建一个只包含服务器成员的测试群，发送不含私人内容的简单问题。看到处理状态后关闭桌面工作台，再次连接，核对原群中的回复、实际模型和 Drive 待上传数。最后撤销临时手机配对。真实测试会消耗对应账户的额度。
