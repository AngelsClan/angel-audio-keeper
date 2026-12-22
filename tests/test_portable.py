"""Portable playback policy tests with fake screen-reader interfaces."""
import importlib.util
from pathlib import Path
import random
import struct
import sys
import unittest
import types
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]


class PlaybackTests(unittest.TestCase):
    def load(self, name):
        module = importlib.util.spec_from_file_location("portable_test", ROOT / "portable" / name)
        obj = importlib.util.module_from_spec(module)
        module.loader.exec_module(obj)
        return obj

    def setUp(self):
        mods = {n: MagicMock() for n in ("wx", "ui", "gui", "globalPluginHandler",
                "globalVars", "logHandler", "nvwave")}
        mods["globalPluginHandler"].GlobalPlugin = object
        self.patch = patch.dict(sys.modules, mods)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.mods = mods

    def test_noise(self):
        m = self.load("plugin.py")
        block = m.samples(5, random.Random(11))
        values = struct.unpack("<2204h", block)
        self.assertTrue(0 < max(abs(n) for n in values) <= 16)
        self.assertNotEqual(values[::2], values[1::2])

    def test_classic_player(self):
        out = self.load("legacy.py").Output()
        self.mods["nvwave"].WavePlayer.assert_called_once_with(2, 22050, 16, closeWhenIdle=False)
        out.feed(b"quiet")
        out.interrupt()
        out.close()
        self.assertEqual([x[0] for x in out.player.mock_calls], ["feed", "stop", "close"])

    def test_linda_backend_uses_playback_only(self):
        m = self.load("linda.py")
        with patch.object(m.shutil, "which", return_value="/usr/bin/pacat"), patch.object(m.subprocess, "Popen") as proc:
            out = m.Output()
            args = proc.call_args.args[0]
            self.assertIn("--playback", args)
            self.assertNotIn("--record", args)
            out.child.stdin.write.side_effect = [2, 2]
            out.feed(b"1234")
            self.assertEqual(out.child.stdin.write.call_count, 2)
            out.child.poll.return_value = None
            out.close()
            out.child.terminate.assert_called_once()

    def test_missing_player(self):
        m = self.load("linda.py")
        with patch.object(m.shutil, "which", return_value=None):
            with self.assertRaises(FileNotFoundError):
                m.Output()

    def test_late_timer_cannot_restart(self):
        m = self.load("plugin.py")
        obj = object.__new__(m.GlobalPlugin)
        obj.available = obj.enabled = True
        obj.generation = 0
        obj.timer = obj.player = None
        obj.level = 5
        with patch.object(m, "Player") as player:
            player.return_value.stop.return_value = True
            obj.start(900)
            expired = self.mods["wx"].CallLater.call_args_list[0].args[1]
            obj.halt()
            expired()
            self.assertEqual(player.call_count, 1)
            self.assertIsNone(obj.player)

    def test_disabled_on_secure_desktop(self):
        m = self.load("plugin.py")
        self.mods["globalVars"].appArgs.secure = True
        obj = m.GlobalPlugin()
        self.assertFalse(obj.available)
        self.assertIsNone(obj.player)
