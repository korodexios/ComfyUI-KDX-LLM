# KDX LLM for ComfyUI

**Use your own LLM inside a ComfyUI workflow:** rewrite image prompts, describe images, hold conversations and turn
JSON answers into separate outputs. Works with llama.cpp, Ollama, vLLM, LM Studio and any server with
`/v1/chat/completions`.

![Client, Chat and the answer](docs/images/simple-chat.webp)

[Install](#install) · [First use](#first-use) · [Features](#features) · [Which node do I need?](#which-node-do-i-need) ·
[Documentation](#documentation)

## Install

**ComfyUI-Manager:** search for **KDX LLM** and install it.

**Manual:**

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/korodexios/ComfyUI-KDX-LLM.git
# restart ComfyUI
```

Update: `git pull` in that folder, restart ComfyUI, reload the browser tab (Ctrl+F5).

You need a running LLM server, for example `llama-server` (llama.cpp) or Ollama. No extra Python packages: what the
nodes use (`requests`, `numpy`, `Pillow`) is in every ComfyUI install.

## First use

1. Add **🔌 LLM Client** (menu **KDX/LLM**), enter your server's URL and click **select model**.
2. Add **💬 LLM Chat**, connect `client` and type a prompt.
3. Connect `response` to **Preview as Text** (or straight to CLIP Text Encode) and press **Run**.

The answer is streamed into the Chat node. The same graph is ready under
**Templates → ComfyUI-KDX-LLM → simple chat**. More: [Quick start](docs/01-quick-start.md).

## Features

### Several answers from one question

**📐 JSON Output Format** tells the model which fields to return; **🗂️ JSON Fields** gives each one its own output, named
after the field. No parsing, no text cutting. [How to](docs/09-guide.md#asking-for-several-json-fields)

![One prompt rewritten into a prompt and a negative prompt](docs/images/json-fields.webp)

### What else it does well

- **Your server only:** requests stay on your machine and local network. Other servers work only when you
  [allow them](docs/11-files-and-security.md#security), so a workflow from someone else cannot send your data away.
- **Keys stay out of workflows and images:** 🔑 *save key on server* keeps the key on your machine, for that one server.
- **An LLM on/off switch without a Switch node:** with `llm_enabled` off, Chat makes no call and passes your prompt
  on unchanged. [Details](docs/09-guide.md#turning-the-llm-onoff-with-a-switch)
- **Load and unload models** from the node, or free the memory automatically after the answer.
- **Settings per model:** [profiles](docs/06-sampling.md) with separate thinking and non-thinking sampling.
- **Saved prompts are plain text files** you can [edit in any editor](docs/09-guide.md#system-prompts).
- **Images, video frames and audio** as input for vision and audio models.
- **Conversations you can branch:** pass the [session](docs/04-sessions.md) from one Chat to the next.
- **Function calling, JSON mode, reasoning depth, streaming** and a context window up to 262,144 tokens.

## Which node do I need?

| I want to… | Use |
|---|---|
| connect to my server and pick a model | 🔌 Client |
| ask something and get the answer | 💬 Chat |
| change temperature, max_tokens, seed… | 🎚️ Sampling (Simple), ⚡ Quick Presets or 🔬 Sampling (Advanced) |
| remember settings per model | 💾 Model Profile (between Client and Chat) |
| give the model a role or rules | 📝 System Prompt → Chat `system_prompt_profile` |
| reuse a saved question | 📋 User Prompt → Chat `prompt` |
| put text from other nodes into a prompt | 🧩 Prompt Template → Chat `prompt` |
| get one value from a JSON answer | Chat `json` → 🔑 JSON Extract |
| get several values at once | 📐 JSON Output Format → Chat → 🗂️ JSON Fields |
| clean the answer (code block, trim, `<think>`) | ✂️ Response Formatter |
| continue a conversation | Chat `session` → next Chat (or 🔄 Session) |
| send an image | Chat `image` |
| send audio or video | 🎬 Media Settings → Chat |
| let the model call functions | 🛠️ Tool → Chat `tools` |
| find out why nothing works | 🔍 Diagnostics |
| see tokens and speed | Chat `raw` → 📈 Stats |

All 18 nodes are coloured by role, so a graph is easy to read:

<details open>
<summary><b>Blue: connection</b></summary>

![Client, Model Profile, Diagnostics](docs/images/nodes-connect.webp)
</details>
<details>
<summary><b>Cyan: chat and conversation</b></summary>

![Chat, Session](docs/images/nodes-chat.webp)
</details>
<details>
<summary><b>Green: prompts</b></summary>

![System Prompt, User Prompt, Prompt Template, JSON Output Format](docs/images/nodes-prompts.webp)
</details>
<details>
<summary><b>Purple: settings</b></summary>

![Sampling Simple and Advanced, Quick Presets, Media Settings, Tool](docs/images/nodes-settings.webp)
</details>
<details>
<summary><b>Pale blue: working with the answer</b></summary>

![JSON Extract, JSON Fields, Response Formatter, Stats](docs/images/nodes-answer.webp)
</details>

## Example workflows

In ComfyUI: **Templates → ComfyUI-KDX-LLM**, or the files in [`example_workflows/`](example_workflows). Select your
model in the Client node before running.

| Workflow | Shows |
|---|---|
| **1 simple chat** | Client → Chat: start here |
| **2 rewrite prompt as JSON fields** | Prompt Template + JSON Output Format → Chat → JSON Fields |
| **3 conversation across two Chat nodes** | the second Chat continues the first one's conversation |
| **4 describe an image** | Load Image → Chat (needs a vision model) |

## Works with the other KDX packs

```mermaid
flowchart LR
  A["🎛️ Wildcard Studio<br>writes the prompt"] --> B["💬 KDX LLM<br>improves it"]
  B --> C["🎯 KDX Resolution<br>picks the size"]
  C --> D["Your sampler"]
```

Each pack works alone: [KDX Wildcard Studio](https://github.com/korodexios/ComfyUI-KDX-Wildcard-Studio) ·
[KDX Resolution](https://github.com/korodexios/ComfyUI-KDX-Resolution). How to wire them:
[With the other KDX packs](docs/10-kdx-packs.md).

## Documentation

| | |
|---|---|
| [Quick start](docs/01-quick-start.md) | install, first workflow |
| [How-to guide](docs/09-guide.md) | JSON fields, templates, LLM switch, saved prompts, context, reasoning |
| [Nodes](docs/03-nodes.md) | every node: inputs, outputs, examples |
| [Sessions](docs/04-sessions.md) | conversations, branching, saving |
| [Sampling, profiles, reasoning](docs/06-sampling.md) | which setting wins, presets |
| [With the other KDX packs](docs/10-kdx-packs.md) | wiring to Wildcard Studio and Resolution |
| [Providers](docs/07-provider.md) | server types, loading and unloading models |
| [Response object](docs/05-response.md) | Chat's outputs in detail |
| [Files and security](docs/11-files-and-security.md) | where data is saved, allowed hosts, API keys |
| [Architecture](docs/02-architecture.md), [V3](docs/08-v3.md), [Development](docs/12-development.md) | for contributors |

## License

MIT — see [LICENSE](LICENSE).
