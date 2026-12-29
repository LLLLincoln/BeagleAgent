#!/usr/bin/python3 -IB
"""Linux entry point. Install as a symlink or run with python3 -I -B."""
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))


def bridge_command(command):
    allowed = {"beagle-hub-v2": "relay", "beagle-status-v1": "status", "beagle-open-v1": "open"}
    if command not in allowed:
        raise ValueError("Bridge command unavailable")
    return allowed[command]


def private_directory(path, mask):
    info = path.stat()
    if (not path.is_dir() or path.resolve() != path or info.st_uid != os.getuid()
            or info.st_mode & mask):
        raise RuntimeError("Check directory ownership and access permissions.")


def main(args):
    if "SSH_ORIGINAL_COMMAND" in os.environ and args != ["--stdio"]:
        raise ValueError("Restricted SSH key")
    action = bridge_command(os.environ.get("SSH_ORIGINAL_COMMAND", "")) if args == ["--stdio"] else None
    if args in (["--help"], ["-h"]):
        print("Beagle [--status | --list | --log ID | --drive-init | --drive | restore | rebuild-db]")
        return 0
    if not sys.platform.startswith("linux") or os.getuid() == 0:
        raise RuntimeError("Use a non-root Linux account.")
    if not sys.flags.isolated:
        raise RuntimeError("Use python3 -I -B server2/launcher.py")
    os.umask(0o077)
    private_directory(ROOT, 0o022)
    private_directory(ROOT / "server2", 0o022)
    if args and args[0] in ("restore", "rebuild-db"):
        from portable08 import cli
        return cli(args)
    from server2 import hub_transport as hub
    hub.DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_directory(hub.DATA, 0o077)
    if action == "relay":
        return hub.relay()
    if args == ["--run07"]:
        from server2.resident import serve
        return serve(hub.SOCK, release="0.8")
    if action == "status" or args == ["--status"]:
        print(json.dumps(hub.call({"op": "status"}), ensure_ascii=False))
    elif action == "open" or not args:
        sent = hub.call({"op": "open", "drive": False})["sent"]
        print("已通知 Windows 工作台。" if sent else "服务已就绪。请在 Windows 启动远程工作台。")
    elif args in (["--drive"], ["--drive-init"]):
        from server2.login08 import run
        return run(hub.call, args == ["--drive-init"])
    elif args == ["--list"] or (len(args) == 2 and args[0] == "--log" and re.fullmatch("[a-f0-9]{16}", args[1])):
        from server2 import keeper
        return keeper.main(args)
    else:
        raise ValueError("Use Beagle --help")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as exc:
        message = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print("BeagleAgent", message, file=sys.stderr)
        sys.exit(1)
