#!/usr/bin/env python3
"""Génère un lot de pistes — modèle chargé une seule fois, config JSON."""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from music_generator import (
    DEFAULT_MP3_BITRATE,
    DEFAULT_NEGATIVE_PROMPT,
    MAX_DURATION,
    MusicGenerator,
    MusicGeneratorError,
)

DEFAULT_OUTPUT_DIR = Path("/data/media/stable_audio")
DEFAULT_DURATION = 150
TRACK_KEYS = frozenset({"title", "duration", "additional_prompt"})


@dataclass(frozen=True)
class TrackConfig:
    title: str
    duration: float
    prompt: str


@dataclass(frozen=True)
class BatchConfig:
    prefix: str
    output_dir: Path
    steps: int
    negative_prompt: str
    mp3_bitrate: str
    tracks: list[TrackConfig]
    author: str | None
    album: str | None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Génère un lot de pistes à partir d'une config JSON.",
    )
    config_group = parser.add_mutually_exclusive_group(required=True)
    config_group.add_argument(
        "config",
        nargs="?",
        metavar="FILE",
        help="Fichier JSON de config (ex. presets/neoclassical.json, ou - pour stdin)",
    )
    config_group.add_argument(
        "--json",
        metavar="JSON",
        help="Config JSON inline (alternative au fichier)",
    )
    return parser.parse_args()


def load_config(source: str, *, from_stdin: bool = False) -> BatchConfig:
    try:
        if from_stdin:
            raw = sys.stdin.read()
        else:
            raw = source
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise MusicGeneratorError(f"JSON invalide: {exc}") from exc

    if not isinstance(data, dict):
        raise MusicGeneratorError("La config doit être un objet JSON.")

    return parse_batch_config(data)


