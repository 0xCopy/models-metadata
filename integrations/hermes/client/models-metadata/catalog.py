"""Live provider model listings from the provider's `/models` API, cached for 24 hours.

Hermes' model pickers ship curated (hardcoded) listings per provider. This module asks the
provider's own listing endpoint instead — through the provider profile Hermes already defines
(``providers.get_provider_profile`` -> ``fetch_models``), or a generic ``{base_url}/models``
probe for any endpoint Hermes has no profile for — and keeps the answer for 24 hours in
``$HERMES_HOME/models-metadata/live-models/``.

The cache key carries the route and a digest of the credential, never the credential itself.
Within the 24-hour TTL the listing is served without opening a socket. Past the TTL a refresh
is attempted and a stale copy is served only when the refresh fails. Nothing raises; every
failure is a warning plus an empty (or stale) listing.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

TTL_SECONDS = 24 * 60 * 60
TTL_HOURS = 24
_USER_AGENT = "hermes-cli/models-metadata"


def _iso(timestamp: Optional[float]) -> str:
    if timestamp is None:
        return ""
    return datetime.fromtimestamp(float(timestamp), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hermes_home() -> Path:
    raw = os.environ.get("HERMES_HOME", "").strip()
    if raw:
        return Path(raw).expanduser()
    try:
        from hermes_constants import get_hermes_home  # type: ignore

        return Path(get_hermes_home())
    except Exception:
        return Path.home() / ".hermes"


def cache_dir() -> Path:
    return _hermes_home() / "models-metadata" / "live-models"


def _slug(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in text.strip().lower()) or "provider"


def _env(name: str) -> str:
    """Read a credential/endpoint variable through Hermes' env precedence when available."""
    try:
        from hermes_cli.config import get_env_value_prefer_dotenv  # type: ignore

        value = get_env_value_prefer_dotenv(name)
        if value:
            return str(value).strip()
    except Exception:
        pass
    return str(os.environ.get(name, "") or "").strip()


def _normalize(provider: Optional[str]) -> str:
    text = str(provider or "").strip().lower()
    if not text:
        return ""
    try:
        from hermes_cli.models import normalize_provider  # type: ignore

        return normalize_provider(text) or text
    except Exception:
        return text


def _profile(provider: str):
    if not provider:
        return None
    try:
        from providers import get_provider_profile  # type: ignore

        return get_provider_profile(provider)
    except Exception:
        return None


def _profile_env_vars(profile) -> tuple[str, ...]:
    try:
        from hermes_cli.auth import PROVIDER_REGISTRY  # type: ignore

        entry = PROVIDER_REGISTRY.get(getattr(profile, "name", ""))
        if entry is not None and getattr(entry, "api_key_env_vars", None):
            return tuple(entry.api_key_env_vars)
    except Exception:
        pass
    return tuple(getattr(profile, "env_vars", ()) or ())


def _resolve_route(provider: str, base_url: Optional[str]) -> dict[str, Any]:
    """Resolve endpoint + credential fingerprint for a provider.

    Hermes' provider registry/profile is authoritative when importable (the plugin runs inside
    Hermes); otherwise the conventional ``<PROVIDER>_API_KEY`` / ``<PROVIDER>_BASE_URL`` pair and
    the caller's ``base_url`` are used. This is what lets a provider Hermes has no hardcoded
    listing for still be listed from its own ``/models`` endpoint.
    """
    route: dict[str, Any] = {
        "provider": provider,
        "base_url": str(base_url or "").strip().rstrip("/"),
        "api_key": "",
        "api_mode": "",
        "auth_type": "",
        "profile": None,
        "warnings": [],
    }
    profile = _profile(provider)
    if profile is not None:
        route["profile"] = profile
        route["auth_type"] = str(getattr(profile, "auth_type", "") or "")
        route["api_mode"] = str(getattr(profile, "api_mode", "") or "")
        if not route["base_url"]:
            route["base_url"] = str(getattr(profile, "base_url", "") or "").strip().rstrip("/")
    if not route["base_url"] and provider:
        route["base_url"] = _env(f"{provider.upper().replace('-', '_')}_BASE_URL").rstrip("/")
    # Credential resolution: the same entry points Hermes' own model catalog uses.
    key = ""
    if provider:
        try:
            from hermes_cli.auth import resolve_api_key_provider_credentials  # type: ignore

            creds = resolve_api_key_provider_credentials(provider) or {}
            key = str(creds.get("api_key") or "").strip()
            if not route["base_url"]:
                route["base_url"] = str(creds.get("base_url") or "").strip().rstrip("/")
        except Exception:
            key = ""
    if not key and profile is not None:
        for var in _profile_env_vars(profile):
            if var.endswith("_URL") or var.endswith("_BASE_URL"):
                continue
            key = _env(var)
            if key:
                break
    if not key and provider:
        key = _env(f"{provider.upper().replace('-', '_')}_API_KEY")
    if not route["base_url"]:
        try:
            from hermes_cli.auth import PROVIDER_REGISTRY  # type: ignore

            entry = PROVIDER_REGISTRY.get(provider)
            if entry is not None:
                route["base_url"] = str(getattr(entry, "inference_base_url", "") or "").strip().rstrip("/")
        except Exception:
            pass
    route["api_key"] = key
    return route


