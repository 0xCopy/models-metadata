#!/usr/bin/env python3
"""A mock OpenAI-compatible LLM host for testing models-metadata clients.

It serves models whose /v1/models items carry ``describedby``: one OCI content descriptor of a facts
document (layer ``provider``) with the served limits, the way the host integrations in this directory
do (see ../CONTRACT.md). Chat and completion requests get a short canned answer. A request that does
not fit the served context gets the 400 a real server returns, so a client test can show that the
client read the served limit instead of guessing one.

Standard library only (Python 3.9+). Run it:

    python3 mock_llm.py --port 8000 --model mock-1 --context 4096 --output 512

The first line on stdout is ``listening http://HOST:PORT``. Import it from a test:

    server, url = serve([Model("mock-1", context=4096)])
    ...
    server.shutdown()
"""

import argparse
import base64
import hashlib
import json
import math
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

SCHEMA = "https://0xcopy.github.io/models-metadata/schemas/facts.v0.json"

# How a listing item carries its facts (CONTRACT.md, host rule 7, and the client cases a test needs).
MODES = ("inline", "url", "both", "none", "bad-digest", "bad-size", "bad-base64", "unknown-key", "yaml")


class Model:
    """One served model and the facts the mock publishes for it. None means unknown: not published."""

    def __init__(self, id: str, context: Optional[int] = 4096, output: Optional[int] = None,
                 trained: Optional[int] = None, slots: Optional[int] = None, engine: Optional[str] = "mock",
                 extra: Optional[Dict[str, Any]] = None) -> None:
        self.id = id
        self.context = context
        self.output = output
        self.trained = trained
        self.slots = slots
        self.engine = engine
        self.extra = extra or {}

    def facts(self) -> Dict[str, Any]:
        doc: Dict[str, Any] = {"$schema": SCHEMA, "layer": "provider"}
        limit = {}
        if self.context is not None:
            limit["context"] = self.context
        if self.output is not None:
            limit["output"] = self.output
        if self.trained is not None:
            limit["trained_context"] = self.trained
        if limit:
            doc["limit"] = limit
        if self.slots is not None:
            doc["rate_limits"] = {"concurrency": {"slots": self.slots, "scope": "deployment"}}
        if self.engine:
            doc["deployment"] = {"engine": self.engine}
        for key, value in self.extra.items():
            doc[key] = value
        return doc


def encode(doc: Dict[str, Any]) -> bytes:
    """The bytes a descriptor's digest and size are taken over: compact JSON, UTF-8."""
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def descriptor(data: bytes, inline: bool = True, url: Optional[str] = None,
               media_type: str = "application/json") -> Dict[str, Any]:
    """An OCI content descriptor for data: the bytes inline (base64) and/or at url."""
    out: Dict[str, Any] = {
        "mediaType": media_type,
        "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
        "size": len(data),
    }
    if url:
        out["urls"] = [url]
    if inline:
        out["data"] = base64.b64encode(data).decode("ascii")
    return out


def to_yaml(doc: Any, indent: int = 0) -> str:
    """A small YAML writer for the facts the mock publishes (maps, lists, scalars): no dependency."""
    pad = "  " * indent
    if isinstance(doc, dict):
        lines = []
        for key, value in doc.items():
            name = json.dumps(key) if key.startswith("$") else key
            if isinstance(value, (dict, list)) and value:
                lines.append("%s%s:\n%s" % (pad, name, to_yaml(value, indent + 1)))
            else:
                lines.append("%s%s: %s" % (pad, name, json.dumps(value)))
        return "\n".join(lines)
    if isinstance(doc, list):
        return "\n".join("%s- %s" % (pad, json.dumps(item)) for item in doc)
    return pad + json.dumps(doc)


class Host:
    """The models and the listing mode; the request log a test reads."""

    def __init__(self, models: List[Model], mode: str = "inline", reply: str = "mock reply",
                 api_key: Optional[str] = None) -> None:
        if mode not in MODES:
            raise ValueError("mode must be one of %s" % ", ".join(MODES))
        self.models = {m.id: m for m in models}
        self.mode = mode
        self.reply = reply
        self.api_key = api_key
        self.base_url = ""
        self.log: List[Dict[str, Any]] = []
        self.lock = threading.Lock()
        self.counter = 0

    def facts_bytes(self, model: Model) -> Tuple[bytes, str]:
        doc = model.facts()
        if self.mode == "unknown-key":
            doc["limit"] = dict(doc.get("limit", {}), served_context_tokens=model.context)
        if self.mode == "yaml":
            return (to_yaml(doc) + "\n").encode("utf-8"), "application/yaml"
        return encode(doc), "application/json"

    def item(self, model: Model) -> Dict[str, Any]:
        item: Dict[str, Any] = {"id": model.id, "object": "model", "created": 1764633600, "owned_by": "mock"}
        if self.mode == "none":
            return item
        data, media_type = self.facts_bytes(model)
        url = "%s/facts/%s.json" % (self.base_url, model.id)
        inline = self.mode != "url"
        with_url = self.mode in ("url", "both")
        desc = descriptor(data, inline=inline, url=url if with_url else None, media_type=media_type)
        if self.mode == "bad-digest":
            desc["digest"] = "sha256:" + "0" * 64
        elif self.mode == "bad-size":
            desc["size"] = len(data) + 1
        elif self.mode == "bad-base64":
            desc["data"] = "!!not base64!!"
        item["describedby"] = [desc]
        return item

    def listing(self) -> Dict[str, Any]:
        return {"object": "list", "data": [self.item(m) for m in self.models.values()]}

    def next_id(self) -> int:
        with self.lock:
            self.counter += 1
            return self.counter

    def record(self, entry: Dict[str, Any]) -> None:
        with self.lock:
            self.log.append(entry)


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return ""


