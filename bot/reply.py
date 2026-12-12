class Reply(str):
    """ข้อความตอบกลับ พร้อมปุ่มและวิธีส่ง"""

    def __new__(cls, text="", markup=None, *, edit=False, toast=None, toast_alert=False):
        obj = super().__new__(cls, text)
        obj.markup = markup
        obj.edit = edit
        obj.toast = toast
        obj.toast_alert = toast_alert
        return obj
