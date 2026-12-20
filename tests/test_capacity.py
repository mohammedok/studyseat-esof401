"""A deliberately wrong capacity expectation for the pipeline demonstration."""

from studyseat.library import AREAS


def test_library_capacity():
    assert len(AREAS) * 16 == 49
