"""Python 2.7 smoke test for the extracted classic ZIP using an NVDA audio double."""
from __future__ import print_function
import logging
import os
import sys
import time
import types
import zipfile
import tempfile
import shutil
from contextlib import closing

class FakePlayer(object):
    frames = 0
    def __init__(self, channels, samplesPerSec, bitsPerSample, closeWhenIdle):
        assert (channels, samplesPerSec, bitsPerSample, closeWhenIdle) == (2, 22050, 16, False)
    def feed(self, data):
        assert len(data) == 4408
        FakePlayer.frames += 1102
        time.sleep(0.01)
    def stop(self):
        pass
    def close(self):
        pass

def main():
    assert sys.version_info[:2] == (2, 7)
    home = tempfile.mkdtemp()
    try:
        with closing(zipfile.ZipFile(sys.argv[1])) as z:
            assert z.testzip() is None
            z.extractall(home)
        sys.path.insert(0, os.path.join(home, 'globalPlugins'))
        for name in ('ui', 'gui', 'wx', 'globalVars', 'globalPluginHandler', 'logHandler', 'nvwave'):
            sys.modules[name] = types.ModuleType(name)
        sys.modules['nvwave'].WavePlayer = FakePlayer
        sys.modules['logHandler'].log = logging.getLogger('classic')
        sys.modules['globalPluginHandler'].GlobalPlugin = object
        import angelAudioKeeper
        player = angelAudioKeeper.Player(5)
        player.start()
        for _ in range(200):
            if player.blocks >= 4:
                break
            time.sleep(.01)
        assert player.stop() and player.blocks >= 4
        assert not player.failed and FakePlayer.frames == player.blocks * 1102
        print('PASS Python 2.7 import, PCM data, default output adapter and shutdown with a test double')
    finally:
        shutil.rmtree(home)

if __name__ == '__main__':
    main()
