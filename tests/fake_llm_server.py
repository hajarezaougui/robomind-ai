"""Local OpenAI-compatible chat-completions stub (same wire protocol as Groq) used ONLY by tests and UI verification.
It returns canned text, so it validates plumbing (auth header, SSE streaming, JSON planning) - not model quality.
Run standalone:  python tests/fake_llm_server.py 9911 [delay_seconds_per_chunk]"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

ANSWER = "Base mounting bolts M8 must be tightened to 24 N·m [1]."


class FakeGroq(BaseHTTPRequestHandler):
    log: list = []
    delay = 0.0

    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        FakeGroq.log.append((self.path, self.headers.get("authorization"), body.get("stream", False)))
        system = body["messages"][0]["content"]
        if "supervisor" in system:
            text = json.dumps({"standalone_question": "What is the torque for M8 base bolts?", "needs_analysis": False,
                               "search_queries": ["torque M8 base bolts", "couple de serrage boulons M8"]})
        elif "verify answers" in system:
            text = json.dumps({"unsupported": []})
        else:
            text = ANSWER
        if body.get("stream"):
            self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
            for piece in [text[i:i + 6] for i in range(0, len(text), 6)]:
                self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n".encode()); self.wfile.flush()
                time.sleep(FakeGroq.delay)
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            out = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
            self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(out)


if __name__ == "__main__":
    FakeGroq.delay = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    HTTPServer(("127.0.0.1", int(sys.argv[1])), FakeGroq).serve_forever()
