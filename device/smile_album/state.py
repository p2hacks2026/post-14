"""IDLE / DETECT / TRACK の状態遷移。"""
from __future__ import annotations

import enum
import logging

log = logging.getLogger(__name__)


class State(enum.Enum):
    IDLE = "IDLE"
    DETECT = "DETECT"
    TRACK = "TRACK"


class StateMachine:
    def __init__(self, idle_after_sec: float, lose_face_after_sec: float, now: float):
        self.state = State.IDLE
        self.idle_after_sec = idle_after_sec
        self.lose_face_after_sec = lose_face_after_sec
        self.last_motion = now
        self.last_face = now

    def update(self, now: float, motion: bool, faces: int | None) -> State:
        """motion: 動きの有無。faces: 顔判定をしたなら顔の数、していないなら None。"""
        if motion:
            self.last_motion = now
        if faces:
            self.last_face = now

        prev = self.state
        if self.state is State.IDLE:
            if motion:
                self.state = State.DETECT
        elif self.state is State.DETECT:
            if faces:
                self.state = State.TRACK
            elif now - self.last_motion >= self.idle_after_sec:
                self.state = State.IDLE
        elif self.state is State.TRACK:
            if now - self.last_face >= self.lose_face_after_sec:
                self.state = State.DETECT
                # DETECT に戻った直後にすぐ IDLE へ落ちないよう、動きの時刻を顔を見失った時点に揃える
                self.last_motion = max(self.last_motion, self.last_face)

        if self.state is not prev:
            log.info("状態: %s -> %s", prev.value, self.state.value)
        return self.state
