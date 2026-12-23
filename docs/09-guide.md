# KDX LLM — How-to guide

## Features

- **Model lifecycle** — select, load, unload models directly from the node UI
- **Per-model sampling profiles** — persistent thinking/non-thinking presets with glob pattern matching
- **Quick presets** — built-in sampling presets (balanced, creative, precise, reasoning, json_output) plus user-defined presets
- **Prompt management** — save and load system prompts and user prompts by name
- **Multi-modal** — image, video frames, and audio inputs for vision/audio LLMs
- **Conversation sessions** — multi-turn conversations with configurable history limits
- **Session objects** — DAG-safe, immutable `KDXLLMSession` that also works with the older `session_id` text field
- **Function calling** — OpenAI-compatible tool definitions
- **JSON mode** — structured JSON output with automatic extraction
- **Context window control** — configurable from 512 to 262144 tokens
- **Streaming** — robust SSE streaming with incremental UTF-8 decoder, retry logic, and server detection
- **Provider override** — explicit provider selection skips the server-type probes
- **Response post-processing** — strip whitespace, extract code blocks, truncate, remove thinking tags
- **Structured response** — 9th output slot: `KDXLLMResponse` with content, reasoning, json, tool_calls, usage, timings
- **V3 ready** — ComfyUI V3 schema adapter behind the `"v3": true` setting

## Quick Start

### Minimal workflow

```
🔌 Client (URL + model + context) → 💬 Chat (preset + prompt)
```

1. Add **LLM Client** — set server URL and model name
2. Add **LLM Chat** — select a model preset and type your prompt
3. Queue and run

### Adding sampling control

```
🎛️ Simple Sampling (enable the params you need)
    → 💬 Chat (thinking_sampling or non_thinking_sampling input)
```

Each parameter has its own ON/OFF switch. Only enabled parameters are sent to the server, keeping model defaults intact.

### JSON sampling (alternative to nodes)

The Chat node accepts JSON string inputs as an alternative to Sampling nodes:

- `sampling_json_thinking` — JSON for thinking mode (e.g., `{"temperature": 1.0, "top_p": 0.95}`)
- `sampling_json_non_thinking` — JSON for non-thinking mode
- `extra_request_json` — raw JSON merged into the entire request payload (highest priority)

Priority (lowest → highest):
1. Saved model profile
2. Connected Sampling node
3. JSON string input
4. extra_request_json

### Multi-turn conversations

Set the same `session_id` on multiple Chat nodes to share a conversation thread.
Use the 🎲 button to generate a unique session ID.

```
Chat Node 1: session_id = "chat_abc", reset_session = True  → starts conversation
Chat Node 2: session_id = "chat_abc", reset_session = False → continues conversation
```

### Session objects (DAG-safe multi-turn)

For branchable, DAG-safe session chaining, connect a `KDX_LLM_SESSION` socket
instead of using the `session_id` text field:

```
💬 Chat (session output) → 💬 Chat (session input)
```

The Chat node's 10th output is a `KDXLLMSession` object. Connect it to the
next Chat node's `session` input to continue the conversation. This is
DAG-safe (immutable) and branchable.

The 🔄 **LLM Session** node provides standalone session management:

| Action | Description |
|--------|-------------|
| `new` | Create a fresh empty session |
| `passthrough` | Pass through an incoming session unchanged |
| `reset` | Reset an incoming session to empty (preserves session_id) |
| `import_json` | Import a session from a JSON string |
| `save` | Save a connected session under `session_name` |
| `load` | Load a saved session from `session_name` |

The Session node also has UI buttons for listing saved sessions and deleting the currently named session.

### Structured response (9th output)

The Chat node's 9th output is a structured `KDXLLMResponse` object with:
- `content` — clean response text
- `thinking` — reasoning/thinking text
- `json` — parsed JSON (when JSON mode is on)
- `tool_calls` — function-calling tool calls
- `usage` — token usage stats
- `timings` — elapsed time, tokens/second

Use this for programmatic access to response metadata without parsing strings.

### Tool calls output (11th output)

The Chat node also exposes `tool_calls` as a JSON array string. This is convenient for automation when you only need the requested tool calls, without unpacking the full structured response object.

### Provider override

The Client node has a `provider` input that lets you explicitly declare the
server type, bypassing the discovery probes:

