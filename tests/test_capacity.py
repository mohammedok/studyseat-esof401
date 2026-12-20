"""The six tables provide 48 study seats."""

from studyseat.library import AREAS


def test_library_capacity():
    assert len(AREAS) * 16 == 48
