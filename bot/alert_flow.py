# สถานะการตั้งแจ้งเตือนผ่านปุ่ม เก็บไว้ในหน่วยความจำ แยกตามแชท
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

STEP_PRICE = "price"
STEP_NAME_CHOICE = "name_choice"
STEP_NAME_TEXT = "name_text"
STEP_NEAR_CHOICE = "near_choice"
STEP_NEAR_TEXT = "near_text"
STEP_REVIEW = "review"
STEP_EDIT = "edit_menu"

TEXT_STEPS = (STEP_PRICE, STEP_NAME_TEXT, STEP_NEAR_TEXT)


@dataclass
class Flow:
    fid: str
    step: str = STEP_PRICE
    price: Optional[float] = None
    label: str = ""
    near: Optional[float] = None
    from_review: bool = False  # แก้จากหน้า review เสร็จแล้วให้กลับไปหน้าเดิม
    touched: float = 0.0


class FlowStore:
    def __init__(self, ttl=600.0, now=time.time):
        self.ttl = ttl
        self._now = now
        self._lock = threading.Lock()
        self._flows: Dict[int, Flow] = {}
        self._done: Dict[int, Tuple[str, int]] = {}  # chat_id -> (fid, alert_id)

    def _expired(self, flow):
        return self._now() - flow.touched > self.ttl

    def start(self, chat_id) -> Flow:
        with self._lock:
            self._purge()
            flow = Flow(fid=secrets.token_hex(2), touched=self._now())
            self._flows[chat_id] = flow
            return flow

    def get(self, chat_id) -> Optional[Flow]:
        with self._lock:
            flow = self._flows.get(chat_id)
            if flow is None:
                return None
            if self._expired(flow):
                del self._flows[chat_id]
                return None
            flow.touched = self._now()
            return flow

    def clear(self, chat_id) -> bool:
        with self._lock:
            return self._flows.pop(chat_id, None) is not None

    def take(self, chat_id, fid) -> Optional[Flow]:
        """ดึงออกได้ครั้งเดียว กันกดยืนยันซ้ำ"""
        with self._lock:
            flow = self._flows.get(chat_id)
            if flow is None or flow.fid != fid or flow.step != STEP_REVIEW or self._expired(flow):
                return None
            del self._flows[chat_id]
            return flow

    def restore(self, chat_id, flow):
        """บันทึกไม่สำเร็จ ใส่กลับให้กดใหม่ได้"""
        with self._lock:
            if chat_id not in self._flows:
                flow.touched = self._now()
                self._flows[chat_id] = flow

    def mark_done(self, chat_id, fid, alert_id):
        with self._lock:
            self._done[chat_id] = (fid, alert_id)

    def done_alert(self, chat_id, fid) -> Optional[int]:
        with self._lock:
            done = self._done.get(chat_id)
            return done[1] if done and done[0] == fid else None

    def _purge(self):
        for chat_id in [c for c, f in self._flows.items() if self._expired(f)]:
            del self._flows[chat_id]
