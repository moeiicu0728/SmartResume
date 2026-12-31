"""命令适配器单元测试。只记录参数，不启动真实 CLI。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
from boss_follow import follow


class BossFollowTests(unittest.TestCase):
    def simulate(self, *answers):
        run = Mock()
        follow("geek.exe", run, Mock(side_effect=answers))
        return run.call_args_list

    def test_unread(self):
        self.assertEqual(self.simulate("1"), [call("geek.exe", "unread", "-n", "20")])

    def test_invalid_id_or_confirmation(self):
        self.assertEqual(len(self.simulate("2", "12&3")), 1)
        self.assertEqual(len(self.simulate("2", "123", "发送 321")), 2)
        self.assertFalse(self.simulate(""))

    def test_confirmed_once(self):
        self.assertEqual(self.simulate("2", "123", "发送 123"), [
            call("geek.exe","messages","-n","20"), call("geek.exe","chat-history","123","-n","5"),
            call("geek.exe","send-resume","123")])

    def test_uncertain_outcome_is_not_retried(self):
        run=Mock(side_effect=[None,None,RuntimeError()])
        with self.assertRaises(RuntimeError):
            follow("geek.exe", run, Mock(side_effect=["2","123","发送 123"]))
        self.assertEqual(run.call_count,3)
