from contextlib import contextmanager, ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

import uvicorn

from crossia.api import create_app


@contextmanager
def running_server(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config = uvicorn.Config(app, log_level="error", access_log=False)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Test server failed to start")
                time.sleep(0.02)
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(5)


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, {"OPENAI_API_KEY": ""}))
        self.root = Path(self.stack.enter_context(TemporaryDirectory()))
        self.db = self.root / "crossia.sqlite3"
        self.dist = self.root / "dist"
        self.url = self.stack.enter_context(running_server(create_app(self.db, self.dist)))
        self.opener = build_opener(ProxyHandler({}))

    def request(self, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(req, timeout=10) as response:
                body = response.read().decode()
                if response.headers.get_content_type() == "application/json":
                    body = json.loads(body)
                return response.status, body
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_archived_result_readable_by_a_fresh_application(self):
        self.assertEqual(self.request("/api/runs"), (200, {"runs": []}))
        status, run = self.request("/api/runs", {"seed": 17})
        self.assertEqual(status, 201)
        self.assertEqual((run["theory_id"], run["problem_id"]), ("diffusion", "load-balancing"))
        self.assertEqual((run["scheduler"], run["seed"]), ("local", 17))
        self.assertTrue(run["result"]["samples"])
        with running_server(create_app(self.db, self.dist)) as second_url:
            with self.opener.open(second_url + "/api/runs/" + run["id"]) as response:
                self.assertEqual(json.load(response), run)
        self.assertEqual(self.request("/api/runs"), (200, {"runs": [run]}))

    def test_random_replay_and_invalid_requests(self):
        _, catalog = self.request("/api/catalog")
        self.assertEqual(catalog["scheduler"], "local")
        first = self.request("/api/runs", {"mode": "random", "seed": 0})[1]
        second = self.request("/api/runs", {"mode": "random", "seed": 0})[1]
        self.assertEqual(first["result"], second["result"])
        self.assertEqual(first["theory_id"], second["theory_id"])
        self.assertIn({"theory_id": first["theory_id"], "problem_id": first["problem_id"]}, catalog["pairs"])
        for payload in [{"theory_id": "unknown"}, {"seed": -1}, {"mode": "recursive"}, {"seed": True}]:
            self.assertEqual(self.request("/api/runs", payload)[0], 422)
        self.assertEqual(self.request("/api/runs/missing")[0], 404)
        self.assertEqual(len(self.request("/api/runs")[1]["runs"]), 2)

    def test_model_schedule_and_invalid_output(self):
        def output(selection):
            text = json.dumps({"selection": selection, "rationale": "检验相邻节点间的负载偏差。"})
            message = {"type": "message", "content": [{"type": "output_text", "text": text}]}
            return BytesIO(json.dumps({"status": "completed", "output": [message]}).encode())

        with patch.dict(os.environ, {"OPENAI_API_KEY": "unit-test", "OPENAI_MODEL": "test-model"}):
            with patch("crossia.scheduler.urlopen", return_value=output("0")) as call:
                status, run = self.request("/api/runs", {"seed": 11})
                self.assertEqual(status, 201)
                self.assertEqual((run["scheduler"], run["scheduler_model"]), ("gpt", "test-model"))
                self.assertIn("负载偏差", run["scheduler_note"])
                self.assertEqual(call.call_args.args[0].full_url, "https://api.openai.com/v1/responses")
            with patch("crossia.scheduler.urlopen", return_value=output("outside-catalog")):
                self.assertEqual(self.request("/api/runs", {})[0], 502)
        self.assertEqual(len(self.request("/api/runs")[1]["runs"]), 1)

    def test_serve_app_and_assets(self):
        self.dist.mkdir()
        (self.dist / "index.html").write_text("<title>Crossia</title>", encoding="utf-8")
        self.assertEqual(self.request("/history"), (200, "<title>Crossia</title>"))
        self.assertEqual(self.request("/assets/missing.js")[0], 404)
        self.assertEqual(self.request("/api/missing")[0], 404)


if __name__ == "__main__":
    unittest.main()
