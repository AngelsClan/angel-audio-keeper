"""Play raw stereo PCM through the current PulseAudio-compatible output."""
import shutil
import subprocess


class Output:
    def __init__(self):
        binary = shutil.which("pacat")
        if not binary:
            raise FileNotFoundError("Install the PulseAudio client utilities (pacat).")
        self.child = subprocess.Popen(
            [binary, "--playback", "--raw", "--format=s16le", "--rate=22050",
             "--channels=2", "--latency-msec=150", "--client-name=Angel Audio Keeper",
             "--stream-name=Quiet output"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            bufsize=0, close_fds=True)

    def feed(self, data):
        while data:
            n = self.child.stdin.write(data)
            if not n:
                raise BrokenPipeError("Playback stopped")
            data = data[n:]

    def interrupt(self):
        if self.child.poll() is None:
            self.child.terminate()

    def close(self):
        self.interrupt()
        self.child.stdin.close()
        try:
            self.child.wait(0.5)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait(0.5)
