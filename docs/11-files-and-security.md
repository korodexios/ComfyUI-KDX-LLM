# KDX LLM — Files, security, requirements

## File Storage

If a store file (profiles, prompts, presets, sessions) is not valid JSON — for example after a manual edit —
it is copied to `<file>.corrupt-<time>.bak` before the next save overwrites it.

All saved profiles and prompts are stored in ComfyUI's user directory (`ComfyUI/user/kdx_llm/`):

| File | Content |
|------|---------|
| `model_profiles.json` | Per-model sampling profiles |
| `system_prompts/` | Named system prompts, one `.md`/`.txt` file each (see [System Prompts](09-guide.md#system-prompts)) |
| `user_prompts.json` | Named user prompts |
| `quick_sampling_presets.json` | User-defined sampling presets; an old pack-local file is migrated here once |
| `sessions.json` | Named saved conversation sessions |

Paths can be overridden via environment variables:
- `KDX_LLM_PROFILES_FILE`
- `KDX_LLM_PROMPTS_DIR` (system prompt folder)
- `KDX_LLM_USER_PROMPTS_FILE`
- `KDX_LLM_PRESETS_FILE`
- `KDX_LLM_SESSIONS_FILE`

## Security

For the web UI proxy routes (model list, load/unload), public LLM server hosts must be explicitly whitelisted via the `KDX_ALLOWED_HOSTS` environment variable (comma-separated hostnames). Running a workflow does **not** check this list or the key list below: the nodes use the URL, `api_key` and `api_key_env` the workflow carries, so check them before running a workflow from someone else. A key typed into `api_key` is saved in the workflow and in image metadata; prefer `KDX_LLM_API_KEY`. Localhost, private, and link-local IP addresses are allowed by default.

The web UI proxy routes (model list, load/unload) only read the API key from `KDX_LLM_API_KEY`. If a Client node uses a different `api_key_env`, add that variable name to `KDX_ALLOWED_KEY_ENVS` (comma-separated); otherwise the request is rejected. This stops a remote caller from making ComfyUI send an arbitrary environment secret to a host of its choosing.

## V3 Compatibility

The pack includes a ComfyUI V3 schema adapter (`v3_adapter.py`) behind the
`KDX_LLM_V3` environment variable:

```bash
KDX_LLM_V3=1 python main.py  # V3 mode (dev/test only)
```

By default, the pack uses the V1 registration path (`NODE_CLASS_MAPPINGS`),
which works on all ComfyUI versions and registers the full node set. The V3
path is dormant until `comfy_api` v0_0_2 stabilizes.

Current V3 mode registers custom Chat and Session adapters plus best-effort generic
adapters for the remaining V1 nodes. Unsupported node types are skipped individually
if the installed `comfy_api` version cannot represent them.

## Requirements

- Python 3.10+
- `requests` (HTTP client)
- `numpy` + `Pillow` (media processing — only needed when using image/video/audio inputs)

ComfyUI venvs normally already contain these. For non-ComfyUI installs:

```bash
pip install -r requirements.txt
```