def load_config_file(path: str | Path) -> BatchConfig:
    config_path = Path(path)
    if not config_path.is_file():
        raise MusicGeneratorError(f"Fichier introuvable: {config_path}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise MusicGeneratorError(f"JSON invalide dans {config_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise MusicGeneratorError("La config doit être un objet JSON.")

    return parse_batch_config(data)


def resolve_prompt(
    base: str,
    default_additional: str | None,
    track_additional: str | None,
) -> str:
    parts = [base]
    extra = track_additional if track_additional is not None else default_additional
    if extra:
        parts.append(extra)
    return ", ".join(parts)


def _validate_duration(duration: float, *, context: str) -> float:
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise MusicGeneratorError(f"{context} doit être un nombre strictement positif.")
    if duration > MAX_DURATION:
        raise MusicGeneratorError(
            f"{context} dépasse la durée maximale ({MAX_DURATION} s)."
        )
    return float(duration)


def _optional_str(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise MusicGeneratorError(f"'{key}' doit être une chaîne non vide.")
    return value.strip()


def parse_track(
    item: dict[str, Any],
    *,
    index: int,
    base_prompt: str,
    default_duration: float,
    default_additional: str | None,
) -> TrackConfig:
    unknown = set(item.keys()) - TRACK_KEYS
    if unknown:
        keys = ", ".join(sorted(unknown))
        raise MusicGeneratorError(
            f"Clé(s) inconnue(s) dans tracks[{index}]: {keys}."
        )

    title = item.get("title")
    if title is None:
        title = f"track-{index:02d}"
    elif not isinstance(title, str) or not title.strip():
        raise MusicGeneratorError(
            f"'tracks[{index}].title' doit être une chaîne non vide."
        )
    else:
        title = title.strip()

    duration = _validate_duration(
        item.get("duration", default_duration),
        context=f"'tracks[{index}].duration'",
    )

    track_additional = _optional_str(item, "additional_prompt")

    return TrackConfig(
        title=title,
        duration=duration,
        prompt=resolve_prompt(base_prompt, default_additional, track_additional),
    )


def parse_batch_config(data: dict[str, Any]) -> BatchConfig:
    base_prompt = _require_str(data, "prompt")
    prefix = _require_str(data, "prefix")

    tracks_raw = data.get("tracks")
    if not isinstance(tracks_raw, list) or not tracks_raw:
        raise MusicGeneratorError("'tracks' doit être une liste non vide.")

    default_duration = _validate_duration(
        data.get("default_duration", DEFAULT_DURATION),
        context="'default_duration'",
    )

    default_additional = _optional_str(data, "default_additional_prompt")

    tracks = [
        parse_track(
            item if isinstance(item, dict) else _invalid_track(index),
            index=index,
            base_prompt=base_prompt,
            default_duration=default_duration,
            default_additional=default_additional,
        )
        for index, item in enumerate(tracks_raw, start=1)
    ]

    steps = data.get("steps", 8)
    if not isinstance(steps, int) or steps <= 0:
        raise MusicGeneratorError("'steps' doit être un entier strictement positif.")

    output_dir = Path(data.get("output_dir", DEFAULT_OUTPUT_DIR))
    negative_prompt = data.get("negative_prompt", DEFAULT_NEGATIVE_PROMPT)
    if not isinstance(negative_prompt, str) or not negative_prompt.strip():
        raise MusicGeneratorError("'negative_prompt' doit être une chaîne non vide.")

    mp3_bitrate = data.get("mp3_bitrate", DEFAULT_MP3_BITRATE)
    if not isinstance(mp3_bitrate, str) or not mp3_bitrate.strip():
        raise MusicGeneratorError("'mp3_bitrate' doit être une chaîne non vide.")

    author = data.get("author")
    if author is not None and (not isinstance(author, str) or not author.strip()):
        raise MusicGeneratorError("'author' doit être une chaîne non vide.")

    album = data.get("album")
    if album is not None and (not isinstance(album, str) or not album.strip()):
        raise MusicGeneratorError("'album' doit être une chaîne non vide.")

    return BatchConfig(
        prefix=prefix.strip().rstrip("_"),
        output_dir=output_dir,
        steps=steps,
        negative_prompt=negative_prompt.strip(),
        mp3_bitrate=mp3_bitrate.strip(),
        tracks=tracks,
        author=author.strip() if isinstance(author, str) else None,
        album=album.strip() if isinstance(album, str) else None,
    )


def _invalid_track(index: int) -> dict[str, Any]:
    raise MusicGeneratorError(
        f"'tracks[{index}]' doit être un objet JSON (ex. {{}} ou "
        '{"title": "track-01", "duration": 120}).'
    )


def _require_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MusicGeneratorError(f"'{key}' est requis et doit être une chaîne non vide.")
    return value.strip()


def title_slug(title: str) -> str:
    text = unicodedata.normalize("NFKD", title)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[-\s]+", "-", text).strip("-")
    return text or "untitled"


def output_filename(prefix: str, seed: int, title: str) -> str:
    return f"{prefix}_{seed}_{title_slug(title)}.mp3"


def resolve_config(args: argparse.Namespace) -> BatchConfig:
    if args.json is not None:
        return load_config(args.json)
    if args.config == "-":
        return load_config("", from_stdin=True)
    return load_config_file(args.config)


def main() -> None:
    try:
        config = resolve_config(parse_args())
    except MusicGeneratorError as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        sys.exit(2)

    try:
        generator = MusicGenerator()
    except MusicGeneratorError as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        sys.exit(1)

    config.output_dir.mkdir(parents=True, exist_ok=True)
    total = len(config.tracks)

    for i, track in enumerate(config.tracks, start=1):
        seed = random.randint(1, 1_000_000)
        output = config.output_dir / output_filename(config.prefix, seed, track.title)
        print(f"[{i}/{total}] seed={seed} → {output}")

        try:
            generator.generate_to_file(
                prompt=track.prompt,
                output_path=output,
                duration=track.duration,
                negative_prompt=config.negative_prompt,
                seed=seed,
                steps=config.steps,
                mp3_bitrate=config.mp3_bitrate,
                title=track.title,
                artist=config.author,
                album=config.album,
            )
        except MusicGeneratorError as exc:
            print(f"Erreur: {exc}", file=sys.stderr)
            sys.exit(1)

        print(f"  Fichier généré: {output} ({track.duration:g} s)")


if __name__ == "__main__":
    main()
