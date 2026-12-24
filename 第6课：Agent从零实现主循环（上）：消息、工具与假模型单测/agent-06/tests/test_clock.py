import time

from agent.clock import Clock


def test_elapsed_and_remaining():
    c = Clock(deadline=1.0)
    assert c.remaining() is not None and c.remaining() > 0
    assert not c.expired()
    time.sleep(1.1)
    assert c.expired()
    assert c.remaining() == 0.0


def test_no_deadline_never_expires():
    c = Clock()
    assert c.deadline is None
    assert c.remaining() is None
    assert not c.expired()


def test_elapsed_ms_is_positive():
    c = Clock()
    time.sleep(0.01)
    assert c.elapsed_ms() > 0
