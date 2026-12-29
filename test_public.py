"""Safety defaults of the distributable edition. No SSH, CLI or HTTP required."""
import os
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import archive
import host_config
from server2 import launcher


class PublicPreviewTests(unittest.TestCase):
    def test_preview_links_work_without_a_local_server(self):
        root=Path(__file__).resolve().parent
        readme=(root/"README.md").read_text("utf-8")
        links=re.findall(r"\]\(([^)]+)\)",readme)
        self.assertFalse(any(link.startswith(("http://127.0.0.1","http://localhost")) for link in links))
        for mode in ("desktop","mobile"):
            self.assertIn("https://llllincoln.github.io/BeagleAgent/#"+mode,links)
        page=(root/"docs/index.html").read_text("utf-8")
        self.assertIn("connect-src 'none'",page)
        self.assertIn('href="#mobile"',page)
        self.assertIn('href="#desktop"',page)
        for asset in re.findall(r'(?:src|href)="\./([^"]+)"',page):
            self.assertTrue((root/"docs"/asset).is_file(),asset)


class PublicConfigTests(unittest.TestCase):
    def test_no_remote_by_default_even_when_a_key_exists(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(type(archive.KEY), "is_file", return_value=True):
            self.assertFalse(host_config.remote_enabled())
            self.assertFalse(archive.enabled())

    def test_uses_only_an_explicit_alias_and_noninteractive_options(self):
        with patch.dict(os.environ, {"BEAGLE_SERVER2": "1", "BEAGLE_SSH_HOST": "example-node"}):
            self.assertTrue(host_config.remote_enabled())
            cmd = archive.command("hub")
            self.assertEqual(cmd[-2:], ["example-node", "beagle-hub-v2"])
            self.assertIn("StrictHostKeyChecking=yes", cmd)
            self.assertIn("BatchMode=yes", cmd)

    def test_invalid_ssh_alias_is_rejected_before_dispatch(self):
        for alias in ("", "-oProxyCommand=anything", "host other", "host\n", "host:2222"):
            with patch.dict(os.environ, {"BEAGLE_SSH_HOST": alias}), self.assertRaises(ValueError):
                archive.command("hub")

    def test_restricted_command_accepts_exact_protocol_only(self):
        self.assertEqual(launcher.bridge_command("beagle-hub-v2"), "relay")
        for command in ("", "--drive-init", "sh", "beagle-hub-v2\n", "beagle-hub-v2 extra"):
            with self.assertRaises(ValueError):
                launcher.bridge_command(command)

    def test_restricted_key_cannot_use_management_commands(self):
        with patch.dict(os.environ, {"SSH_ORIGINAL_COMMAND": "beagle-open-v1"}):
            with self.assertRaises(ValueError):
                launcher.main(["--drive-init"])
