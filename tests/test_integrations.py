"""The integration kit: the mock host follows the host rules of integrations/CONTRACT.md, and the
probe tells a conforming listing from each broken one a client must survive."""

import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "integrations" / "mock-llm"
sys.path.insert(0, str(KIT))

import mock_llm  # noqa: E402
import probe  # noqa: E402


@pytest.fixture
def host():
    started = []

    def start(mode="inline", **facts):
        facts.setdefault("context", 3000)
        server, url = mock_llm.serve([mock_llm.Model("mock-1", **facts)], mode=mode)
        started.append(server)
        return server, url

    yield start
    for server in started:
        server.shutdown()


def post(url, body):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_the_listing_carries_inline_facts_that_verify(host):
    _, url = host(output=256, trained=32768, slots=2)
    code, results = probe.probe(url, expect_context=3000)
    assert code == 0, results
    facts = results[0]["facts"]
    assert facts["layer"] == "provider"
    assert facts["limit"] == {"context": 3000, "output": 256, "trained_context": 32768}
    assert facts["rate_limits"]["concurrency"] == {"slots": 2, "scope": "deployment"}


def test_the_published_context_is_the_one_the_host_enforces(host):
    _, url = host()
    code, results = probe.probe(url, context_check=True)
    assert code == 0
    assert results[0]["context_check"]["verdict"] == "enforced"
    status, answer = post(url + "/v1/chat/completions",
                          {"model": "mock-1", "max_tokens": 16, "messages": [{"role": "user", "content": "hi"}]})
    assert status == 200 and answer["choices"][0]["message"]["content"]
    status, answer = post(url + "/v1/chat/completions",
                          {"model": "mock-1", "max_tokens": 16, "messages": [{"role": "user", "content": "x" * 20000}]})
    assert status == 400 and answer["error"]["code"] == "context_length_exceeded"


@pytest.mark.parametrize("mode,expected", [
    ("both", 0),
    ("yaml", 0),
    ("url", 1),            # H4: the bytes travel inline
    ("bad-digest", 1),
    ("bad-size", 1),
    ("bad-base64", 1),
    ("unknown-key", 1),    # the schema refuses the member a lenient client only warns about
    ("none", 2),
])
def test_the_probe_tells_each_mode_apart(host, mode, expected):
    if mode == "yaml":
        pytest.importorskip("yaml")
    _, url = host(mode=mode)
    code, results = probe.probe(url)
    assert code == expected, results


def test_a_wrong_published_number_fails_the_probe(host):
    _, url = host()
    code, results = probe.probe(url, expect_context=4096)
    assert code == 1
    assert "limit.context is 3000, expected 4096" in results[0]["errors"]


def test_streaming_reports_usage_when_asked(host):
    _, url = host()
    body = json.dumps({"model": "mock-1", "stream": True, "stream_options": {"include_usage": True},
                       "messages": [{"role": "user", "content": "hi"}]}).encode()
    request = urllib.request.Request(url + "/v1/chat/completions", data=body,
                                     headers={"Content-Type": "application/json"})
    events = urllib.request.urlopen(request).read().decode().split("\n\n")
    assert events[-2] == "data: [DONE]"
    assert json.loads(events[-3][len("data: "):])["usage"]["prompt_tokens"] >= 1


def test_the_command_line_serves_and_probes():
    server = subprocess.Popen([sys.executable, str(KIT / "mock_llm.py"), "--port", "0", "--context", "12345"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        url = server.stdout.readline().split()[-1]
        done = subprocess.run([sys.executable, str(KIT / "probe.py"), url, "--expect-context", "12345"],
                              capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stdout + done.stderr
        assert json.loads(done.stdout.splitlines()[0])["facts"]["limit"]["context"] == 12345
    finally:
        server.terminate()
        server.wait(10)
