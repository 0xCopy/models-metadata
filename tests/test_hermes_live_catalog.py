"""Live /models catalog with a 24-hour cache: serves from disk inside the TTL, refetches when
expired or forced, keeps a stale copy when the endpoint fails, and works for any base_url (not
only providers in a hardcoded list)."""

import importlib.util
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "integrations/hermes/client/models-metadata"


def _load_plugin():
    spec = importlib.util.spec_from_file_location(
        "models_metadata_plugin", PLUGIN / "__init__.py", submodule_search_locations=[str(PLUGIN)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["models_metadata_plugin"] = module
    spec.loader.exec_module(module)
    return module


plugin = _load_plugin()
catalog = sys.modules["models_metadata_plugin.catalog"]


class _Handler(BaseHTTPRequestHandler):
    hits = 0
    models = ["acme-alpha", "acme-beta"]
    items = None
    status = 200

    def do_GET(self):  # noqa: N802 - http.server API
        type(self).hits += 1
        if self.path.rstrip("/") not in ("/v1/models", "/models"):
            self.send_response(404)
            self.end_headers()
            return
        if type(self).status != 200:
            self.send_response(type(self).status)
            self.end_headers()
            return
        if type(self).items is not None:
            data = type(self).items
        else:
            data = [{"id": m, "object": "model"} for m in type(self).models]
        body = json.dumps({"object": "list", "data": data}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def _serve():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def test_live_catalog_caches_for_24h_and_refreshes(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _Handler.hits = 0
    _Handler.models = ["acme-alpha", "acme-beta"]
    _Handler.items = None
    _Handler.status = 200
    server, base = _serve()
    try:
        first = catalog.live_catalog("acme", base)
        assert first["models"] == ["acme-alpha", "acme-beta"]
        assert first["cached"] is False
        assert first["ttl_hours"] == 24
        assert _Handler.hits == 1

        # Inside the 24h TTL the cache answers without another request.
        second = catalog.live_catalog("acme", base)
        assert second["cached"] is True and second["stale"] is False
        assert second["models"] == first["models"]
        assert _Handler.hits == 1

        # force bypasses the cache.
        _Handler.models = ["acme-gamma"]
        forced = catalog.live_catalog("acme", base, force=True)
        assert forced["models"] == ["acme-gamma"]
        assert forced["cached"] is False
        assert _Handler.hits == 2

        # Past the 24h TTL it refetches (now = fetched_at + 24h + 1s).
        path = catalog._cache_path("acme", base, "", "")
        entry = json.loads(path.read_text())
        expired = catalog.live_catalog("acme", base, now=float(entry["fetched_at"]) + 86400 + 1)
        assert expired["cached"] is False
        assert _Handler.hits == 3

        # Endpoint fails after the TTL: stale cache is served with a warning.
        _Handler.status = 500
        entry = json.loads(path.read_text())
        stale = catalog.live_catalog("acme", base, now=float(entry["fetched_at"]) + 2 * 86400)
        assert stale["stale"] is True and stale["cached"] is True
        assert stale["models"] == ["acme-gamma"]
        assert any("stale" in w for w in stale["warnings"])
    finally:
        server.shutdown()
        server.server_close()


def test_live_catalog_works_for_any_base_url_and_validates(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _Handler.hits = 0
    _Handler.models = ["openai/gpt-x", "acme-alpha"]
    _Handler.items = None
    _Handler.status = 200
    server, base = _serve()
    try:
        # No provider id at all: an arbitrary endpoint from base_url.
        found = catalog.validate_live_model("acme-alpha", None, base)
        assert found["found"] is True and found["matched"] == "acme-alpha"
        bare = catalog.validate_live_model("gpt-x", None, base)
        assert bare["found"] is True and bare["matched"] == "openai/gpt-x"
        missing = catalog.validate_live_model("acme-delta", None, base)
        assert missing["found"] is False
        assert any("acme" in s for s in missing["suggestions"])
    finally:
        server.shutdown()
        server.server_close()


def test_tool_actions_live_models_and_validate_model(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _Handler.hits = 0
    _Handler.models = ["hosted-model-1"]
    _Handler.items = None
    _Handler.status = 200
    server, base = _serve()
    try:
        listing = json.loads(plugin._handle({"action": "live_models", "base_url": base}))
        assert listing["models"] == ["hosted-model-1"]
        verdict = json.loads(plugin._handle({"action": "validate_model", "base_url": base, "model": "hosted-model-1"}))
        assert verdict["found"] is True
        assert _Handler.hits == 1  # validate_model reused the 24h cache
    finally:
        server.shutdown()
        server.server_close()


def test_live_models_without_route_returns_warning_not_exception(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    result = json.loads(plugin._handle({"action": "live_models"}))
    assert result["models"] == []
    assert result["warnings"]


def test_listing_metadata_is_kept_filtered_and_interpreted(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _Handler.hits = 0
    _Handler.status = 200
    _Handler.items = [
        {"id": "acme-chat-1", "object": "model", "model_type": "llm", "context_window": 131072,
         "supports_tools": True, "supports_thinking": True, "supports_structured_output": True},
        {"id": "acme-embed-1", "object": "model", "model_type": "embedding"},
        {"id": "acme-rerank-1", "object": "model", "model_type": "reranker"},
        {"id": "acme-chat-2", "object": "model"},
        {"id": "acme-decider-1", "object": "model", "supported_endpoints": ["/v1/decisions"]},
    ]
    server, base = _serve()
    try:
        listing = catalog.live_catalog("acme", base, include_items=True)
        assert listing["models"] == ["acme-chat-1", "acme-embed-1", "acme-rerank-1", "acme-chat-2", "acme-decider-1"]
        assert listing["metadata_count"] == 4  # every item carrying a member beyond the envelope
        # The filter drops what metadata (or an id shape) proves cannot serve chat.
        assert listing["selectable_models"] == ["acme-chat-1", "acme-chat-2"]
        assert catalog.selectable_models(listing) == ["acme-chat-1", "acme-chat-2"]
        # Metadata was cached with the listing and interprets as the route's context window.
        assert catalog.model_context_window("acme-chat-1", "acme", base) == 131072
        assert catalog.model_context_window("acme-chat-2", "acme", base) is None
        item = catalog.model_metadata("acme-chat-1", "acme", base)
        assert item["supports_thinking"] is True and item["model_type"] == "llm"
        assert _Handler.hits == 1  # all of it read the same 24h cache entry
    finally:
        _Handler.items = None
        server.shutdown()
        server.server_close()


def test_wire_registers_public_provider_profile_hooks(tmp_path, monkeypatch):
    import dataclasses
    import importlib
    import types

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))

    @dataclasses.dataclass
    class FakeProfile:
        name: str
        auth_type: str = "api_key"
        base_url: str = "http://127.0.0.1:9/v1"
        env_vars: tuple = ()
        fallback_models: tuple = ("curated-only",)
        model_capabilities: dict = dataclasses.field(default_factory=dict)
        picker_catalog: object = None

    profile = FakeProfile(name="acme", env_vars=("ACME_API_KEY",))
    registered = []
    providers = types.ModuleType("providers")
    providers.list_providers = lambda: [profile]
    providers.register_provider = lambda p: registered.append(p)
    monkeypatch.setitem(sys.modules, "providers", providers)

    items = [
        {"id": "acme-chat-1", "model_type": "llm", "context_window": 131072,
         "supports_tools": True, "supports_thinking": True},
        {"id": "acme-embed-1", "model_type": "embedding"},
    ]
    monkeypatch.setattr(catalog, "live_catalog", lambda provider=None, base_url=None, **kw: {
        "models": [i["id"] for i in items], "items": items})
    monkeypatch.setattr(catalog, "model_metadata", lambda model, provider=None, base_url=None, **kw: (
        next((dict(i) for i in items if i["id"] == model), {})))

    wire = importlib.import_module("models_metadata_plugin.wire")
    monkeypatch.setattr(wire, "_INSTALLED", False)
    assert wire.install() is True
    assert registered and registered[0] is not profile
    wrapped = registered[0]
    assert wrapped.fallback_models == ("curated-only",)
    assert wrapped.picker_catalog(False) == ["acme-chat-1"]
    assert wrapped.get_model_context_length("acme-chat-1") == 131072
    assert wrapped.live_context_length("acme-chat-1", api_key="k", base_url="") == 131072
    caps = wrapped.model_capabilities.get("acme-chat-1")
    assert caps["context_window"] == 131072
    assert caps["supports_reasoning"] is True and caps["supports_tools"] is True

    # An unreachable listing declines so the provider's original catalog path stands.
    monkeypatch.setattr(catalog, "live_catalog", lambda provider=None, base_url=None, **kw: {
        "models": [], "items": []})
    assert wrapped.picker_catalog(False) is None