def prompt_tokens(body: Dict[str, Any]) -> int:
    """The mock's token count of a prompt: one token per 4 UTF-8 bytes of its text, at least 1."""
    if "messages" in body:
        parts = []
        for message in body.get("messages") or []:
            if not isinstance(message, dict):
                continue
            parts.append(_text_of(message.get("content")))
            for call in message.get("tool_calls") or []:
                parts.append(json.dumps(call.get("function", {}).get("arguments", "")))
        text = "\n".join(parts)
    else:
        prompt = body.get("prompt", "")
        text = prompt if isinstance(prompt, str) else "\n".join(str(p) for p in prompt)
    for tool in body.get("tools") or []:
        text += json.dumps(tool)
    return max(1, math.ceil(len(text.encode("utf-8")) / 4))


def requested_output(body: Dict[str, Any]) -> Optional[int]:
    for key in ("max_completion_tokens", "max_tokens"):
        value = body.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


class Handler(BaseHTTPRequestHandler):
    host: Host  # set on the class made by serve()
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # the request log replaces the default
        pass

    def _send(self, status: int, body: Any, content_type: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status: int, message: str, type_: str, code: Optional[str] = None,
               param: Optional[str] = None) -> None:
        self._send(status, {"error": {"message": message, "type": type_, "param": param, "code": code}})

    def _authorized(self) -> bool:
        if not self.host.api_key:
            return True
        return self.headers.get("Authorization", "") == "Bearer " + self.host.api_key

    def _path(self) -> str:
        path = urlsplit(self.path).path.rstrip("/") or "/"
        return path

    def do_GET(self) -> None:
        path = self._path()
        entry: Dict[str, Any] = {"method": "GET", "path": path}
        try:
            if path == "/health":
                entry["status"] = 200
                return self._send(200, {"status": "ok"})
            if not self._authorized():
                entry["status"] = 401
                return self._error(401, "Incorrect API key provided.", "invalid_request_error", "invalid_api_key")
            if path in ("/v1/models", "/models"):
                entry["status"] = 200
                return self._send(200, self.host.listing())
            for prefix in ("/v1/models/", "/models/"):
                if path.startswith(prefix):
                    model = self.host.models.get(path[len(prefix):])
                    if model is None:
                        entry["status"] = 404
                        return self._error(404, "The model does not exist.", "invalid_request_error",
                                           "model_not_found")
                    entry["status"] = 200
                    return self._send(200, self.host.item(model))
            if path.startswith("/facts/") and path.endswith(".json"):
                model = self.host.models.get(path[len("/facts/"):-len(".json")])
                if model is None:
                    entry["status"] = 404
                    return self._error(404, "No facts for that model.", "invalid_request_error", "model_not_found")
                data, media_type = self.host.facts_bytes(model)
                entry["status"] = 200
                return self._send(200, data, media_type)
            entry["status"] = 404
            return self._error(404, "Unknown path %s" % path, "invalid_request_error")
        finally:
            self.host.record(entry)

    def do_POST(self) -> None:
        path = self._path()
        entry: Dict[str, Any] = {"method": "POST", "path": path}
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not self._authorized():
                entry["status"] = 401
                return self._error(401, "Incorrect API key provided.", "invalid_request_error", "invalid_api_key")
            chat = path in ("/v1/chat/completions", "/chat/completions")
            if not chat and path not in ("/v1/completions", "/completions"):
                entry["status"] = 404
                return self._error(404, "Unknown path %s" % path, "invalid_request_error")
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                entry["status"] = 400
                return self._error(400, "The body is not JSON.", "invalid_request_error")
            model = self.host.models.get(body.get("model", ""))
            entry["model"] = body.get("model")
            if model is None:
                entry["status"] = 404
                return self._error(404, "The model `%s` does not exist." % body.get("model"),
                                   "invalid_request_error", "model_not_found", "model")
            tokens = prompt_tokens(body)
            asked = requested_output(body)
            entry.update(prompt_tokens=tokens, max_tokens=asked, stream=bool(body.get("stream")))
            if model.output is not None and asked is not None and asked > model.output:
                entry["status"] = 400
                return self._error(400, "max_tokens is too large: %d. This model supports at most %d completion "
                                   "tokens, whereas you provided %d." % (asked, model.output, asked),
                                   "invalid_request_error", "max_tokens_exceeded", "max_tokens")
            if model.context is not None and tokens + (asked or 0) > model.context:
                entry["status"] = 400
                return self._error(400, "This model's maximum context length is %d tokens. However, you requested "
                                   "%d tokens (%d in the messages, %d in the completion). Please reduce the length "
                                   "of the messages or completion." % (model.context, tokens + (asked or 0), tokens,
                                                                       asked or 0),
                                   "invalid_request_error", "context_length_exceeded", "messages")
            words = self.host.reply.split(" ")
            if asked is not None:
                words = words[:max(asked, 0)]
            completion = max(1, math.ceil(len(" ".join(words).encode("utf-8")) / 4)) if words else 0
            usage = {"prompt_tokens": tokens, "completion_tokens": completion, "total_tokens": tokens + completion}
            ident = "%s-mock-%d" % ("chatcmpl" if chat else "cmpl", self.host.next_id())
            created = int(time.time())
            entry["status"] = 200
            if body.get("stream"):
                return self._stream(chat, ident, created, model.id, words, usage, body)
            text = " ".join(words)
            if chat:
                choice = {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}
                return self._send(200, {"id": ident, "object": "chat.completion", "created": created,
                                        "model": model.id, "choices": [choice], "usage": usage})
            choice = {"index": 0, "text": text, "finish_reason": "stop", "logprobs": None}
            return self._send(200, {"id": ident, "object": "text_completion", "created": created,
                                    "model": model.id, "choices": [choice], "usage": usage})
        finally:
            self.host.record(entry)

    def _stream(self, chat: bool, ident: str, created: int, model: str, words: List[str],
                usage: Dict[str, int], body: Dict[str, Any]) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        kind = "chat.completion.chunk" if chat else "text_completion"

        def event(choices: List[Dict[str, Any]], extra: Optional[Dict[str, Any]] = None) -> None:
            chunk = {"id": ident, "object": kind, "created": created, "model": model, "choices": choices}
            if extra:
                chunk.update(extra)
            self.wfile.write(("data: %s\n\n" % json.dumps(chunk)).encode("utf-8"))
            self.wfile.flush()

        if chat:
            event([{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}])
        for n, word in enumerate(words):
            piece = word if n == 0 else " " + word
            if chat:
                event([{"index": 0, "delta": {"content": piece}, "finish_reason": None}])
            else:
                event([{"index": 0, "text": piece, "finish_reason": None}])
        if chat:
            event([{"index": 0, "delta": {}, "finish_reason": "stop"}])
        else:
            event([{"index": 0, "text": "", "finish_reason": "stop"}])
        if (body.get("stream_options") or {}).get("include_usage"):
            event([], {"usage": usage})
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def serve(models: List[Model], mode: str = "inline", host: str = "127.0.0.1", port: int = 0,
          reply: str = "mock reply", api_key: Optional[str] = None) -> Tuple[ThreadingHTTPServer, str]:
    """Start the mock in a daemon thread. Returns (server, base URL); server.host is the Host (its log)."""
    state = Host(models, mode=mode, reply=reply, api_key=api_key)
    handler = type("MockHandler", (Handler,), {"host": state})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    url = "http://%s:%d" % (host, server.server_address[1])
    state.base_url = url
    server.host = state  # type: ignore[attr-defined]
    threading.Thread(target=server.serve_forever, name="mock-llm", daemon=True).start()
    return server, url


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="A mock OpenAI-compatible host whose /v1/models carries "
                                                 "models-metadata facts (integrations/CONTRACT.md).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0, help="0 picks a free port")
    parser.add_argument("--model", action="append", help="a model id (repeat for several; default mock-1)")
    parser.add_argument("--context", type=int, default=4096, help="served context, tokens (0: not published)")
    parser.add_argument("--output", type=int, default=0, help="output cap, tokens (0: not published)")
    parser.add_argument("--trained", type=int, default=0, help="trained context, tokens (0: not published)")
    parser.add_argument("--slots", type=int, default=0, help="decode slots (0: not published)")
    parser.add_argument("--engine", default="mock", help="deployment.engine ('' : not published)")
    parser.add_argument("--mode", default="inline", choices=MODES, help="how the listing carries the facts")
    parser.add_argument("--reply", default="mock reply", help="the text every completion answers")
    parser.add_argument("--api-key", default=None, help="require 'Authorization: Bearer KEY'")
    parser.add_argument("--log", default=None, help="append one JSON line per request to this file")
    args = parser.parse_args(argv)
    models = [Model(m, context=args.context or None, output=args.output or None, trained=args.trained or None,
                    slots=args.slots or None, engine=args.engine or None) for m in (args.model or ["mock-1"])]
    server, url = serve(models, mode=args.mode, host=args.host, port=args.port, reply=args.reply,
                        api_key=args.api_key)
    print("listening %s" % url, flush=True)
    written = 0
    try:
        while True:
            time.sleep(0.2)
            log = server.host.log  # type: ignore[attr-defined]
            if len(log) > written:
                lines = "".join(json.dumps(entry) + "\n" for entry in log[written:])
                written = len(log)
                if args.log:
                    with open(args.log, "a", encoding="utf-8") as handle:
                        handle.write(lines)
                else:
                    sys.stderr.write(lines)
                    sys.stderr.flush()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
