# Installation — Music (Stable Audio 3 Medium)

Setup guide using [uv](https://docs.astral.sh/uv/), aligned with the [tts](../tts) project workflow.

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| **uv** | `curl -LsSf https://astral.sh/uv/install.sh \| sh` or `pip install uv` |
| **Python 3.11** | Same as TTS; `stable-audio-3` requires Python ≥ 3.10 |
| **NVIDIA GPU + CUDA** | Medium model needs CUDA and Flash Attention 2 |
| **VRAM** | ~6,5 Go peak at 120 s — comfortable on 16 Go |
| **Hugging Face account** | [Accept the model license](https://huggingface.co/stabilityai/stable-audio-3-medium) before download |

## 1. Create the virtual environment

From the project root (`music/`):

```bash
cd /data/projects/music
uv venv --python 3.11
source .venv/bin/activate
```

## 2. Install PyTorch (CUDA)

By default, Stable Audio 3 targets **CUDA 12.6** (`cu126`). Adjust the index URL if your driver/CUDA stack differs.

```bash
uv pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu126
```

Other CUDA variants for torch 2.7.1: `cu118`, `cu126`, `cu128`. Check the [PyTorch install page](https://pytorch.org/get-started/locally/) for availability.

### RTX 50xx (Blackwell, sm_120) — use CUDA 12.8

GPUs like the **RTX 5060 Ti** have compute capability `sm_120`. The `cu126` wheels do **not** include kernels for them (`no kernel image is available for execution on the device`). Use **cu128** instead:

```bash
uv pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu128
```

Match Flash Attention to the same CUDA variant (`cu128torch2.7`, see step 4).

Example for CUDA 11.8:

```bash
uv pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu118
```

Verify CUDA is visible:

```bash
python -c "import torch; print('CUDA:', torch.cuda.is_available(), '|', torch.version.cuda)"
```

## 3. Install stable-audio-3

The package is not on PyPI yet — install from the official GitHub repository:

```bash
uv pip install "stable-audio-3 @ git+https://github.com/Stability-AI/stable-audio-3.git"
```

This pulls in core dependencies (`transformers`, `huggingface-hub`, `soundfile`, etc.) as declared in the upstream `pyproject.toml`.

## 4. Install Flash Attention 2 (required for Medium)

Stable Audio 3 Medium uses the SAME-Large autoencoder and **requires** [Flash Attention 2](https://github.com/Dao-AILab/flash-attention).

### Option A — Pre-built wheel (recommended)

Browse [flash-attention-prebuild-wheels](https://github.com/mjun0812/flash-attention-prebuild-wheels/releases) for a wheel matching your **CUDA**, **PyTorch**, and **Python** versions.

Example for CUDA 12.6, PyTorch 2.7, Python 3.11:

```bash
uv pip install https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.7.16/flash_attn-2.6.3+cu126torch2.7-cp311-cp311-linux_x86_64.whl
```

Example for CUDA 12.8 (RTX 50xx / sm_120), PyTorch 2.7, Python 3.11:

```bash
# 2.8.3+ required on Blackwell — 2.6.x raises "FlashAttention only supports Ampere GPUs or newer"
uv pip install --no-deps https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.7.16/flash_attn-2.8.3+cu128torch2.7-cp311-cp311-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl
```

Wheel filename pattern: `flash_attn-<version>+cu<CUDA>torch<TORCH>-cp<PY>-cp<PY>-linux_x86_64.whl`

### Option B — Build from source

If no wheel matches your environment:

```bash
uv pip install ninja
.venv/bin/python -m ensurepip
FLASH_ATTENTION_SKIP_CUDA_BUILD=FALSE \
FLASH_ATTENTION_FORCE_BUILD=TRUE \
TORCH_CUDA_ARCH_LIST="8.9" \
MAX_JOBS=8 \
.venv/bin/pip3 install flash-attn --no-build-isolation --no-binary flash-attn \
    --force-reinstall --no-cache-dir --no-deps
```

`TORCH_CUDA_ARCH_LIST` — set to your GPU compute capability:

| GPU | Value |
|-----|-------|
| A100 | `8.0` |
| RTX 3090 / A10 | `8.6` |
| RTX 4090 / L4 | `8.9` |
| H100 / H200 | `9.0` |

### Verify Flash Attention

```bash
python -c "import flash_attn; from flash_attn import flash_attn_func; print('Version:', flash_attn.__version__)"
```

If this errors, generation will produce static/glitch audio.

## 5. Hugging Face authentication

The Medium weights are **gated**:

1. Log in to [Hugging Face](https://huggingface.co/).
2. Open [stabilityai/stable-audio-3-medium](https://huggingface.co/stabilityai/stable-audio-3-medium) and accept the license.
3. Create a [read token](https://huggingface.co/settings/tokens).
4. Authenticate locally:

```bash
huggingface-cli login
# or
export HF_TOKEN="hf_..."
```

## 6. Smoke test (upstream API)

Quick check that the stack loads and generates (first run downloads weights):

```bash
python <<'EOF'
import torchaudio
from stable_audio_3 import StableAudioModel

model = StableAudioModel.from_pretrained("medium")
audio = model.generate(
    prompt="ambient electronic instrumental, slow tempo, no vocals",
    duration=10,
    negative_prompt="vocals, singing, speech, lyrics",
)
torchaudio.save("test-smoke.wav", audio.squeeze(0).cpu(), model.model.sample_rate)
print("OK — wrote test-smoke.wav")
EOF
```

Remove `test-smoke.wav` afterward (gitignored).

## Alternative: clone upstream repo

If you prefer working directly inside the official repository (Gradio UI, LoRA training, full test suite):

```bash
git clone https://github.com/Stability-AI/stable-audio-3.git
cd stable-audio-3
uv sync
# then install flash-attn as above
uv run python run_gradio.py --model medium
```

This project (`music/`) stays a thin CLI wrapper; the steps above install only the inference library into our own venv.

## Dependency summary

| Package | Version / source | Role |
|---------|------------------|------|
| `torch` | `2.7.1` (cu126) | Inference backend |
| `torchaudio` | `2.7.1` | Audio I/O |
| `stable-audio-3` | GitHub `main` | Model API + weights loader |
| `flash-attn` | `2.8.3+` on RTX 50xx, else `2.6.x` | Required for Medium |
| `transformers` | `≥5.8` (via stable-audio-3) | T5Gemma text encoder |

## Updating dependencies

```bash
source .venv/bin/activate
uv pip install --upgrade "stable-audio-3 @ git+https://github.com/Stability-AI/stable-audio-3.git"
```

Re-check Flash Attention after any PyTorch upgrade.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Static / glitch WAV | `flash-attn` missing or wrong wheel | Reinstall matching wheel (step 4) |
| `FlashAttention only supports Ampere GPUs or newer` | `flash-attn` 2.6.x on RTX 50xx (sm_120) | Upgrade to `flash-attn` 2.8.3+ with `cu128` wheel (step 4) |
| `CUDA: False` | Driver / wrong torch build | Reinstall torch for your CUDA version |
| HF 401 / 403 | License not accepted or no token | Accept license + `huggingface-cli login` |
| OOM on long clips | VRAM limit | Reduce duration or use chunked decode (upstream API) |