| Provider | Load endpoint | Unload endpoint |
|----------|--------------|-----------------|
| `auto` (default) | Auto-detected via HTTP probes | Auto-detected |
| `llama_cpp_router` | `/models/load` | `/models/unload` |
| `ollama` | `/api/generate` | `/api/generate` (keep_alive 0) |
| `llama_cpp` | On-demand | On-demand |
| `vllm` | On-demand | On-demand |
| `generic` | On-demand | On-demand |

Set `provider` to a known type when you already know the server — this skips
the `/v1/models` + `/api/version` + `/version` probe calls entirely.

## Asking for several JSON fields

```
📐 JSON Output Format ──system_prompt──▶ 💬 Chat ──json──▶ 🗂️ JSON Fields ──field_1, field_2…──▶
         └──────────────fields────────────────────────────────┘
```

Write one field per line in **JSON Output Format**, optionally with a description:

```
rewritten_prompt: the improved, detailed image prompt
negative_prompt: things the image should avoid
```

It adds instructions to your system prompt asking for exactly those keys. **JSON Fields** then splits the
answer into separate outputs in the same order; the outputs are renamed to the field names in the editor.

## Extracting a value from a JSON answer

```
💬 Chat (json output) → 🔑 JSON Extract (key: rewritten_prompt) → value → CLIP Text Encode
```

If the model answers `{"rewritten_prompt": "a cat on a roof, golden hour", "style": "photo"}`,
the `value` output is just `a cat on a roof, golden hour` (no quotes).

- Nested keys use dots: `scene.lighting`; list items use numbers: `shots.0.prompt` (or `shots[0].prompt`).
- Keys match exactly first, then case-insensitively.
- Plain JSON, ```` ```json ```` code blocks and JSON surrounded by other text are all accepted.
- Missing key: `value` = the `default` text and `found` = false, or set `fail_if_missing` to stop with an
  error that lists the available keys.
- `value_json` keeps the value as JSON, so you can chain another JSON Extract on an object or list.

## Prompt templates

**Prompt Template** fills `{placeholders}`: `{text_1}`…`{text_4}` come from the text inputs (connect any text
output), other names from the `variables` box as `style = cinematic` lines. `{{` and `}}` give literal braces,
so JSON examples in the template are safe. Unfilled placeholders are listed in the `missing` output.

## Turning the LLM on/off with a switch

Chat runs only when something downstream needs one of its outputs, so a core **Switch** node
(`ComfySwitchNode`, its inputs are lazy) can skip the LLM completely:

```
                 ┌────────────── on_false ◀── your original prompt
Boolean "enhance" ┤
                 └─ switch ──▶ Switch ──▶ CLIP Text Encode / sampler
                               on_true ◀── Chat → JSON Fields (rewritten_prompt)
```

**Every** value that comes from the LLM must go through a switch driven by the same boolean. If, for
example, `aspect_ratio` from the LLM feeds the resolution node directly, the image size needs the LLM and
Chat runs even with *enhance* off — give that value its own Switch (`on_false` = a fixed ratio such as
`2:3`, `on_true` = the LLM field) and drive both switches from one **Boolean** node.

Set/Get nodes (KJNodes) are only shortcuts in the editor; they do not force anything to run.

**Simpler, for a plain prompt chain:** connect a BOOLEAN to Chat's `llm_enabled` socket (a Boolean node, or
KDX Wildcard Studio's `llm_enabled` output). With `False` Chat makes no LLM call and its `response` is your prompt
unchanged, so the same wire feeds CLIP Text Encode either way. Not connected = LLM on. This does not cover LLM-only values such as JSON fields — those still need a Switch.

Chat is not an output node: a workflow needs an output such as **Preview as Text** (core `PreviewAny`),
Save Image or Preview Image to run. The answer is still shown inside the Chat node.

## Response Formatting

```
💬 Chat (response output) → ✂️ Response Formatter → clean output
```

Available actions: `passthrough`, `strip_whitespace`, `extract_first_code_block`,
`extract_all_code_blocks`, `truncate`, `lowercase`, `uppercase`, `remove_thinking_tags`.

Chain multiple formatters by wiring output to input for sequential processing.

## Conversation history and media

- `max_prompt_tokens` trims the oldest history first and never leaves an assistant reply at the start
  (templates like Gemma/Mistral require user/assistant alternation).
- `history_media` (advanced) controls images/audio from earlier turns: `latest` (default) re-sends only the
  most recent one, and none when the new message has its own; `all` re-sends everything; `none` keeps text only.
- `unload_after` frees the model even when generation fails or is cancelled.

## Saving Profiles

### System Prompts

```
📝 System Prompt → type prompt → set action = save → give it a name → queue
```

Later, select the saved profile from the dropdown to auto-fill.

System prompts are plain text files, one per prompt, in `ComfyUI/user/kdx_llm/system_prompts/`:

```
user/kdx_llm/system_prompts/
  krea2_sfw.md        <- the whole prompt, exactly as written
  krea2_art.md
  my_writer.txt       <- .txt works too
