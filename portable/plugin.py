# -*- coding: utf-8 -*-
"""Small default-output Audio Keeper for Linda and classic NVDA."""
from __future__ import absolute_import
import os
import sys
import threading
import random
import struct
import logging
import io
import wx
import ui
import gui
import globalPluginHandler
import globalVars
from logHandler import log

VERSION = "0.3.0"


def samples(level, rng):
    # 50 ms of independent 16-bit stereo samples at 22050 Hz (rounded down).
    peak = max(1, min(100, int(level))) * 327 // 100
    return struct.pack("<2204h", *[rng.randint(-peak, peak) for _ in range(2204)])


class Player(threading.Thread):
    def __init__(self, level):
        threading.Thread.__init__(self)
        self.daemon = True
        self.done = threading.Event()
        self.level = level
        self.blocks = 0
        self.failed = False
        self.output = None

    def run(self):
        try:
            from .backend import Output
            rng = random.Random()
            self.output = Output()
            log.info("Audio Keeper playback started")
            while not self.done.is_set():
                data = samples(self.level, rng)
                if self.done.is_set():
                    break
                self.output.feed(data)
                self.blocks += 1
                if self.blocks == 1 or self.blocks % 1200 == 0:
                    log.debug("Audio Keeper blocks=%d", self.blocks)
        except Exception as error:
            if not self.done.is_set():
                self.failed = True
                log.error("Audio Keeper playback failed type=%s errno=%s",
                          type(error).__name__, getattr(error, "errno", None))
        finally:
            self.done.set()
            if self.output:
                try:
                    self.output.close()
                except Exception as error:
                    log.warning("Audio Keeper close failed type=%s", type(error).__name__)
            log.info("Audio Keeper playback stopped blocks=%d", self.blocks)

    def stop(self):
        self.done.set()
        if self.output:
            try:
                self.output.interrupt()
            except Exception as error:
                log.warning("Audio Keeper interrupt failed type=%s", type(error).__name__)
        self.join(1.0)
        if self.is_alive():
            log.error("Audio Keeper worker shutdown timed out")
        return not self.is_alive()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    scriptCategory = "Audio Keeper"
    __gestures = {
        "kb:NVDA+shift+f12": "stopKeeper",
        "kb:NVDA+alt+shift+k": "statusKeeper",
        "kb:NVDA+alt+shift+p": "previewKeeper",
    }

    def __init__(self):
        globalPluginHandler.GlobalPlugin.__init__(self)
        self.player = self.timer = self.item = None
        self.generation = 0
        self.enabled = False
        self.level = 5
        self.available = False
        self.timed = False
        if getattr(globalVars.appArgs, "secure", False):
            return
        folder = globalVars.appArgs.configPath
        self.flag = os.path.join(folder, "angelAudioKeeper.enabled")
        self.levelFile = os.path.join(folder, "angelAudioKeeper.level")
        if os.path.isfile(self.levelFile):
            try:
                with io.open(self.levelFile, "r", encoding="ascii") as stream:
                    self.level = max(1, min(100, int(stream.read(4))))
            except (ValueError, IOError):
                log.warning("Audio Keeper invalid level, using default")
        self.icon = gui.mainFrame.sysTrayIcon
        self.menu = getattr(self.icon, "toolsMenu", None)
        if self.menu is None:
            self.menu = self.icon.menu.FindItemByPosition(1).GetSubMenu()
        self.item = self.menu.Append(wx.ID_ANY, "Angel Audio &Keeper...")
        self.icon.Bind(wx.EVT_MENU, self.onSettings, self.item)
        self.available = True
        self.enabled = os.path.isfile(self.flag)
        log.info("Audio Keeper ready version=%s enabled=%s", VERSION, self.enabled)
        if self.enabled:
            self.start(0)

    def halt(self):
        self.generation += 1
        if self.timer:
            self.timer.Stop()
            self.timer = None
        self.timed = False
        if self.player and self.player.is_alive() and not self.player.stop():
            return False
        self.player = None
        return True

    def start(self, seconds):
        if not self.available or not self.halt():
            return
        self.player = Player(self.level)
        self.player.start()
        if seconds:
            self.timed = True
            token = self.generation
            def expire():
                if token == self.generation and self.available:
                    self.halt()
                    if self.enabled:
                        self.start(0)
                    ui.message("Audio Keeper timer finished")
            self.timer = wx.CallLater(seconds * 1000, expire)
        current = self.player
        def verify():
            if current is self.player and current.failed:
                ui.message("Audio Keeper could not open the output. Check the screen reader log.")
        wx.CallLater(700, verify)

    def status(self):
        if self.player and self.player.failed:
            return "Playback failed. Check the screen reader log."
        if self.player and self.player.is_alive():
            return "Timed playback" if self.timed else "Running"
        return "Stopped"

    def script_stopKeeper(self, gesture):
        if not self.available:
            return
        self.enabled = False
        stopped = self.halt()
        try:
            if os.path.exists(self.flag):
                os.remove(self.flag)
        except OSError as error:
            log.error("Audio Keeper could not persist stop errno=%s", error.errno)
            ui.message("Stop requested. Unable to save this preference.")
            return
        ui.message("Audio Keeper stopped" if stopped else "Audio Keeper is still stopping")
    script_stopKeeper.__doc__ = "Stop Audio Keeper and disable automatic playback"

    def script_statusKeeper(self, gesture):
        if self.available:
            ui.message("Audio Keeper: %s. Level %d." % (self.status(), self.level))
    script_statusKeeper.__doc__ = "Report Audio Keeper status"

    def script_previewKeeper(self, gesture):
        if not self.available:
            return
        if self.enabled:
            self.script_statusKeeper(None)
            return
        self.start(30)
        ui.message("Audio Keeper 30 second preview")
    script_previewKeeper.__doc__ = "Preview Audio Keeper for 30 seconds"

    def onSettings(self, event):
        import wx
        gui.mainFrame.prePopup()
        dialog = wx.Dialog(gui.mainFrame, title="Angel Audio Keeper")
        try:
            box = wx.BoxSizer(wx.VERTICAL)
            box.Add(wx.StaticText(dialog, label=self.status() + ". Uses the default output. Fresh installs start off."), 0, wx.ALL, 10)
            enable = wx.CheckBox(dialog, label="&Enable continuous audio after saving and at startup")
            enable.SetValue(self.enabled)
            box.Add(enable, 0, wx.ALL, 8)
            box.Add(wx.StaticText(dialog, label="&Level, 1 to 100. Start low."), 0, wx.ALL, 8)
            level = wx.SpinCtrl(dialog, min=1, max=100, initial=self.level)
            level.SetName("Audio Keeper level")
            box.Add(level, 0, wx.ALL, 8)
            choice = wx.Choice(dialog, choices=["Use continuous setting", "Preview for 30 seconds", "Run for 15 minutes", "Run for 60 minutes"])
            choice.SetName("Playback timer")
            choice.SetSelection(0)
            box.Add(wx.StaticText(dialog, label="&Playback timer, then return to the saved preference"), 0, wx.ALL, 8)
            box.Add(choice, 0, wx.ALL | wx.EXPAND, 8)
            box.Add(dialog.CreateButtonSizer(wx.OK | wx.CANCEL), 0, wx.ALL | wx.EXPAND, 10)
            dialog.SetSizerAndFit(box)
            enable.SetFocus()
            if dialog.ShowModal() != wx.ID_OK:
                return
            try:
                value = int(level.GetValue())
                with io.open(self.levelFile, "w", encoding="ascii") as stream:
                    stream.write(u"%d" % value)
                if enable.GetValue():
                    with open(self.flag, "wb"):
                        pass
                elif os.path.exists(self.flag):
                    os.remove(self.flag)
                self.enabled = enable.GetValue()
                self.level = value
                duration = (0, 30, 900, 3600)[choice.GetSelection()]
                if self.enabled or duration:
                    self.start(duration)
                else:
                    self.halt()
            except (IOError, OSError) as error:
                log.error("Audio Keeper could not save settings errno=%s", error.errno)
                ui.message("Could not save Audio Keeper settings")
        finally:
            dialog.Destroy()
            gui.mainFrame.postPopup()

    def terminate(self):
        self.available = False
        self.halt()
        if self.item:
            self.icon.Unbind(wx.EVT_MENU, handler=self.onSettings, id=self.item.GetId())
            self.menu.Delete(self.item.GetId())
        globalPluginHandler.GlobalPlugin.terminate(self)
