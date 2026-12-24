# KDX LLM — With the other KDX packs

## Working with other KDX packs

Every KDX pack works on its own; they are built to fit together. Example workflows that use all of them come
with KDX Wildcard Studio (**4 all KDX nodes**, **5 Z-Image Turbo with LLM and Resolution**).

### KDX Wildcard Studio (prompts)

[KDX Wildcard Studio](https://github.com/korodexios/ComfyUI-KDX-Wildcard-Studio) builds the prompt from wildcard
templates; KDX LLM can rewrite it before it reaches the sampler.

```
🎛️ Wildcard Studio ── prompt ──────▶ 💬 Chat prompt
                   ── system_prompt ─▶ 💬 Chat system_prompt
                   ── llm_enabled ───▶ 💬 Chat llm_enabled
💬 Chat response ──▶ CLIP Text Encode
```

- Each Wildcard Studio category can carry a **system prompt profile**: the list comes from KDX LLM's saved
  system prompts (`ComfyUI/user/kdx_llm/system_prompts/`, see [System Prompts](09-guide.md#system-prompts)).
- The **LLM** switch in the Wildcard Studio panel drives Chat's `llm_enabled`: off = no LLM call, and Chat's
  `response` is the Wildcard Studio prompt unchanged. No Switch node needed.
- Use Chat's `task_prompt` for fixed instructions around the prompt (for example a prompt-enhancer template);
  it is added only while the LLM runs.

### KDX Sweep (a summary of your notes)

[KDX Sweep](https://github.com/korodexios/ComfyUI-KDX-Sweep) sends the notes about your images to the model and shows what
they say about each sampler, model or cfg. It uses the server and the saved key of KDX LLM, nothing else to set up.

Your own page or pack can do the same with `POST /kdx_llm/ask`: `{"url", "model", "system", "prompt", "saved_key",
"timeout"}` gives `{"status": "ok", "response", "model", "cut"}` (`cut`: the token limit ended the answer), or `status`
`error` with `error`. The rules for [servers and keys](11-files-and-security.md) are the same as for the nodes.

### KDX Resolution (image size)

[KDX Resolution](https://github.com/korodexios/ComfyUI-KDX-Resolution) turns an aspect ratio into a size on the
model's grid. Let the LLM choose the ratio as part of a JSON answer:

```
📐 JSON Output Format (rewritten_prompt, aspect_ratio) → 💬 Chat ── json ──▶ 🗂️ JSON Fields
🗂️ JSON Fields aspect_ratio ──▶ 🔎 AR Extractor → 🎯 AutoRes Core → Empty Latent Image
🗂️ JSON Fields rewritten_prompt ──▶ CLIP Text Encode
```

KDX Resolution's **Prompt Extractor** can also read the ratio, size and prompt straight from Chat's
`response` (`prompt_key = rewritten_prompt`, `ar_key = aspect_ratio`). If you switch the LLM off, give the
aspect ratio its own fallback (see [Turning the LLM on/off with a switch](09-guide.md#turning-the-llm-onoff-with-a-switch)).
