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
| `api_keys.json` | API keys saved with 🔑 (see [Security](#security)); do not share this file |

These locations are fixed. KDX LLM reads no environment variables.

**Settings.** `settings.json` in the same folder is optional and edited by hand only; no node or button writes it:

```json
{"allowed_hosts": ["api.openai.com"], "v3": false}
```

It is read again on every check, so no restart is needed for `allowed_hosts`.

## Security

A workflow carries its own server URL and key name, so KDX LLM checks both, when a workflow runs and when you use the
buttons on the nodes. A workflow from someone else cannot send your prompt, images or keys to a server of its choice
on the internet.

**Servers.** Allowed without any setting: this machine and your local network (`localhost`, private and link-local
IP addresses, names without a dot such as `ollama`, and names ending in `.local`, `.lan`, `.internal`, `.home.arpa`
or `.localhost`). Every other server, such as a cloud API or a Tailscale address, has to be listed in
`allowed_hosts` of `user/kdx_llm/settings.json` (exact host names). A damaged settings file allows no extra host.

Redirects are not followed: enter the server's final URL.

**API keys.** Two ways, best first:

1. **Saved on the server.** Type the key into `api_key` on the Client node and click **🔑 save key on server**. The
   field is emptied and `api_key_env` becomes `key:<name>`. The key is kept in `user/kdx_llm/api_keys.json` as plain
   text (readable only by the ComfyUI user on Linux and macOS) and is only ever sent to the server (scheme, host and
   port) it was saved for. No route returns it. Save the workflow again afterwards: older files and images keep the
   key that was typed.
2. **Typed into `api_key`.** It works, but it is saved as plain text in the workflow and in every image made with it.

Environment variables are not read. Old workflows that name `KDX_LLM_API_KEY` load and send no key.

## V3 Compatibility

The pack includes a ComfyUI V3 schema adapter (`v3_adapter.py`), enabled by `"v3": true` in `settings.json`
(restart ComfyUI; dev/test only).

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
