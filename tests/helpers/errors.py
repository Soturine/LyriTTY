"""The error code is the contract: messages get translated and reworded."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from lyritty.errors import LyrittyError


@contextmanager
def refused(code: str) -> Iterator[None]:
    with pytest.raises(LyrittyError) as err:
        yield
    assert err.value.code == code
