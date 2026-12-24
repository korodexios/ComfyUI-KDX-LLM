"""KDX LLM Client — ComfyUI-side HTTP proxy for the web UI.

The browser cannot reliably call arbitrary LLM servers because of CORS. These
small proxy routes run inside ComfyUI and reuse the same Python client as the
Chat node.

Security:
- localhost/private/link-local targets are allowed by default
- public hosts must be listed in "allowed_hosts" of the settings file
- request API keys are accepted only in POST bodies, never query strings
- ``saved_key`` from a request may only be a saved key (``key:<name>``);
  no environment variable is ever read.
- blocking HTTP calls run in a worker thread so they never stall ComfyUI's
  aiohttp event loop (UI, websocket, queue)
"""

import asyncio
import threading

try:
    import requests
except ImportError:
    requests = None

from aiohttp import web
from server import PromptServer

from ._http import LLMClient, normalize_base_url
from .access import check_key_ref, check_url
from . import key_store
from . import prompt_store
from . import user_prompt_store
from . import sampling_store
from . import quick_sampling_presets
from . import session_store
from .postprocess import parse_response
from .kdx_core.profile_resolver import match_all_profiles
import json


def _resolve_url(url: str) -> str:
    normalized = normalize_base_url(url)
    check_url(normalized)
    return normalized


async def _run_blocking(func, *args, **kwargs):
    """Run a blocking (requests-based) call off the event loop."""
    return await asyncio.to_thread(func, *args, **kwargs)


def _body_value(body: dict, key: str, default=""):
    value = body.get(key, default)
    return value if isinstance(value, str) else default


def _error_message(exc: Exception) -> str:
    if requests is not None and isinstance(exc, requests.exceptions.ConnectionError):
        return "No connection to the LLM server. Is it running, and is the address right?"
    msg = str(exc)
    lowered = msg.lower()
    if "401" in lowered or "authentication" in lowered or "api key" in lowered:
        msg += " — check the API key in the Client node (type it and use 'save key on server')."
    elif "403" in lowered:
        msg += " — the server rejected the request; check API key or host permissions."
    return msg


def _client_from_body(body: dict, check_interrupt=None) -> LLMClient:
    url = _resolve_url(_body_value(body, "url", "http://127.0.0.1:8080"))
    api_key = _body_value(body, "api_key", "")
    saved_key = check_key_ref(_body_value(body, "saved_key", ""))
    provider = _body_value(body, "provider", "auto") or "auto"

    return LLMClient(
        url,
        api_key=api_key,
        saved_key=saved_key,
        timeout=int(body.get("timeout", 30) or 30),
        max_retries=0,
        provider=provider,
        check_interrupt=check_interrupt,
    )


class _Gone(Exception):
    """The browser no longer waits for the answer."""


def _ask(body: dict, gone: threading.Event) -> dict:
    """One question, one answer, for other packs and pages. ``gone`` ends it: the server stops generating."""
    prompt = _body_value(body, "prompt", "").strip()
    if not prompt:
        raise ValueError("The prompt is empty")

    def check():
        if gone.is_set():
            raise _Gone("cancelled")

    client = _client_from_body({"timeout": 300, **body}, check)
    system, model = _body_value(body, "system", "").strip(), _body_value(body, "model", "").strip()
    messages = [{"role": "system", "content": system}] if system else []
    payload = {"messages": [*messages, {"role": "user", "content": prompt}], "stream": True}
    if model:
        payload["model"] = model
    result = parse_response(client.chat(payload))
    if not result["response"]:
        raise ValueError("The model gave no answer" + (": it used all its tokens for thinking"
                                                       if result["thinking"] else ""))
    return {
        "status": "ok",
        "response": result["response"],
        "model": result.get("model_used") or model,
        "cut": result.get("finish_reason") == "length",
    }


def _model_rows(models: list[dict]) -> list[dict]:
    result = []

    for model in models:
        if not isinstance(model, dict):
            continue

        architecture = model.get("architecture")
        architecture = architecture if isinstance(architecture, dict) else {}

        status = model.get("status")
        status = status.get("value", "unknown") if isinstance(status, dict) else "unknown"

        result.append({
            "id": model.get("id", ""),
            "status": status,
            "owned_by": model.get("owned_by", ""),
            "input_modalities": architecture.get("input_modalities", []),
            "output_modalities": architecture.get("output_modalities", []),
        })

    return result