def _credential_digest(api_key: str) -> str:
    if not api_key:
        return "anon"
    return hashlib.blake2b(api_key.encode("utf-8", errors="replace"), digest_size=8).hexdigest()


def _cache_path(provider: str, base_url: str, api_mode: str, api_key: str) -> Path:
    identity = "|".join((provider, base_url, api_mode, _credential_digest(api_key)))
    digest = hashlib.blake2b(identity.encode("utf-8", errors="replace"), digest_size=6).hexdigest()
    return cache_dir() / f"{_slug(provider or 'endpoint')}-{digest}.json"


def _read_cache(path: Path) -> Optional[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        return None
    if not isinstance(data.get("fetched_at"), (int, float)):
        return None
    data["models"] = [str(m) for m in data["models"] if isinstance(m, (str, int, float))]
    return data


def _write_cache(path: Path, entry: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(entry, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass


def _parse_listing(payload: Any) -> list[str]:
    items: Any = None
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = payload.get("data")
        if not isinstance(items, list):
            items = payload.get("models")
    if not isinstance(items, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        model_id = ""
        if isinstance(item, str):
            model_id = item
        elif isinstance(item, dict):
            raw = item.get("id", item.get("name", item.get("model")))
            if isinstance(raw, str):
                model_id = raw
        model_id = model_id.strip()
        if model_id and model_id not in seen:
            seen.add(model_id)
            out.append(model_id)
    return out


def _request_json(url: str, api_key: str, api_mode: str, timeout: float) -> Any:
    headers = {"Accept": "application/json", "User-Agent": _USER_AGENT}
    if api_key:
        if api_mode == "anthropic_messages":
            headers["x-api-key"] = api_key
            headers["anthropic-version"] = "2023-06-01"
        else:
            headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _probe_urls(base_url: str, models_url: str) -> list[str]:
    if models_url:
        return [models_url]
    base = base_url.rstrip("/")
    if not base:
        return []
    candidates = [base + "/models"]
    if base.endswith("/v1"):
        candidates.append(base[: -len("/v1")] + "/models")
    else:
        candidates.append(base + "/v1/models")
    seen: list[str] = []
    for url in candidates:
        if url not in seen:
            seen.append(url)
    return seen


def _generic_fetch(base_url: str, models_url: str, api_key: str, api_mode: str, timeout: float) -> tuple[list[str], str]:
    """GET {base_url}/models (or models_url), with the same /v1 fallback Hermes uses."""
    last_error = ""
    for url in _probe_urls(base_url, models_url):
        try:
            payload = _request_json(url, api_key, api_mode, timeout)
            models = _parse_listing(payload)
            # Anthropic-style pagination: continue while has_more and a last_id cursor is given.
            seen_cursors: set[str] = set()
            cursor = payload.get("last_id") if isinstance(payload, dict) else None
            pages = 0
            while (isinstance(payload, dict) and payload.get("has_more") and isinstance(cursor, str)
                   and cursor and cursor not in seen_cursors and pages < 20):
                seen_cursors.add(cursor)
                pages += 1
                sep = "&" if "?" in url else "?"
                payload = _request_json(f"{url}{sep}after_id={urllib.parse.quote(cursor)}", api_key, api_mode, timeout)
                for model_id in _parse_listing(payload):
                    if model_id not in models:
                        models.append(model_id)
                cursor = payload.get("last_id") if isinstance(payload, dict) else None
            if models:
                return models, url
            last_error = f"{url} returned no model ids"
        except Exception as exc:  # one candidate failing must not hide the next
            last_error = f"{url}: {type(exc).__name__}: {exc}"
    return [], last_error


def _profile_fetch(profile, base_url: Optional[str], api_key: str, timeout: float) -> list[str]:
    """Use Hermes' own provider catalog call when the profile defines one or needs no api_key."""
    try:
        from providers.base import ProviderProfile  # type: ignore

        own_fetch = type(profile).fetch_models is not ProviderProfile.fetch_models
        auth_type = str(getattr(profile, "auth_type", "") or "")
        if not own_fetch and auth_type == "api_key" and not api_key:
            return []
        models = profile.fetch_models(api_key=api_key or None, base_url=(base_url or None), timeout=timeout)
        if not models:
            return []
        return [str(m).strip() for m in models if isinstance(m, (str, int, float)) and str(m).strip()]
    except Exception:
        return []


def _fetch_live(route: dict[str, Any], timeout: float) -> tuple[list[str], str, str]:
    """Return ``(models, source, error)`` from the provider's own listing API."""
    provider = route["provider"]
    base_url = route["base_url"]
    api_key = route["api_key"]
    api_mode = route["api_mode"]
    profile = route["profile"]
    models_url = str(getattr(profile, "models_url", "") or "").strip() if profile is not None else ""
    # A caller-supplied base_url is a custom/relay endpoint: its own /models decides, not models_url.
    caller_base = str(route.get("caller_base_url") or "").strip()
    if caller_base and caller_base.rstrip("/") != str(getattr(profile, "base_url", "") or "").strip().rstrip("/"):
        models_url = ""

    if profile is not None:
        models = _profile_fetch(profile, base_url or None, api_key, timeout)
        if models:
            return models, "provider-profile", ""
    models, last_error = _generic_fetch(base_url, models_url, api_key, api_mode, timeout)
    if models:
        return models, "models-api", ""
    if not base_url:
        return [], "", "no base_url resolved for this provider; pass base_url or configure the provider"
    return [], "", last_error or "no model listing returned"


def live_catalog(
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
    *,
    force: bool = False,
    ttl_seconds: int = TTL_SECONDS,
    timeout: float = 8.0,
    now: Optional[float] = None,
) -> dict[str, Any]:
    """24-hour cached live model listing for a provider (or a bare ``base_url`` endpoint).

    Served from ``$HERMES_HOME/models-metadata/live-models/`` while younger than
    ``ttl_seconds`` (24h default) unless ``force``. Never raises.
    """
    warnings: list[str] = []
    current = time.time() if now is None else float(now)
    try:
        normalized = _normalize(provider)
        route = _resolve_route(normalized, base_url)
        route["caller_base_url"] = base_url or ""
        effective = route["base_url"] or str(base_url or "").strip().rstrip("/")
        route["base_url"] = effective
        if not normalized and not effective:
            return {"provider": "", "base_url": "", "models": [], "count": 0, "cached": False,
                    "stale": False, "fetched_at": "", "expires_at": "", "ttl_hours": TTL_HOURS,
                    "source": "", "warnings": ["pass provider or base_url to list models"]}
        name = normalized or urllib.parse.urlparse(effective).hostname or "endpoint"
        route["provider"] = name
        path = _cache_path(name, effective, route["api_mode"], route["api_key"])
        cached = _read_cache(path)
        expiry = TTL_SECONDS if ttl_seconds is None else int(ttl_seconds)
        fresh = bool(
            cached is not None
            and not force
            and current - float(cached["fetched_at"]) < expiry
        )
        if fresh:
            return {
                "provider": name,
                "base_url": cached.get("base_url", effective),
                "models": cached["models"],
                "count": len(cached["models"]),
                "cached": True,
                "stale": False,
                "fetched_at": _iso(cached["fetched_at"]),
                "expires_at": _iso(float(cached["fetched_at"]) + expiry),
                "ttl_hours": TTL_HOURS,
                "source": cached.get("source", ""),
                "warnings": warnings,
            }
        models, source, error = _fetch_live(route, timeout)
        if models:
            entry = {
                "provider": name,
                "base_url": effective,
                "api_mode": route["api_mode"],
                "fetched_at": current,
                "models": models,
                "source": source,
            }
            _write_cache(path, entry)
            return {
                "provider": name,
                "base_url": effective,
                "models": models,
                "count": len(models),
                "cached": False,
                "stale": False,
                "fetched_at": _iso(current),
                "expires_at": _iso(current + expiry),
                "ttl_hours": TTL_HOURS,
                "source": source,
                "warnings": warnings,
            }
        if error:
            warnings.append(f"live model listing failed: {error}")
        if cached is not None and cached.get("models") and not force:
            warnings.append(
                f"serving stale cache from {_iso(cached['fetched_at'])} (24h TTL expired at "
                f"{_iso(float(cached['fetched_at']) + expiry)})")
            return {
                "provider": name,
                "base_url": cached.get("base_url", effective),
                "models": cached["models"],
                "count": len(cached["models"]),
                "cached": True,
                "stale": True,
                "fetched_at": _iso(cached["fetched_at"]),
                "expires_at": _iso(float(cached["fetched_at"]) + expiry),
                "ttl_hours": TTL_HOURS,
                "source": cached.get("source", ""),
                "warnings": warnings,
            }
        return {
            "provider": name,
            "base_url": effective,
            "models": [],
            "count": 0,
            "cached": False,
            "stale": False,
            "fetched_at": _iso(current),
            "expires_at": _iso(current + expiry),
            "ttl_hours": TTL_HOURS,
            "source": "",
            "warnings": warnings,
        }
    except Exception as exc:  # never raise on a listing
        warnings.append(f"live model listing stopped early: {type(exc).__name__}: {exc}")
        return {"provider": str(provider or ""), "base_url": str(base_url or ""), "models": [],
                "count": 0, "cached": False, "stale": False, "fetched_at": "", "expires_at": "",
                "ttl_hours": TTL_HOURS, "source": "", "warnings": warnings}


def validate_live_model(
    model: str,
    provider: Optional[str] = None,
    base_url: Optional[str] = None,
    *,
    force: bool = False,
    ttl_seconds: int = TTL_SECONDS,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Is *model* in the provider's live (24h-cached) ``/models`` listing?"""
    wanted = str(model or "").strip()
    listing = live_catalog(provider, base_url, force=force, ttl_seconds=ttl_seconds, timeout=timeout)
    models = listing["models"]
    found = False
    matched = ""
    if wanted and models:
        lowered = {m.lower(): m for m in models}
        key = wanted.lower()
        if key in lowered:
            found, matched = True, lowered[key]
        elif "/" in wanted:
            # Aggregator spelling: accept the bare id when the listing carries vendor/model.
            suffix = key.split("/", 1)[1]
            for low, original in lowered.items():
                if "/" in low and low.split("/", 1)[1] == suffix:
                    found, matched = True, original
                    break
        else:
            # Listed as vendor/<wanted> (aggregators) — accept the bare model id the caller typed.
            for low, original in lowered.items():
                if "/" in low and low.split("/", 1)[1] == key:
                    found, matched = True, original
                    break
    suggestions: list[str] = []
    if not found and models and wanted:
        suggestions = difflib.get_close_matches(wanted, models, n=5, cutoff=0.4)
    message = ""
    if found:
        message = f"`{wanted}` is listed by {listing['provider'] or listing['base_url']} (as `{matched}`)."
    elif models:
        message = f"`{wanted}` was not found in the live model listing of {listing['provider'] or listing['base_url']}."
        if suggestions:
            message += " Closest listed models: " + ", ".join(suggestions) + "."
    elif listing["warnings"]:
        message = "could not verify: " + "; ".join(listing["warnings"])
    return {
        "model": wanted,
        "provider": listing["provider"],
        "base_url": listing["base_url"],
        "found": found,
        "matched": matched,
        "suggestions": suggestions,
        "message": message,
        "count": listing["count"],
        "cached": listing["cached"],
        "stale": listing["stale"],
        "fetched_at": listing["fetched_at"],
        "expires_at": listing["expires_at"],
        "ttl_hours": listing["ttl_hours"],
        "warnings": listing["warnings"],
    }
