"""Motori compatibili con OpenAI (LM Studio, llama.cpp, Jan, vLLM): traduzione delle richieste e delle risposte.
Un finto server locale risponde come quei programmi, compresi i casi scomodi (argomenti a pezzi, ragionamento a parte)."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from fakes import C

backend = C.backend


class FakeServer(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        FakeServer.seen.append(("GET", self.path, dict(self.headers), None))
        if self.path == "/v1/models":
            self._json(200, {"data": [{"id": "qwen3-8b"}, {"id": "gemma-3-12b"}]})
        else:
            self._json(404, {"error": "no"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeServer.seen.append(("POST", self.path, dict(self.headers), body))
        if self.path == "/v1/embeddings":
            self._json(200, {"data": [{"index": 1, "embedding": [0.0, 1.0]}, {"index": 0, "embedding": [1.0, 0.0]}]})
            return
        if body["model"] == "broken":
            self._json(400, {"error": {"message": "context length exceeded"}})
            return
        if not body.get("stream"):
            self._json(200, {"choices": [{"message": {"content": '{"ok": true}', "reasoning_content": "hmm"}}],
                             "usage": {"prompt_tokens": 12, "completion_tokens": 3}})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunks = [{"choices": [{"delta": {"reasoning_content": "Penso"}}]},
                  {"choices": [{"delta": {"content": "Ciao "}}]},
                  {"choices": [{"delta": {"content": "mondo"}}]},
                  {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "run_python", "arguments": '{"co'}}]}}]},
                  {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'de": "print(1)"}'}}]}}]},
                  {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
                  {"choices": [], "usage": {"prompt_tokens": 40, "completion_tokens": 9}}]
        for c in chunks:
            self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


class OpenAIBackendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeServer)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        FakeServer.seen.clear()
        self.b = backend.Backend({"backend": "openai", "openai_url": self.url + "/", "openai_key": "sk-test"}, None)

    def test_models_and_status(self):
        self.assertEqual(self.b.models(), ["gemma-3-12b", "qwen3-8b"])
        ok, text = self.b.ensure()
        self.assertTrue(ok)
        self.assertIn("2 modelli", text)
        self.assertEqual(FakeServer.seen[0][2].get("Authorization"), "Bearer sk-test")

    def test_stream_text_reasoning_tool_calls_and_usage(self):
        out = list(self.b.chat({"model": "m", "messages": [{"role": "user", "content": "x"}], "think": False}))
        text = "".join(d["message"].get("content", "") for d in out)
        thinking = "".join(d["message"].get("thinking", "") for d in out)
        self.assertEqual((text, thinking), ("Ciao mondo", "Penso"))
        last = out[-1]
        self.assertTrue(last["done"])
        self.assertEqual(last["message"]["tool_calls"], [{"id": "c1", "function": {"name": "run_python", "arguments": {"code": "print(1)"}}}])
        self.assertEqual((last["prompt_eval_count"], last["eval_count"]), (40, 9))
        sent = FakeServer.seen[-1][3]
        self.assertEqual(sent["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(sent["stream_options"], {"include_usage": True})

    def test_once_and_json_schema(self):
        r = self.b.chat_once({"model": "m", "messages": [{"role": "user", "content": "x"}], "format": {"type": "object"}})
        self.assertEqual(json.loads(r["message"]["content"]), {"ok": True})
        self.assertEqual(r["message"]["thinking"], "hmm")
        self.assertEqual(FakeServer.seen[-1][3]["response_format"]["type"], "json_schema")

    def test_server_error_is_readable(self):
        with self.assertRaises(RuntimeError) as cm:
            list(self.b.chat({"model": "broken", "messages": []}))
        self.assertIn("context length exceeded", str(cm.exception))

    def test_embeddings_in_input_order(self):
        self.assertEqual(self.b.embed("e", ["a", "b"]), [[1.0, 0.0], [0.0, 1.0]])

    def test_server_down(self):
        b = backend.Backend({"backend": "openai", "openai_url": "http://127.0.0.1:9/v1"}, None)
        ok, text = b.ensure()
        self.assertFalse(ok)
        self.assertIn("non risponde", text)


class TranslationTest(unittest.TestCase):
    def test_history_with_tools_and_images(self):
        body = {"model": "m", "think": True, "options": {"temperature": 0.3, "num_ctx": 32768, "num_predict": 24},
                "messages": [{"role": "system", "content": "s"},
                             {"role": "user", "content": "guarda", "images": ["QUJD"]},
                             {"role": "assistant", "content": "", "tool_calls": [
                                 {"function": {"name": "search_document", "arguments": {"query": "x"}}},
                                 {"function": {"name": "run_python", "arguments": {"code": "1"}}}]},
                             {"role": "tool", "tool_name": "run_python", "content": "1"},
                             {"role": "tool", "tool_name": "search_document", "content": "trovato"}]}
        o = backend.to_openai(body)
        user = o["messages"][1]["content"]
        self.assertEqual(user[1], {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}})
        a = o["messages"][2]
        self.assertIsNone(a["content"])
        ids = {c["function"]["name"]: c["id"] for c in a["tool_calls"]}
        self.assertEqual(json.loads(a["tool_calls"][0]["function"]["arguments"]), {"query": "x"})
        self.assertEqual(o["messages"][3]["tool_call_id"], ids["run_python"])          # abbinati per nome, non per posizione
        self.assertEqual(o["messages"][4]["tool_call_id"], ids["search_document"])
        self.assertEqual((o["temperature"], o["max_tokens"]), (0.3, 24))
        self.assertNotIn("chat_template_kwargs", o)
        self.assertNotIn("num_ctx", json.dumps(o))

    def test_ollama_is_default(self):
        self.assertFalse(backend.is_openai({}))
        self.assertEqual(backend.Backend({}, None).name(), "Ollama")


if __name__ == "__main__":
    unittest.main()