def setup_routes():
    """Register routes once during plugin import."""
    routes = PromptServer.instance.routes

    @routes.get("/kdx_llm/prompts")
    async def get_prompt_profiles(request):
        return web.json_response({"status": "ok", "profiles": prompt_store.names(), "mtime": prompt_store.mtime()})

    @routes.get("/kdx_llm/user-prompts")
    async def get_user_prompt_profiles(request):
        return web.json_response({"status": "ok", "profiles": user_prompt_store.names(), "mtime": user_prompt_store.mtime()})

    @routes.post("/kdx_llm/models")
    async def get_models(request):
        try:
            body = await request.json()
            client = _client_from_body(body)
            models = await _run_blocking(client.get_models_raw)
            server = await _run_blocking(client.detect_server_type)

            return web.json_response({
                "status": "ok",
                "models": _model_rows(models),
                "server": server,
            })
        except Exception as exc:
            return web.json_response({
                "status": "error",
                "models": [],
                "error": _error_message(exc),
            }, status=400)

    @routes.post("/kdx_llm/running")
    async def get_running(request):
        try:
            body = await request.json()
            client = _client_from_body(body)
            models = await _run_blocking(client.get_models_raw)
            running = [
                model.get("id", "")
                for model in models
                if (model.get("status") or {}).get("value")
                in {"loaded", "loading", "sleeping"}
            ]
            return web.json_response({
                "status": "ok",
                "running": running,
                "server": await _run_blocking(client.detect_server_type),
            })
        except Exception as exc:
            return web.json_response({
                "status": "error",
                "running": [],
                "error": str(exc),
            }, status=400)

    @routes.post("/kdx_llm/load")
    async def do_load(request):
        try:
            body = await request.json()
            model = _body_value(body, "model", "").strip()
            if not model:
                raise ValueError("Model is empty")

            client = _client_from_body(body)
            result = await _run_blocking(
                client.load_model,
                model,
                wait=bool(body.get("wait", True)),
                wait_timeout=int(body.get("wait_timeout", 300) or 300),
            )
            return web.json_response(result)
        except Exception as exc:
            return web.json_response({
                "status": "error",
                "error": str(exc),
            }, status=400)

    @routes.post("/kdx_llm/ask")
    async def do_ask(request):
        gone = threading.Event()
        try:
            body = await request.json()
            task = asyncio.ensure_future(_run_blocking(_ask, body, gone))
            while not task.done():
                await asyncio.wait({task}, timeout=0.3)
                if request.transport is None or request.transport.is_closing():
                    gone.set()
            return web.json_response(task.result())
        except Exception as exc:
            return web.json_response({"status": "error", "error": _error_message(exc)}, status=400)
        finally:
            gone.set()

    @routes.get("/kdx_llm/sessions")
    async def get_sessions(request):
        return web.json_response({
            "status": "ok",
            "sessions": session_store.names(),
            "mtime": session_store.mtime(),
        })

    @routes.post("/kdx_llm/sessions/delete")
    async def delete_session(request):
        try:
            body = await request.json()
            name = _body_value(body, "name", "").strip()
            if not name:
                raise ValueError("Session name is empty")
            deleted = session_store.delete(name)
            return web.json_response({
                "status": "ok" if deleted else "not_found",
                "deleted": deleted,
                "name": name,
            })
        except Exception as exc:
            return web.json_response({
                "status": "error",
                "error": str(exc),
            }, status=400)

    @routes.get("/kdx_llm/presets")
    async def get_sampling_presets(request):
        name = request.query.get("name", "")
        if name:
            return web.json_response({
                "status": "ok",
                "name": name,
                "params": quick_sampling_presets.get_preset(name),
                "mtime": quick_sampling_presets.mtime(),
            })
        return web.json_response({
            "status": "ok",
            "presets": quick_sampling_presets.list_presets(),
            "mtime": quick_sampling_presets.mtime(),
        })

    @routes.get("/kdx_llm/profiles")
    async def get_model_profiles(request):
        model = request.query.get("model", "")
        models = sampling_store._read()
        result = match_all_profiles(model, models)
        return web.json_response({"status": "ok", "profiles": result, "mtime": sampling_store.mtime()})

    @routes.post("/kdx_llm/profiles/save")
    async def save_model_profile(request):
        try:
            body = await request.json()
            model = (body.get("model") or "").strip()
            key = (body.get("key") or model).strip() or model
            profile = body.get("profile")
            if not model or not isinstance(profile, dict):
                raise ValueError("model and profile are required")
            if not sampling_store.save_profile(key, profile):
                raise RuntimeError(f"Could not save model profile '{key}'.")
            return web.json_response({"status": "ok", "key": key})
        except Exception as exc:
            return web.json_response({"status": "error", "error": str(exc)}, status=400)

    @routes.post("/kdx_llm/profiles/delete")
    async def delete_model_profile(request):
        try:
            body = await request.json()
            key = (body.get("key") or "").strip()
            if not key:
                raise ValueError("key is required")
            if not sampling_store.delete(key):
                raise RuntimeError(f"Profile '{key}' not found.")
            return web.json_response({"status": "ok", "deleted": key})
        except Exception as exc:
            return web.json_response({"status": "error", "error": str(exc)}, status=400)

    @routes.post("/kdx_llm/keys/save")
    async def save_key(request):
        """Keep an API key on the server. The answer holds only its reference, never the key."""
        if request.content_type != "application/json":  # a plain web form from another site cannot send this
            return web.json_response({"status": "error", "error": "JSON expected"}, status=415)
        try:
            body = await request.json()
            url = _resolve_url(_body_value(body, "url"))
            ref = await _run_blocking(key_store.save, _body_value(body, "name"), _body_value(body, "api_key"), url)
            return web.json_response({"status": "ok", "ref": ref})
        except Exception as exc:
            return web.json_response({"status": "error", "error": str(exc)}, status=400)

    @routes.post("/kdx_llm/unload")
    async def do_unload(request):
        try:
            body = await request.json()
            model = _body_value(body, "model", "").strip()
            if not model:
                raise ValueError("Model is empty")

            client = _client_from_body(body)
            result = await _run_blocking(client.unload_model, model)
            return web.json_response(result)
        except Exception as exc:
            return web.json_response({
                "status": "error",
                "error": str(exc),
            }, status=400)
