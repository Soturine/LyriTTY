"""Typed errors. `code` is a stable machine identifier; `exit_code` is the CLI contract."""

from __future__ import annotations


class LyrittyError(Exception):
    exit_code = 5

    def __init__(self, code: str, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint


class InputError(LyrittyError):
    """The user's file, option or project is not usable as given."""

    exit_code = 2


class DependencyError(LyrittyError):
    """Something on this machine is missing: FFmpeg, an encoder, an audio device, Qt."""

    exit_code = 3


class OutputError(LyrittyError):
    """Writing a result failed: permission, disk, existing file."""

    exit_code = 4


class Cancelled(LyrittyError):
    exit_code = 130

    def __init__(self) -> None:
        super().__init__("cancelled", "Cancelled.")
