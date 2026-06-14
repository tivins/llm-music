# Music — Stable Audio 3 Medium

Minimal CLI and HTTP API around [Stable Audio 3](https://github.com/Stability-AI/stable-audio-3) (**Medium** model) to generate instrumental music from a text prompt. The CLI writes WAV or MP3 files; the API returns MP3 as base64 in JSON. MP3 output embeds generation parameters (prompt, seed, date, etc.) as ID3 tags.

## Context for AI agents / developers

| Item | Value |
|------|-------|
| Language | Python 3.11 |
| Entry points | `music.py` (CLI single track), `test_generate_mul.py` (CLI batch), `server.py` (HTTP API), `music_generator.py` (reusable `MusicGenerator` class) |
| Runtime dependencies | `stable-audio-3` (from GitHub), `torch==2.7.1`, `torchaudio==2.7.1`, `flash-attn`, `numpy`, `fastapi`, `uvicorn` (API only) |
| System dependencies | `ffmpeg` (required for MP3 output and ID3 tags) |
| Fixed model | `stabilityai/stable-audio-3-medium` (alias `medium`) |
| GPU | CUDA required (Flash Attention 2) — ~6,5 Go VRAM à 120 s sur 16 Go |
| Git-ignored files | `*.wav`, `*.mp3`, `*.txt`, `*.bin`, `test_outputs/` (see `.gitignore`) |

Choix du modèle : **Stable Audio 3 Medium** — génération variable en durée (ex. 90 s, 120 s, 180 s en un seul appel), instrumental pur, qualité supérieure à l'enchaînement de morceaux courts.

## Installation

See [`install.md`](install.md) for the full setup procedure (`uv`, venv, CUDA, Flash Attention, Hugging Face).

Summary:

```bash
uv venv --python 3.11
source .venv/bin/activate
uv pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu128  # cu128 requis pour RTX 50xx (sm_120)
uv pip install "stable-audio-3 @ git+https://github.com/Stability-AI/stable-audio-3.git"
# Flash Attention 2 — voir install.md pour la roue adaptée à votre CUDA / Python
uv pip install --no-deps https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.7.16/flash_attn-2.8.3+cu128torch2.7-cp311-cp311-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl
uv pip install fastapi uvicorn   # HTTP API (server.py) only
huggingface-cli login   # modèle gated : accepter la licence sur Hugging Face d'abord
```

On first run, the model weights are downloaded from Hugging Face (~several GB).

## Usage

### Generate instrumental music from a prompt

```bash
python music.py \
  -p "ambient electronic instrumental, slow tempo, no vocals" \
  -d 120 \
  -o output.wav
```

With negative prompt to stay strictly instrumental:

```bash
python music.py \
  -p "ambient electronic instrumental, slow tempo, no vocals" \
  --negative-prompt "vocals, singing, speech, lyrics" \
  -d 180 \
  -o output.wav
```

From a prompt file (UTF-8):

```bash
echo "lo-fi hip hop beat, 90 BPM, instrumental, no vocals" > prompt.txt
python music.py -f prompt.txt -d 90 -o output.wav
```

Reproducible output with a fixed seed:

```bash
python music.py -p "cinematic strings, 80 BPM, instrumental" -d 60 -o output.wav --seed 42
```

With `--seed -1` (default), a random seed is picked and printed on success; the same value is stored in MP3 tags when applicable.

### MP3 output and metadata

WAV is written first (or to a temp file), then converted via **ffmpeg** (`libmp3lame`). Generation parameters are embedded as ID3 tags:

| Tag | Content |
|-----|---------|
| `title` | prompt (visible in most players) |
| `artist` | `Stable Audio 3` |
| `album` | optional — batch presets (`presets/*.json`) |
| `prompt` | prompt (custom field) |
| `negative_prompt` | negative prompt |
| `seed` | seed actually used |
| `steps` | diffusion steps |
| `duration` | requested duration (seconds) |
| `model` | model name (e.g. `medium`) |
| `mp3_bitrate` | MP3 bitrate (e.g. `192k`) |
| `date` | generation date (`YYYY-MM-DD`) |
| `year` | generation year |
| `generated_at` | full timestamp with timezone (ISO 8601) |

```bash
python music.py -p "ambient electronic instrumental, no vocals" -d 120 -o output.mp3
python music.py -p "lo-fi beat, 90 BPM" -d 60 -o output.mp3 --mp3-bitrate 256k
```

Inspect tags:

```bash
ffprobe -v quiet -show_entries format_tags -of default=noprint_wrappers=1 output.mp3
```

`ffmpeg` must be installed on the system (`apt install ffmpeg`) — no extra Python dependency.

### CLI reference

| Option | Alias | Required | Default | Description |
|--------|-------|----------|---------|-------------|
| `--prompt TEXT` | `-p` | yes* | — | Text prompt describing the music |
| `--file PATH` | `-f` | yes* | — | Prompt text file (UTF-8) |
| `--output PATH` | `-o` | yes | — | Output file `.wav` or `.mp3` (parent directory created if needed) |
| `--mp3-bitrate RATE` | — | no | `192k` | MP3 bitrate when `-o` ends with `.mp3` |
| `--duration SECONDS` | `-d` | no | `120` | Duration in seconds (1–380) |
| `--negative-prompt TEXT` | — | no | `vocals, singing, speech, lyrics` | What to avoid in the generation |
| `--seed N` | — | no | `-1` | Random seed (`-1` = random, resolved before generation; actual value printed and stored in MP3 tags) |
| `--steps N` | — | no | `8` | Diffusion sampling steps |

\* `-p` or `-f` is required (mutually exclusive).

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | User error (missing file, empty file, invalid duration, no CUDA) |
| `2` | Missing arguments (`-p`/`-f` or `-o`) |

Errors go to **stderr**; success messages go to **stdout** (`Fichier généré: … (120 s, seed=48231)`).

### Batch generation (model loaded once)

For multiple tracks without reloading the model on each call, use `test_generate_mul.py` with a JSON preset under `presets/`:

```bash
python test_generate_mul.py presets/neoclassical.json
python test_generate_mul.py --json '{"prefix":"demo","prompt":"ambient piano, no vocals","tracks":[{}]}'
cat presets/neoclassical.json | python test_generate_mul.py -
```

Preset fields:

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `prefix` | yes | — | Output filename prefix |
| `prompt` | yes | — | Base text prompt (style, instrumentation, …) |
| `tracks` | yes | — | Non-empty list of track objects (see below) |
| `default_duration` | no | `150` | Duration in seconds when a track omits `duration` |
| `default_additional_prompt` | no | — | Appended to `prompt` with `", "` when a track has no `additional_prompt` |
| `output_dir` | no | `/data/media/stable_audio` | Output directory |
| `steps` | no | `8` | Diffusion steps |
| `negative_prompt` | no | `vocals, singing, speech, lyrics` | Negative prompt |
| `mp3_bitrate` | no | `192k` | MP3 bitrate |
| `author` | no | — | ID3 artist tag |
| `album` | no | — | ID3 album tag |

Each entry in `tracks` is an object. An empty object `{}` uses all defaults (auto title `track-NN`, `default_duration`, `default_additional_prompt`). Per-track fields:

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `title` | no | `track-NN` | Track title (ID3 + filename slug) |
| `duration` | no | `default_duration` | Duration in seconds (1–380) |
| `additional_prompt` | no | `default_additional_prompt` | Appended to `prompt` with `", "` (overrides the default for that track) |

Output files: `{prefix}_{seed}_{title_slug}.mp3` with ID3 tags from track `title`, `author`, and `album`.

Or the shell catalogue script `test_generate.sh` (one `music.py` process per track, model reloaded each time).

### HTTP API (model loaded once)

`server.py` exposes a local FastAPI server: the model is loaded once at startup, then each `POST /generate` reuses the same `MusicGenerator` instance. Output is written to a temporary directory, read into memory, then deleted — nothing is kept on disk on the server.

```bash
source .venv/bin/activate
uvicorn server:app --host 127.0.0.1 --port 8000
```

Startup loads the model (same cost as the first CLI run). Subsequent requests skip reload.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | `GET` | Model loaded? Generation in progress? |
| `/generate` | `POST` | Generate one track, return JSON with base64 MP3 |

`GET /health` response (HTTP **200** when ready, **503** otherwise):

```json
{ "status": "ok", "model_loaded": true, "busy": false }
```

`busy: true` still returns **200** (service healthy, generation in progress). Use `curl -f` to fail on 503 — handy while waiting for startup:

```bash
until curl -sf http://127.0.0.1:8000/health; do sleep 2; done
```

`POST /generate` request body (JSON):

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `prompt` | yes | — | Text prompt |
| `duration` | no | `120` | Duration in seconds (1–380) |
| `negative_prompt` | no | `vocals, singing, speech, lyrics` | Omitted or empty → default negative prompt |
| `seed` | no | `-1` | `-1` = random seed resolved on the server; response returns the value used |
| `steps` | no | `8` | Diffusion steps |
| `mp3_bitrate` | no | `192k` | MP3 bitrate (e.g. `256k`, `320k`) |
| `title` | no | prompt | ID3 title |
| `author` | no | `Stable Audio 3` | ID3 artist |
| `album` | no | — | ID3 album |

`POST /generate` response (JSON):

| Field | Description |
|-------|-------------|
| `seed` | Seed actually used (resolved server-side when request sent `-1`) |
| `duration`, `prompt`, `negative_prompt`, `steps`, `mp3_bitrate` | Generation parameters actually applied |
| `title`, `author`, `album` | ID3 tags embedded in the MP3 (defaults applied when omitted) |
| `content_type` | `audio/mpeg` |
| `filename` | Suggested filename (`output.mp3`) |
| `size_bytes` | Decoded MP3 size |
| `data` | MP3 bytes, base64-encoded |

Example with `curl`:

```bash
curl -s -X POST http://127.0.0.1:8000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "ambient piano, instrumental, no vocals",
    "duration": 60,
    "negative_prompt": "vocals, singing, speech, lyrics",
    "seed": -1,
    "mp3_bitrate": "320k",
    "title": "Track 01",
    "author": "John Doe",
    "album": "My Album"
  }' \
  | python3 -c "
import sys, json, base64
body = json.load(sys.stdin)
open('track.mp3', 'wb').write(base64.b64decode(body['data']))
print(f\"seed={body['seed']}, {body['size_bytes']} bytes\")
"
```

Decode in Python:

```python
import base64
import requests

r = requests.post(
    "http://127.0.0.1:8000/generate",
    json={"prompt": "neoclassical piano, instrumental", "duration": 120},
    timeout=600,
)
r.raise_for_status()
body = r.json()
open("track.mp3", "wb").write(base64.b64decode(body["data"]))
```

Notes:

- No authentication (intended for local use).
- One generation at a time (`asyncio.Lock`) — concurrent requests wait on the GPU.
- Long requests: set client timeout to several minutes (e.g. 600 s).
- OpenAPI docs: `http://127.0.0.1:8000/docs` while the server is running.
- Base64 adds ~33 % overhead vs raw binary; acceptable for a simple JSON API.

## Repository layout

```
music/
├── music.py              # CLI entry point (single track)
├── music_generator.py    # MusicGenerator class, MP3 conversion, ID3 metadata
├── server.py             # HTTP API (FastAPI) — model loaded once
├── test_generate.sh      # Batch catalogue (28 prompts, shell)
├── test_generate_mul.py  # Batch generation — model loaded once
├── presets/              # JSON batch configs (e.g. neoclassical.json)
├── install.md            # Detailed installation (uv, CUDA, Flash Attention, HF)
├── readme.md             # This file
├── .gitignore
└── .venv/                # Local environment (not versioned)
```

Constants defined in `music_generator.py`:

```python
DEFAULT_MODEL = "medium"
DEFAULT_DURATION = 120
DEFAULT_NEGATIVE_PROMPT = "vocals, singing, speech, lyrics"
MAX_DURATION = 380
DEFAULT_MP3_BITRATE = "192k"
```

## Execution flow

```
parse_args()
    └─ main()
         ├─ resolve_prompt()  ← -p or -f (UTF-8, strip)
         ├─ MusicGenerator()  → StableAudioModel.from_pretrained("medium")
         └─ generate_to_file()
              ├─ _resolve_seed()  ← -1 → random int [0, 99998] (same as stable-audio-3)
              ├─ model.generate(prompt, duration, negative_prompt, seed, steps)
              ├─ torchaudio.save()  → stereo WAV, 44.1 kHz
              └─ ffmpeg (if .mp3)   → libmp3lame + ID3 tags, temp WAV deleted
```

## Test batch script

`test_generate.sh` génère un catalogue de **28 pistes** instrumentales (prompts variés, réglages qualité) dans `test_outputs/` :

```bash
chmod +x test_generate.sh
./test_generate.sh 04          # une piste (recommandé pour essayer)
./test_generate.sh 01 05       # pistes 01 à 05
./test_generate.sh             # tout le catalogue (~ plusieurs heures)
```

Réglages par défaut : WAV, 150 s, `steps=8`, negative prompt enrichi, seeds fixes (rejouables).

```bash
DURATION=180 FORMAT=mp3 MP3_BITRATE=320k ./test_generate.sh 07
```

## Development

### Manual verification

```bash
source .venv/bin/activate
python music.py --help
python music.py -p "ambient electronic instrumental, no vocals" -d 10 -o /tmp/test.wav
python music.py -p "ambient electronic instrumental, no vocals" -d 10 -o /tmp/test.mp3
ffprobe -v quiet -show_entries format_tags -of default=noprint_wrappers=1 /tmp/test.mp3
curl -sf http://127.0.0.1:8000/health   # with uvicorn server:app running (-f fails on 503)
```

Test `*.wav`, `*.mp3` and `*.txt` files stay local (gitignore).

## Prompting tips

- Include genre, mood, tempo (BPM), and instrumentation in the prompt.
- Add `instrumental`, `no vocals` in the prompt and use a negative prompt for vocals/speech.
- Longer durations (90–180 s) produce more coherent pieces than chaining 30 s segments.

Example prompts:

```
ambient electronic instrumental, slow tempo, warm pads, no vocals
lo-fi hip hop beat, 90 BPM, dusty drums, mellow keys, instrumental
cinematic orchestral strings, emotional, 80 BPM, no singing
```

## Troubleshooting

### Static / glitchy output

Usually a Flash Attention issue. Verify:

```bash
uv run python -c "import flash_attn; from flash_attn import flash_attn_func; print('OK:', flash_attn.__version__)"
```

See [`install.md`](install.md) if this fails.

### Hugging Face access denied

1. Accept the [Stable Audio 3 Medium license](https://huggingface.co/stabilityai/stable-audio-3-medium) on Hugging Face.
2. Run `huggingface-cli login` with a token that has read access.

## Notes for AI agents

When modifying this repository:

1. **Do not** commit generated files (WAV, MP3, test prompts).
2. **Do not** add heavy dependencies without updating `install.md`.
3. Keep `music.py` runnable as a script (`python music.py`), without packaging unless explicitly requested.
4. Put reusable generation logic in `music_generator.py`; keep `music.py` thin (argparse + CLI).
5. Stable Audio 3 Medium requires CUDA + Flash Attention 2 — do not document CPU-only paths for this model.
6. Pin `torch` / `torchaudio` to versions compatible with `stable-audio-3` (`2.7.1` at time of writing).
7. When adding features, document the CLI, HTTP API, MP3 tags, and exit codes here.
8. Keep `server.py` thin: reuse `MusicGenerator`; no persistent output files on the API server (temp dir only).

## License / model

Stable Audio 3 Medium is distributed under the [Stability AI Community License](https://stability.ai/license). Review terms before production or commercial use.
