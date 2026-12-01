# KDX LLM — Development

## Development

```bash
uv sync                       # dev environment with pytest and ruff
uv run pytest -q              # unit and HTTP integration tests (no ComfyUI needed)
uv run ruff check .
```

### Testing against a real model

```bash
python tools_dev/live_test.py --url http://127.0.0.1:8080 --model <model-id>
python tools_dev/live_test.py --url ... --model ... --only json,session,vision
```

Runs the nodes directly (no ComfyUI needed) against a real OpenAI-compatible server: chat with and without
streaming, Slovak text, JSON mode, templates and JSON fields, sessions (chaining, save/load, reset, trimming),
vision (single image, batch, greyscale), tool calling, sampling limits and stop sequences, saved prompts and
diagnostics. Saved data goes to a temporary folder. Exit code 1 when any check fails.
