"""処理の重さを切り替える状態のテスト。"""
from smile_album.state import State, StateMachine


def test_state_machine():
    sm = StateMachine(idle_after_sec=30, lose_face_after_sec=5, now=0)
    assert sm.update(1, motion=False, faces=None) is State.IDLE
    assert sm.update(2, motion=True, faces=None) is State.DETECT
    assert sm.update(3, motion=False, faces=0) is State.DETECT
    assert sm.update(4, motion=False, faces=2) is State.TRACK
    assert sm.update(8, motion=False, faces=0) is State.TRACK
    assert sm.update(9.5, motion=False, faces=0) is State.DETECT
    assert sm.update(20, motion=False, faces=0) is State.DETECT
    assert sm.update(40, motion=False, faces=0) is State.IDLE
