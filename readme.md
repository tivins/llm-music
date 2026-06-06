# Music — Stable Audio 3 Medium

Minimal CLI wrapper around [Stable Audio 3](https://github.com/Stability-AI/stable-audio-3) (**Medium** model) to generate instrumental music from a text prompt into a WAV file.

## Context for AI agents / developers

| Item | Value |
|------|-------|
| Language | Python 3.11 |
| Entry point | `music.py` (standalone script, not a package — *à venir*) |
| Runtime dependencies | `stable-audio-3` (from GitHub), `torch==2.7.1`, `torchaudio==2.7.1`, `flash-attn` |
| Fixed model | `stabilityai/stable-audio-3-medium` (alias `medium`) |
| GPU | CUDA required (Flash Attention 2) — ~6,5 Go VRAM à 120 s sur 16 Go |
| Git-ignored files | `*.wav`, `*.txt`, `*.bin` (see `.gitignore`) |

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
huggingface-cli login   # modèle gated : accepter la licence sur Hugging Face d'abord
```

On first run, the model weights are downloaded from Hugging Face (~several GB).

## Usage (planned)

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

### Conceptual API (stable-audio-3)

```python
from stable_audio_3 import StableAudioModel

model = StableAudioModel.from_pretrained("medium")
audio = model.generate(
    prompt="ambient electronic instrumental, slow tempo, no vocals",
    duration=120,
    negative_prompt="vocals, singing, speech, lyrics",
)
```

### CLI reference (planned)

| Option | Alias | Required | Default | Description |
|--------|-------|----------|---------|-------------|
| `--prompt TEXT` | `-p` | yes | — | Text prompt describing the music |
| `--output PATH` | `-o` | yes | — | Output WAV file |
| `--duration SECONDS` | `-d` | no | `120` | Duration in seconds (variable length, up to ~380 s) |
| `--negative-prompt TEXT` | — | no | `vocals, singing, speech, lyrics` | What to avoid in the generation |
| `--seed N` | — | no | random | Reproducible seed |

## Repository layout

```
music/
├── music.py        # Main CLI — à venir
├── install.md      # Detailed installation (uv, CUDA, Flash Attention, HF)
├── readme.md       # This file
├── .gitignore
└── .venv/          # Local environment (not versioned)
```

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

1. **Do not** commit generated files (WAV, test prompts).
2. **Do not** add heavy dependencies without updating `install.md`.
3. Keep `music.py` runnable as a script (`python music.py`), without packaging unless explicitly requested.
4. Stable Audio 3 Medium requires CUDA + Flash Attention 2 — do not document CPU-only paths for this model.
5. Pin `torch` / `torchaudio` to versions compatible with `stable-audio-3` (`2.7.1` at time of writing).
6. When adding features, document the CLI and exit codes here.

## License / model

Stable Audio 3 Medium is distributed under the [Stability AI Community License](https://stability.ai/license). Review terms before production or commercial use.
