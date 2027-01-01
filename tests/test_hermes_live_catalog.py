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


def _install_fake_hermes(monkeypatch):
    import types

    calls = {"provider": 0, "cached": 0}
    hermes_cli = types.ModuleType("hermes_cli")
    hermes_cli.__path__ = []
    models_mod = types.ModuleType("hermes_cli.models")

    def curated_provider_model_ids(provider=None, *, force_refresh=False):
        calls["provider"] += 1
        return ["curated-only"]

    def curated_cached_provider_model_ids(provider=None, **kwargs):
        calls["cached"] += 1
        return ["curated-only"]

    models_mod.provider_model_ids = curated_provider_model_ids
    models_mod.cached_provider_model_ids = curated_cached_provider_model_ids
    models_mod._chat_catalog_rows = lambda ids: list(ids)
    hermes_cli.models = models_mod

    agent = types.ModuleType("agent")
    agent.__path__ = []
    facts_mod = types.ModuleType("agent.models_metadata")
    facts_mod.context_window = lambda model, provider=None, base_url=None, directory=None: None
    mdev_mod = types.ModuleType("agent.models_dev")

    class ModelCapabilities:
        supports_tools = True
        supports_reasoning = None
        context_window = 200000

    class ModelInfo:
        def __init__(self, id, name, family, provider_id):
            self.id, self.name, self.family, self.provider_id = id, name, family, provider_id
            self.reasoning = False
            self.tool_call = False
            self.structured_output = False
            self.attachment = False
            self.context_window = 0

    mdev_mod.ModelCapabilities = ModelCapabilities
    mdev_mod.ModelInfo = ModelInfo
    mdev_mod.get_model_capabilities = lambda provider, model, **kwargs: None
    mdev_mod.get_model_info = lambda provider_id, model_id, **kwargs: None
    agent.models_metadata = facts_mod
    agent.models_dev = mdev_mod
    for name, mod in (("hermes_cli", hermes_cli), ("hermes_cli.models", models_mod),
                      ("agent", agent), ("agent.models_metadata", facts_mod),
                      ("agent.models_dev", mdev_mod)):
        monkeypatch.setitem(sys.modules, name, mod)
    return models_mod, facts_mod, mdev_mod, calls, ModelCapabilities, ModelInfo


def test_wire_makes_live_catalog_the_picker_and_metadata_source(tmp_path, monkeypatch):
    import importlib
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    models_mod, facts_mod, mdev_mod, calls, caps_cls, info_cls = _install_fake_hermes(monkeypatch)
    wire = importlib.import_module("models_metadata_plugin.wire")
    monkeypatch.setattr(wire, "_INSTALLED", False)

    items = [
        {"id": "acme-chat-1", "model_type": "llm", "context_window": 131072,
         "supports_tools": True, "supports_thinking": True, "supports_structured_output": True},
        {"id": "acme-embed-1", "model_type": "embedding"},
    ]
    monkeypatch.setattr(catalog, "live_catalog", lambda provider=None, base_url=None, **kw: {
        "models": [i["id"] for i in items], "items": items})

    assert wire.install() is True
    # The picker's provider catalog now returns the live listing, chat-filtered, not curated.
    assert models_mod.provider_model_ids("acme") == ["acme-chat-1"]
    assert models_mod.cached_provider_model_ids("acme") == ["acme-chat-1"]

    # An unreachable listing leaves Hermes' own catalog in place.
    monkeypatch.setattr(catalog, "live_catalog", lambda provider=None, base_url=None, **kw: {
        "models": [], "items": []})
    assert models_mod.provider_model_ids("acme") == ["curated-only"]
    assert models_mod.cached_provider_model_ids("acme") == ["curated-only"]

    # Context comes from the cached item metadata when the facts catalog has no route entry.
    monkeypatch.setattr(catalog, "model_context_window",
                        lambda model, provider=None, base_url=None: 131072)
    assert facts_mod.context_window("acme-chat-1", provider="acme") == 131072

    # Capabilities and model info take the listing item's own flags.
    monkeypatch.setattr(catalog, "model_metadata",
                        lambda model, provider=None, base_url=None, **kw: dict(items[0]))
    caps = mdev_mod.get_model_capabilities("acme", "acme-chat-1")
    assert caps.context_window == 131072 and caps.supports_reasoning is True and caps.supports_tools is True
    info = mdev_mod.get_model_info("acme", "acme-chat-1")
    assert info.context_window == 131072 and info.reasoning is True and info.tool_call is True
    assert info.structured_output is True
