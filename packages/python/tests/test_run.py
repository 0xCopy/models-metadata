"""Runs the repository's own workflows through arazzo-runner over a loopback copy of the repo, and
checks the merged layers against examples/effective/, which scripts/resolve.py writes."""
from __future__ import annotations

import functools
import hashlib
import http.server
import json
import threading
from pathlib import Path

import pytest

import models_metadata as mm

ROOT = Path(__file__).resolve().parents[3]
ROUTES = [("claude-sonnet-5.5", "anthropic"), ("claude-sonnet-5.5", "openrouter"), ("claude-sonnet-5.5", "nous"),
          ("openai", "codex_on_chatgpt_plan")]


@pytest.fixture(scope="module")
def site():
    served: list[str] = []

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            served.append(self.path)
            super().do_GET()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", served
    server.shutdown()


def expected(name):
    return json.loads((ROOT / "examples" / "effective" / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("profile,workflow", ROUTES)
def test_runner_layers_match_the_static_resolution(site, profile, workflow):
    base, served = site
    served.clear()
    result = mm.run_profile(f"{base}/arazzo/{profile}/arazzo.json", workflow, servers={"facts": f"{base}/examples"})
    want = expected(f"{profile}.{workflow}")
    assert any(path.startswith("/examples/facts/") for path in served), served
    assert result["status"] == "completed", result["steps"]
    assert result["layers"] == want["layers"]
    assert result["effective"] == want["effective"]


def listing_file(tmp_path, base, digest=None):
    path = "arazzo/claude-sonnet-5.5/arazzo.json"
    data = (ROOT / path).read_bytes()
    descriptor = {"mediaType": "application/vnd.oai.workflows+json;version=1.1.0", "size": len(data),
                  "digest": digest or "sha256:" + hashlib.sha256(data).hexdigest(), "urls": [f"{base}/{path}"]}
    listing = {"object": "list", "data": [{"id": "claude-sonnet-5.5", "object": "model", "describedby": [descriptor]}]}
    out = tmp_path / "listing.json"
    out.write_text(json.dumps(listing), encoding="utf-8")
    return str(out)


def test_a_listing_token_leads_to_the_profile_and_every_workflow_runs(site, tmp_path):
    base, _ = site
    results = mm.resolve_listing(listing_file(tmp_path, base), servers={"facts": f"{base}/examples"})
    assert [(r["model"], r["workflow"], r["status"]) for r in results] == [
        ("claude-sonnet-5.5", "anthropic", "completed"), ("claude-sonnet-5.5", "openrouter", "completed"),
        ("claude-sonnet-5.5", "nous", "completed")]


def test_a_wrong_digest_is_refused_before_anything_runs(site, tmp_path):
    base, served = site
    with pytest.raises(ValueError, match="digest mismatch"):
        mm.resolve_listing(listing_file(tmp_path, base, "sha256:" + "0" * 64), servers={"facts": f"{base}/examples"})


def test_a_failed_step_is_reported_as_failed(site):
    base, _ = site
    result = mm.run_profile(f"{base}/arazzo/claude-sonnet-5.5/arazzo.json", "openrouter",
                            servers={"facts": f"{base}/no-such-directory"})
    assert result["status"] == "failed"


def test_descriptors_of_other_media_types_are_ignored():
    listing = {"data": [{"id": "m", "describedby": [{"mediaType": "application/json", "urls": ["x"]}]}, {"id": "n"}]}
    assert mm.profile_descriptors(listing) == []


def test_dotted_outputs_set_one_value_and_missing_ones_are_live():
    layers, live = mm.outputs_to_layers({"provider": {"limit": {"context": 1}}, "account.limit.context": 5},
                                        ["provider", "account.limit.context", "provider.deployment.vram_bytes"])
    assert layers == {"provider": {"limit": {"context": 1}}, "account": {"limit": {"context": 5}}}
    assert live == ["provider.deployment.vram_bytes"]


def test_merge_is_jq_star():
    assert mm.merge({"a": {"b": 1, "c": [1]}, "d": 1}, {"a": {"c": [2]}, "d": None}) == {"a": {"b": 1, "c": [2]}, "d": None}
