"""Remote access is opt-in. SSH hostnames and usernames belong in OpenSSH config."""
import os
from pathlib import Path
import re

KEY = Path.home() / ".ssh" / "id_ed25519_beagleagent"


def alias():
    name = os.environ.get("BEAGLE_SSH_HOST", "beagle-host")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name):
        raise ValueError("请设置有效的 BEAGLE_SSH_HOST 别名，端口和用户名请填入 SSH 配置。")
    return name


def remote_enabled():
    return os.environ.get("BEAGLE_SERVER2") == "1"
