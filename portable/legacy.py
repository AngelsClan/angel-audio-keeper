"""Classic NVDA 2012.1 default waveOut route for Python 2.7."""
import nvwave


class Output(object):
    def __init__(self):
        self.player = nvwave.WavePlayer(2, 22050, 16, closeWhenIdle=False)

    def feed(self, data):
        self.player.feed(data)

    def interrupt(self):
        self.player.stop()

    def close(self):
        self.player.close()
