"""发行版启动与恢复保护。临时目录运行，不访问 Docker 和用户配置。"""

import json
import os
import socket
import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from deploy.runtime import smartresume as sr


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name).resolve()
        self.state = self.root / "state"
        self.folder = self.state / "audit"
        self.args = Namespace(
            name="audit", command="up", port=free_port(), server=False, admin_email=""
        )
        self.manifest = {"version": "1.0.0", "files": {}}
        for key, val in [("ROOT", self.root), ("STATE", self.state)]:
            change = patch.object(sr, key, val)
            change.start()
            self.addCleanup(change.stop)
        engine = patch.object(sr, "docker", return_value="")
        self.docker = engine.start()
        self.addCleanup(engine.stop)

    def install(self):
        sr.new_install(self.folder, "demo", self.args.port, "", False)
        return sr.settings(self.folder / "config.env")

    def test_digest_detects_replaced_file(self):
        asset = self.root / "示例.txt"
        asset.write_bytes(b"sample")
        self.manifest["files"][asset.name] = sr.digest(asset)
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf8")
        self.assertEqual(sr.verify(False), self.manifest)
        asset.write_bytes(b"changed")
        with self.assertRaises(SystemExit):
            sr.verify(False)

    def test_independent_secrets_and_no_overwrite(self):
        cfg = self.install()
        sr.validate_config(cfg)
        self.assertEqual(4, len({cfg[k] for k in sr.DB_KEYS}))
        self.assertFalse(any(cfg[k] for k in sr.MODEL_KEYS))
        before = (self.folder / "accounts.env").read_bytes()
        with self.assertRaises(FileExistsError):
            self.install()
        self.assertEqual(before, (self.folder / "accounts.env").read_bytes())

    def test_invalid_ports_and_reserved_emails_leave_no_state(self):
        for port, email in [
            (0, "test@example.org"),
            (65536, "test@example.org"),
            (18088, "Admin@demo.invalid"),
            (18088, "invalid"),
        ]:
            with self.subTest(port=port, email=email), self.assertRaises(SystemExit):
                sr.new_install(self.folder, "server", port, email, False)
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            with self.assertRaises(SystemExit):
                sr.new_install(self.folder, "demo", busy.getsockname()[1], "", False)
        self.assertFalse(self.folder.exists())

    def test_host_model_and_compose_env_are_ignored(self):
        with patch.dict(
            os.environ, {"LLM_API_KEY": "unwanted", "COMPOSE_PROJECT_NAME": "unwanted"}
        ):
            instance = sr.Instance(self.args, self.manifest)
        self.assertNotIn("LLM_API_KEY", instance.env)
        self.assertNotIn("COMPOSE_PROJECT_NAME", instance.env)
        self.assertIn("deploy/compose.offline.yml", instance.prefix)
        self.assertEqual(instance.project, "srpkg-audit")

    def test_model_configuration_fail_closed(self):
        cfg = self.install()
        real = {
            **cfg,
            "LLM_BASE_URL": "https://example.invalid/v1",
            "LLM_API_KEY": "sample",
            "LLM_MODEL": "test",
        }
        sr.validate_config(real)
        for change in (
            {"LLM_MODEL": ""},
            {"LLM_API_KEY": "$OTHER"},
            {"LLM_BASE_URL": "http://example.invalid"},
            {"COMPOSE_FILE": "alternate"},
            {"JWT_SECRET": cfg["AI_INTERNAL_TOKEN"]},
        ):
            with self.assertRaises(SystemExit):
                sr.validate_config({**real, **change})

    def test_mode_or_volume_mismatch_is_blocked(self):
        self.install()
        self.args.server = True
        with self.assertRaises(SystemExit):
            sr.Instance(self.args, self.manifest)
        self.args.server = False
        (self.folder / "installed").write_text("1.0.0")
        self.docker.return_value = "srpkg-audit_mysql_data"
        with self.assertRaises(SystemExit):
            sr.Instance(self.args, self.manifest)
        self.args.name = "lost"
        with self.assertRaises(SystemExit):
            sr.Instance(self.args, self.manifest)
        self.assertFalse((self.state / "lost").exists())

    def test_fresh_server_bootstraps_before_opening_web(self):
        self.args.server = True
        self.args.admin_email = "owner@example.org"
        instance = sr.Instance(self.args, self.manifest)
        self.assertNotIn("DEMO_USER_PASSWORD", sr.settings(instance.account))
        with (
            patch.object(instance, "wait"),
            patch.object(instance, "summary"),
            patch("builtins.print"),
        ):
            instance.up()
        commands = [c.args for c in self.docker.call_args_list]
        self.assertEqual(commands[-3][-2:], ("mysql", "ai-service"))
        self.assertIn("--spring.profiles.active=bootstrap-admin", commands[-2])
        self.assertIn("up", commands[-1])
        self.assertTrue(instance.done.is_file())

    def test_backup_version_and_checksum(self):
        meta = {"version": "1.0.0", "mode": "demo", "files": {}}
        for name in sr.BACKUP_FILES:
            file = self.root / name
            file.write_bytes(b"synthetic")
            meta["files"][name] = sr.digest(file)
        (self.root / "backup.json").write_text(json.dumps(meta))
        self.assertEqual(meta, sr.check_backup(self.root, self.manifest))
        with self.assertRaises(SystemExit):
            sr.check_backup(self.root, {"version": "1.0.1"})
        file.write_bytes(b"modified")
        with self.assertRaises(SystemExit):
            sr.check_backup(self.root, self.manifest)

    def test_restore_refuses_existing_or_incomplete_instance(self):
        self.install()
        with self.assertRaises(SystemExit):
            sr.Instance(self.args, self.manifest, {"mode": "demo"})
        (self.folder / "restore.pending").touch()
        with self.assertRaises(SystemExit):
            sr.Instance(self.args, self.manifest)

    def test_image_id_mismatch_never_overwrites_tags(self):
        self.manifest["images"] = {"example:1": "sha256:expected"}
        with (
            patch.object(sr, "image_ids", return_value={"example:1": "sha256:unexpected"}),
            self.assertRaises(SystemExit),
        ):
            sr.load_images(self.manifest)
        self.docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
