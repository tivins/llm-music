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
    MusicGenerator,
    MusicGeneratorError,
)

DEFAULT_OUTPUT_DIR = Path("/data/media/stable_audio")


@dataclass(frozen=True)
class BatchConfig:
    prefix: str
    prompt: str
    output_dir: Path
    duration: float
    steps: int
    negative_prompt: str
    mp3_bitrate: str
    count: int
    titles: list[str]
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


def parse_batch_config(data: dict[str, Any]) -> BatchConfig:
    prompt = _require_str(data, "prompt")
    prefix = _require_str(data, "prefix")

    count = data.get("count", 1)
    if not isinstance(count, int) or count <= 0:
        raise MusicGeneratorError("'count' doit être un entier strictement positif.")

    titles_raw = data.get("titles")
    if titles_raw is None:
        titles = [f"track-{i:02d}" for i in range(1, count + 1)]
    else:
        if not isinstance(titles_raw, list) or not all(
            isinstance(item, str) and item.strip() for item in titles_raw
        ):
            raise MusicGeneratorError(
                "'titles' doit être une liste de chaînes non vides."
            )
        titles = [item.strip() for item in titles_raw]
        if len(titles) != count:
            raise MusicGeneratorError(
                f"'titles' contient {len(titles)} entrée(s) pour count={count}."
            )

    duration = data.get("duration", 150)
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise MusicGeneratorError("'duration' doit être un nombre strictement positif.")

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
        prompt=prompt.strip(),
        output_dir=output_dir,
        duration=float(duration),
        steps=steps,
        negative_prompt=negative_prompt.strip(),
        mp3_bitrate=mp3_bitrate.strip(),
        count=count,
        titles=titles,
        author=author.strip() if isinstance(author, str) else None,
        album=album.strip() if isinstance(album, str) else None,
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

    for i, title in enumerate(config.titles, start=1):
        seed = random.randint(1, 1_000_000)
        output = config.output_dir / output_filename(config.prefix, seed, title)
        print(f"[{i}/{config.count}] seed={seed} → {output}")

        try:
            generator.generate_to_file(
                prompt=config.prompt,
                output_path=output,
                duration=config.duration,
                negative_prompt=config.negative_prompt,
                seed=seed,
                steps=config.steps,
                mp3_bitrate=config.mp3_bitrate,
                title=title,
                artist=config.author,
                album=config.album,
            )
        except MusicGeneratorError as exc:
            print(f"Erreur: {exc}", file=sys.stderr)
            sys.exit(1)

        print(f"  Fichier généré: {output} ({config.duration:g} s)")


if __name__ == "__main__":
    main()
