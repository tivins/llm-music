"""Génération musicale Stable Audio 3 — logique réutilisable (modèle chargé une fois)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
import torchaudio
from stable_audio_3 import StableAudioModel

DEFAULT_MODEL = "medium"
DEFAULT_DURATION = 120
DEFAULT_NEGATIVE_PROMPT = "vocals, singing, speech, lyrics"
MAX_DURATION = 380
DEFAULT_MP3_BITRATE = "192k"
DURATION_PADDING_SEC = 6.0


class MusicGeneratorError(Exception):
    """Erreur utilisateur ou environnement (CUDA, ffmpeg, paramètres invalides)."""


class MusicGenerator:
    """Charge le modèle une fois, puis génère autant de pistes que nécessaire."""

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        if not torch.cuda.is_available():
            raise MusicGeneratorError(
                "Stable Audio 3 Medium nécessite un GPU CUDA."
            )
        self._model_name = model_name
        self._model = StableAudioModel.from_pretrained(model_name)
        self._max_sample_size = int(
            self._model.model_config.get("sample_size", 5_292_032)
        )

    @property
    def sample_rate(self) -> int:
        return self._model.model.sample_rate

    def _sample_size_for_duration(self, duration: float) -> int:
        """Taille tampon audio alignée sur le modèle (stable_audio_3 _adapt_sample_size)."""
        target = int((duration + DURATION_PADDING_SEC) * self.sample_rate)
        pretransform = self._model.model.pretransform
        if pretransform is not None:
            ds_ratio = pretransform.downsampling_ratio
            target = ((target + ds_ratio - 1) // ds_ratio) * ds_ratio
            encoder_config = self._model.model_config["model"]["pretransform"][
                "config"
            ]["encoder"]["config"]
            chunk_size = encoder_config.get("chunk_size", 32)
            stride = encoder_config["strides"][0]
            latent_align = chunk_size // stride
            align = ds_ratio * latent_align
            target = ((target + align - 1) // align) * align
        return min(target, self._max_sample_size)

    def generate(
        self,
        prompt: str,
        *,
        duration: float = DEFAULT_DURATION,
        negative_prompt: str = DEFAULT_NEGATIVE_PROMPT,
        seed: int = -1,
        steps: int = 8,
    ) -> tuple[torch.Tensor, int]:
        self._validate_duration(duration)
        self._validate_steps(steps)
        seed = _resolve_seed(seed)
        audio = self._model.generate(
            prompt=prompt,
            duration=duration,
            negative_prompt=negative_prompt,
            seed=seed,
            steps=steps,
            sample_size=self._sample_size_for_duration(duration),
            duration_padding_sec=DURATION_PADDING_SEC,
        )
        return audio, seed

    def generate_to_file(
        self,
        prompt: str,
        output_path: str | Path,
        *,
        duration: float = DEFAULT_DURATION,
        negative_prompt: str = DEFAULT_NEGATIVE_PROMPT,
        seed: int = -1,
        steps: int = 8,
        mp3_bitrate: str = DEFAULT_MP3_BITRATE,
        title: str | None = None,
        artist: str | None = None,
        album: str | None = None,
    ) -> tuple[Path, int]:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        audio, seed = self.generate(
            prompt=prompt,
            duration=duration,
            negative_prompt=negative_prompt,
            seed=seed,
            steps=steps,
        )

        if _output_is_mp3(output_path):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                wav_path = Path(tmp.name)
            try:
                self._save_audio(audio, wav_path)
                _convert_wav_to_mp3(
                    wav_path,
                    output_path,
                    bitrate=mp3_bitrate,
                    metadata=_generation_metadata(
                        prompt=prompt,
                        negative_prompt=negative_prompt,
                        seed=seed,
                        steps=steps,
                        duration=duration,
                        model_name=self._model_name,
                        mp3_bitrate=mp3_bitrate,
                        title=title,
                        artist=artist,
                        album=album,
                    ),
                )
            finally:
                wav_path.unlink(missing_ok=True)
        else:
            self._save_audio(audio, output_path)

        return output_path, seed

    def _save_audio(self, audio: torch.Tensor, path: Path) -> None:
        torchaudio.save(
            str(path),
            audio.squeeze(0).cpu(),
            self.sample_rate,
        )

    @staticmethod
    def _validate_duration(duration: float) -> None:
        if duration <= 0:
            raise MusicGeneratorError("La durée doit être strictement positive.")
        if duration > MAX_DURATION:
            raise MusicGeneratorError(
                f"Durée maximale {MAX_DURATION} s pour le modèle Medium."
            )

    @staticmethod
    def _validate_steps(steps: int) -> None:
        if steps <= 0:
            raise MusicGeneratorError("--steps doit être strictement positif.")


def read_prompt_file(path: str | Path) -> str:
    input_path = Path(path)
    if not input_path.is_file():
        raise MusicGeneratorError(f"Fichier introuvable: {input_path}")
    text = input_path.read_text(encoding="utf-8").strip()
    if not text:
        raise MusicGeneratorError(f"Fichier vide: {input_path}")
    return text


def _output_is_mp3(output_path: Path) -> bool:
    return output_path.suffix.lower() == ".mp3"


def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise MusicGeneratorError(
            "ffmpeg est requis pour la sortie MP3 (apt install ffmpeg)."
        )
    return ffmpeg


def _resolve_seed(seed: int) -> int:
    """Même convention que stable_audio_3.model.StableAudioModel.generate."""
    if seed != -1:
        return seed
    return int(np.random.randint(0, 99999))


def _generation_metadata(
    *,
    prompt: str,
    negative_prompt: str,
    seed: int,
    steps: int,
    duration: float,
    model_name: str,
    mp3_bitrate: str,
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
) -> dict[str, str]:
    now = datetime.now().astimezone()
    metadata = {
        "title": title if title is not None else prompt,
        "artist": artist if artist is not None else "Stable Audio 3",
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "seed": str(seed),
        "steps": str(steps),
        "duration": str(duration),
        "model": model_name,
        "mp3_bitrate": mp3_bitrate,
        "date": now.strftime("%Y-%m-%d"),
        "year": now.strftime("%Y"),
        "generated_at": now.isoformat(timespec="seconds"),
    }
    if album is not None:
        metadata["album"] = album
    return metadata


def _ffmpeg_metadata_args(metadata: dict[str, str]) -> list[str]:
    args: list[str] = []
    for key, value in metadata.items():
        args.extend(["-metadata", f"{key}={value}"])
    return args


def _convert_wav_to_mp3(
    wav_path: Path,
    mp3_path: Path,
    *,
    bitrate: str,
    metadata: dict[str, str] | None = None,
) -> None:
    ffmpeg = _require_ffmpeg()
    result = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            *(_ffmpeg_metadata_args(metadata) if metadata else []),
            str(mp3_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or "conversion échouée"
        raise MusicGeneratorError(f"Conversion MP3 échouée: {detail}")
