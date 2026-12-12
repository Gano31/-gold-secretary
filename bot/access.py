# สิทธิ์การใช้งาน: แอดมิน (จาก .env) อนุมัติผู้ใช้คนอื่นผ่านปุ่มในแชท
from bot import keyboards, messages
from bot.reply import Reply

PENDING, APPROVED, BLOCKED = "pending", "approved", "blocked"
PAGE_SIZE = 8


class AccessMixin:
    """ใช้ร่วมกับ SecretaryBot (ต้องมี db, owner_ids, flows, _deliver)"""

    def is_admin(self, chat_id):
        return chat_id in self.owner_ids

    def is_allowed(self, chat_id):
        if not self.owner_ids or self.is_admin(chat_id):
            return True
        user = self.db.get_user(chat_id)
        return user is not None and user["status"] == APPROVED

    def _request_access(self, chat_id, text, name):
        user = self.db.get_user(chat_id)
        if user is not None and user["status"] == BLOCKED:
            return Reply(messages.access_blocked())
        if text.strip().split()[:1] != ["/start"]:
            return Reply(messages.not_owner())
        # แจ้งแอดมินครั้งเดียว กด /start ซ้ำจะไม่รบกวนอีก
        if not self.db.add_access_request(chat_id, name, now=self._now()):
            return Reply(messages.access_waiting())
        for admin_id in self.owner_ids:
            self._deliver(admin_id, Reply(messages.access_request(chat_id, name), keyboards.access_request(chat_id)))
        return Reply(messages.access_waiting())

    def _set_access(self, chat_id, status):
        """คืน False ถ้าไม่มีผู้ใช้นี้หรือสถานะเป็นแบบนั้นอยู่แล้ว"""
        user = self.db.get_user(chat_id)
        if user is None or user["status"] == status:
            return False
        self.db.set_user_status(chat_id, status, now=self._now())
        if status == APPROVED:
            self.db.register_chat(chat_id)
            self._deliver(chat_id, Reply(messages.access_granted(), keyboards.main_menu()))
        else:
            self.db.remove_chat(chat_id)
            self.flows.clear(chat_id)
        return True

    def _page_users(self, page=0):
        users = self.db.list_users()
        pages = max(1, (len(users) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = max(0, min(page, pages - 1))
        shown = users[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
        return Reply(messages.users_list(users, shown, page, pages), keyboards.users(shown, page, pages))

    def _cb_admin(self, chat_id, args):
        if not self.is_admin(chat_id) or len(args) != 2 or not args[1].lstrip("-").isdigit():
            return Reply("", toast="ปุ่มนี้ใช้ได้เฉพาะแอดมิน", toast_alert=True)
        action, value = args[0], int(args[1])
        if action == "list":
            reply = self._page_users(value)
            reply.edit = True
            return reply
        user = self.db.get_user(value)
        if user is None:
            return Reply("", toast="ไม่พบผู้ใช้นี้", toast_alert=True)
        if action == "rmask":
            return Reply(messages.access_remove_confirm(user), keyboards.access_remove(value), edit=True)
        if action not in ("ok", "no", "rm"):
            return Reply("", toast="ปุ่มนี้ไม่รองรับแล้ว", toast_alert=True)
        status = APPROVED if action == "ok" else BLOCKED
        # ปุ่มคำขอเก่าต้องไม่เปลี่ยนสถานะของคนที่ตัดสินไปแล้ว
        if action == "no" and user["status"] != PENDING:
            return Reply("", toast="คำขอนี้ตัดสินไปแล้ว")
        if not self._set_access(value, status):
            return Reply("", toast="คำขอนี้ตัดสินไปแล้ว")
        return Reply(messages.access_decided(user, status == APPROVED), keyboards.users_link(), edit=True)
