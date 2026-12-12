import pytest
import requests

from bot.telegram_api import MAX_TEXT, TelegramAPI, TelegramError

TOKEN = "123456:SECRET-TOKEN"


class FakeResponse:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status

    def json(self):
        if self._data is None:
            raise ValueError("not json")
        return self._data


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json, timeout))
        if self.error:
            raise self.error
        return self.response


def test_send_ok_and_truncates_long_text():
    s = FakeSession(FakeResponse({"ok": True, "result": {}}))
    TelegramAPI(TOKEN, session=s).send(5, "ก" * 10000)
    url, payload, _ = s.calls[0]
    assert url.endswith("/sendMessage") and payload["chat_id"] == 5 and len(payload["text"]) == MAX_TEXT


def test_network_error_does_not_leak_token():
    s = FakeSession(error=requests.ConnectionError(f"failed https://api.telegram.org/bot{TOKEN}/sendMessage"))
    with pytest.raises(TelegramError) as info:
        TelegramAPI(TOKEN, session=s).send(1, "x")
    assert TOKEN not in str(info.value)


def test_telegram_rejection_and_bad_json():
    with pytest.raises(TelegramError):
        TelegramAPI(TOKEN, session=FakeSession(FakeResponse({"ok": False, "description": "chat not found"}))).send(1, "x")
    with pytest.raises(TelegramError):
        TelegramAPI(TOKEN, session=FakeSession(FakeResponse(None, 502))).send(1, "x")


def test_missing_token():
    with pytest.raises(TelegramError):
        TelegramAPI("")


def test_get_updates_offset_and_timeout():
    s = FakeSession(FakeResponse({"ok": True, "result": [{"update_id": 9}]}))
    result = TelegramAPI(TOKEN, session=s).get_updates(offset=10, timeout=30)
    _, payload, timeout = s.calls[0]
    assert result == [{"update_id": 9}] and payload["offset"] == 10 and timeout == 40


class SeqSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def post(self, url, json=None, timeout=None):
        self.calls.append((url, json, timeout))
        return self.responses.pop(0)


def ok():
    return FakeResponse({"ok": True, "result": {}})


def fail(text):
    return FakeResponse({"ok": False, "description": text})


def test_send_with_buttons_and_html_and_default_unchanged():
    s = FakeSession(ok())
    markup = {"inline_keyboard": [[{"text": "x", "callback_data": "g:menu"}]]}
    TelegramAPI(TOKEN, session=s).send(5, "<b>a</b>", reply_markup=markup, parse_mode="HTML")
    payload = s.calls[0][1]
    assert payload["parse_mode"] == "HTML" and payload["reply_markup"] == markup
    s2 = FakeSession(ok())
    TelegramAPI(TOKEN, session=s2).send(5, "plain")
    assert "parse_mode" not in s2.calls[0][1] and "reply_markup" not in s2.calls[0][1]


def test_html_rejected_falls_back_to_plain_text_once():
    s = SeqSession(fail("Bad Request: can't parse entities: Unsupported start tag"), ok())
    TelegramAPI(TOKEN, session=s).send(5, "<b>ราคา</b> &amp; ทอง", parse_mode="HTML")
    assert "parse_mode" not in s.calls[1][1] and s.calls[1][1]["text"] == "ราคา & ทอง"
    s2 = SeqSession(fail("Bad Request: chat not found"))
    with pytest.raises(TelegramError):
        TelegramAPI(TOKEN, session=s2).send(5, "x", parse_mode="HTML")


def test_long_html_is_cut_at_line_end():
    text = "\n".join("<b>บรรทัด</b>" * 3 for _ in range(500))
    s = FakeSession(ok())
    TelegramAPI(TOKEN, session=s).send(5, text, parse_mode="HTML")
    sent = s.calls[0][1]["text"]
    assert len(sent) <= MAX_TEXT and sent.count("<b>") == sent.count("</b>")


def test_edit_message_text_results():
    api = TelegramAPI(TOKEN, session=FakeSession(ok()))
    assert api.edit_message_text(5, 9, "x", parse_mode="HTML") is True
    s = SeqSession(fail("Bad Request: message is not modified: same content"))
    assert TelegramAPI(TOKEN, session=s).edit_message_text(5, 9, "x") is False
    s2 = SeqSession(fail("Bad Request: message to edit not found"))
    with pytest.raises(TelegramError):
        TelegramAPI(TOKEN, session=s2).edit_message_text(5, 9, "x")
    s3 = SeqSession(fail("can't parse entities"), ok())
    assert TelegramAPI(TOKEN, session=s3).edit_message_text(5, 9, "<b>x</b>", parse_mode="HTML") is True


def test_answer_callback_and_allowed_updates():
    s = FakeSession(ok())
    api = TelegramAPI(TOKEN, session=s)
    api.answer_callback_query("cb1", "ก" * 300, show_alert=True)
    payload = s.calls[0][1]
    assert payload["callback_query_id"] == "cb1" and len(payload["text"]) == 200 and payload["show_alert"] is True
    s2 = FakeSession(FakeResponse({"ok": True, "result": []}))
    TelegramAPI(TOKEN, session=s2).get_updates()
    assert s2.calls[0][1]["allowed_updates"] == ["message", "callback_query"]