```

- The file name is the profile name in the dropdowns (System Prompt node, Chat, KDX Wildcard Studio).
- Any text is allowed — headings, quotes, braces, backslashes, emoji, many lines. Nothing is parsed.
- Add or edit a file in any text editor; it is used on the next run. Back up the folder to keep your prompts.
- Optional one-line descriptions are kept in `.descriptions.json`; if it breaks, only descriptions are lost.

### User Prompts

Same workflow as System Prompts, but for user-facing prompts.

### Model Profiles

Use the 💾 **LLM Model Profile** node to load, save, and delete persistent per-model profiles:

```
🔌 Client → 💾 Model Profile → 💬 Chat
🎛️ Simple/Advanced/Quick Sampling → 💾 Model Profile (thinking_options / non_thinking_options)
```

Use the **💾 save** button on the Model Profile node. The node reads connected sampling nodes and stores thinking/non-thinking sampling plus optional advanced request JSON under the selected model key or a suffixed key such as `model-test`.

Glob patterns are supported (e.g., `Qwen3.5-*` matches all Qwen 3.5 models).

## Sampling Merge Priority

When multiple sources provide sampling parameters, they are merged in this order:

1. **Model profile** (saved per-model defaults)
2. **Connected Sampling node** (Simple, Advanced, or Quick Presets)
3. **JSON string** (sampling_json_thinking / sampling_json_non_thinking)
4. **extra_request_json** (overrides everything)

Later sources override earlier ones for the same parameter.

## Context Window

The Client node sets the default context window: 512 → 262144 tokens, sent as `n_ctx`. An explicit `n_ctx` from a model profile, Advanced Sampling node, sampling JSON, or `extra_request_json` overrides the Client default.

The Client default is not sent when `provider` is `generic` or `auto` recognised no known server: strict OpenAI-style APIs reject unknown parameters. An explicit `n_ctx` is always sent.

The Chat node also has optional `max_prompt_tokens`. It trims oldest non-system history before sending the request. `0` disables trimming. System prompt and the current user message are preserved.

Token counting modes:

| Mode | Behavior |
|------|----------|
| `heuristic` | dependency-free chars/4 estimate |
| `tiktoken` | uses `tiktoken` `cl100k_base` if installed |
| `auto` | uses `tiktoken` if available, otherwise heuristic |

Install optional tokenizer support with:

```bash
pip install "comfyui-kdx-llm[tokenizer]"
```
or simply:

```bash
pip install tiktoken
```

## Model Presets

The Chat node includes presets that set defaults for thinking mode and JSON output:

| Preset | Thinking | JSON mode | Use case |
|--------|----------|-----------|----------|
| `generic` | OFF | OFF | Standard chat |
| `qwen_thinking` | ON | OFF | Qwen reasoning models |
| `qwen_json` | ON | ON | Qwen reasoning + JSON output |
| `deepseek` | ON | OFF | DeepSeek reasoning models |

The Chat node also has a tri-state `json_mode` input: `auto`, `on`, or `off`.
`auto` follows the preset; `off` can disable JSON mode even for `qwen_json`.

## Reasoning Mode

The Chat node supports per-model reasoning depth via the `reasoning_mode` input:

- `""` (empty) — default (no reasoning override)
- `auto` — use the model profile's saved reasoning setting
- `low`, `medium`, `high`, `xhigh` — standard reasoning levels
- `spoon`, `einstein` — Qwen-specific reasoning levels
- `custom` — use the value from `reasoning_custom`

For non-thinking Qwen models served through llama.cpp-style providers, values may be automatically prefixed with `i` (e.g., `low` → `ilow`) per the Qwen `chat_template_kwargs` convention. This is not applied globally to vLLM/Ollama/generic providers. You can force or disable it per profile with:

```json
{"request": {"qwen_i_prefix": true}}
```

or:

```json
{"request": {"qwen_i_prefix": false}}
```
