"""A real pseudo-terminal on every system, with the few operations the tests need."""

from __future__ import annotations

import os
import signal
import sys

if sys.platform == "win32":
    import ctypes

    from winpty import PtyProcess

    def spawn(*args, **kw):
        # Programs started by an editor or an agent may inherit "ignore Ctrl+C", and pass it on. A terminal that a
        # person opened has it off, and that is what these tests are about.
        ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
        return PtyProcess.spawn(*args, **kw)
else:
    import codecs
    import fcntl
    import pty
    import struct
    import termios

    class _Posix:
        """The part of winpty's PtyProcess used here, on a POSIX pseudo-terminal."""

        def __init__(self, argv, dimensions, cwd, env):
            self.exitstatus = None
            self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
            self.pid, self.fd = pty.fork()
            if self.pid == 0:
                try:
                    os.chdir(cwd)
                    self.fd = 0
                    self.setwinsize(*dimensions)
                    os.execvpe(argv[0], argv, {"TERM": "xterm-256color", **env})
                finally:
                    os._exit(127)
            self.setwinsize(*dimensions)

        def read(self, size):
            data = os.read(self.fd, size)
            if not data:
                raise EOFError
            return self._decoder.decode(data)

        def write(self, text):
            os.write(self.fd, text.encode())

        def setwinsize(self, rows, columns):
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))

        def isalive(self):
            if self.exitstatus is None:
                pid, status = os.waitpid(self.pid, os.WNOHANG)
                if pid:
                    self.exitstatus = os.waitstatus_to_exitcode(status)
            return self.exitstatus is None

        def terminate(self, force=False):
            os.kill(self.pid, signal.SIGKILL if force else signal.SIGTERM)
            os.waitpid(self.pid, 0)

    spawn = _Posix
