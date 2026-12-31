"""Клиент аккаунта против заглушки API: вход, токен, поток ответа, ошибки."""

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from hypede_account import client


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/auth/login":
            if body["password"] != "secret" or not body["device"]:
                return self.reply(401, '{"detail": "wrong email, nickname or password"}')
            return self.reply(200, '{"handle": "ann", "displayName": "Ann", "token": "tok"}')
        if self.headers["Authorization"] != "Bearer tok":
            return self.reply(401, '{"detail": "sign in first"}')
        if body["messages"][-1]["content"] == "много":
            return self.reply(429, '{"detail": {"code": "messages_day", "message": "limit"}}')
        end = '{"error": "x", "code": "overloaded"}' if body["messages"][-1]["content"] == "занято" else '{"done": true}'
        self.reply(200, f'data: {{"delta": "Да"}}\n\ndata: {end}\n\n', "text/event-stream")


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = {"API": f"http://127.0.0.1:{self.server.server_port}", "DIR": client.Path(self.tmp.name),
                      "PROFILE": client.Path(self.tmp.name, "a.json"), "TOKEN_FILE": client.Path(self.tmp.name, "t"),
                      "_secret": lambda: (None, None)}
        self.saved = {k: getattr(client, k) for k in self.patch}
        for k, v in self.patch.items():
            setattr(client, k, v)

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(client, k, v)
        self.server.shutdown()
        self.tmp.cleanup()

    def test_flow(self):
        with self.assertRaises(client.ApiError) as wrong:
            client.sign_in("ann", "nope")
        self.assertEqual(wrong.exception.explain(), "Wrong email, nickname or password.")
        self.assertFalse(client.signed_in())
        self.assertEqual(client.sign_in("ann", "secret")["handle"], "ann")
        self.assertTrue(client.signed_in())
        self.assertEqual(os.stat(client.TOKEN_FILE).st_mode & 0o777, 0o600)
        self.assertEqual(list(client.chat([{"role": "user", "content": "?"}])), [{"delta": "Да"}, {"done": True}])
        with self.assertRaises(client.ApiError) as limit:
            list(client.chat([{"role": "user", "content": "много"}]))
        self.assertEqual(limit.exception.code, "messages_day")
        with self.assertRaises(client.ApiError) as busy:
            list(client.chat([{"role": "user", "content": "занято"}]))
        self.assertIn("overloaded right now", busy.exception.explain())
        client.sign_out()
        self.assertFalse(client.signed_in())
