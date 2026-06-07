# Music — Stable Audio 3 Medium

Minimal CLI wrapper around [Stable Audio 3](https://github.com/Stability-AI/stable-audio-3) (**Medium** model) to generate instrumental music from a text prompt into a WAV file.

## Context for AI agents / developers

| Item | Value |
|------|-------|
| Language | Python 3.11 |
| Entry point | `music.py` (standalone script, not a package) |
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

MP3 output (WAV généré en temporaire, puis conversion via **ffmpeg**) :

```bash
python music.py -p "ambient electronic instrumental, no vocals" -d 120 -o output.mp3
python music.py -p "lo-fi beat, 90 BPM" -d 60 -o output.mp3 --mp3-bitrate 256k
```

`ffmpeg` doit être installé sur le système (`apt install ffmpeg`) — pas de dépendance Python supplémentaire.

### CLI reference

| Option | Alias | Required | Default | Description |
|--------|-------|----------|---------|-------------|
| `--prompt TEXT` | `-p` | yes* | — | Text prompt describing the music |
| `--file PATH` | `-f` | yes* | — | Prompt text file (UTF-8) |
| `--output PATH` | `-o` | yes | — | Output file `.wav` or `.mp3` (parent directory created if needed) |
| `--mp3-bitrate RATE` | — | no | `192k` | MP3 bitrate when `-o` ends with `.mp3` |
| `--duration SECONDS` | `-d` | no | `120` | Duration in seconds (1–380) |
| `--negative-prompt TEXT` | — | no | `vocals, singing, speech, lyrics` | What to avoid in the generation |
| `--seed N` | — | no | `-1` | Random seed (`-1` = random) |
| `--steps N` | — | no | `8` | Diffusion sampling steps |

\* `-p` or `-f` is required (mutually exclusive).

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | User error (missing file, empty file, invalid duration, no CUDA) |
| `2` | Missing arguments (`-p`/`-f` or `-o`) |

Errors go to **stderr**; success messages go to **stdout** (`Fichier généré: …`).

## Repository layout

```
music/
├── music.py        # Main CLI — only application file
├── install.md      # Detailed installation (uv, CUDA, Flash Attention, HF)
├── readme.md       # This file
├── .gitignore
└── .venv/          # Local environment (not versioned)
```

Constants defined at the top of `music.py`:

```python
DEFAULT_MODEL = "medium"
DEFAULT_DURATION = 120
DEFAULT_NEGATIVE_PROMPT = "vocals, singing, speech, lyrics"
MAX_DURATION = 380
```

## Execution flow

```
parse_args()
    └─ main()
         ├─ resolve_prompt()  ← -p or -f (UTF-8, strip)
         ├─ validate duration / steps
         ├─ create parent directory of -o
         ├─ load_model()  → StableAudioModel.from_pretrained("medium")
         └─ generate_to_file()
              ├─ model.generate(prompt, duration, negative_prompt, seed, steps)
              ├─ torchaudio.save()  → stereo WAV, 44.1 kHz
              └─ ffmpeg (si .mp3)   → libmp3lame, puis suppression du WAV temporaire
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
```

Test `*.wav` and `*.txt` files stay local (gitignore).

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
