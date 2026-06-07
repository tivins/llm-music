#!/usr/bin/env python3
"""Génère un lot de pistes uplifting — modèle chargé une seule fois."""

import random
import sys
from pathlib import Path

from music_generator import DEFAULT_NEGATIVE_PROMPT, MusicGenerator, MusicGeneratorError

PREFIX = "uplifting_"
PREFIX = "neoclassical_"
PROMPT = (
    #"Uplifting ambient, bright shimmering synths, gentle pulse, "
    #"sunrise mood, hopeful and expansive, 80 BPM, no singing"

    "Neo-classical instrumental, delicate piano motif, ambient string pad, "
    "bittersweet and reflective, 68 BPM, no vocals"
)
OUTPUT_DIR = Path("/data/media/stable_audio")
DURATION = 150
STEPS = 8
NEGATIVE_PROMPT = DEFAULT_NEGATIVE_PROMPT
MP3_BITRATE = "320k"
COUNT = 10


def main() -> None:
    try:
        generator = MusicGenerator()
    except MusicGeneratorError as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for i in range(1, COUNT + 1):
        seed = random.randint(1, 1_000_000)
        output = OUTPUT_DIR / f"{PREFIX}{seed}.mp3"
        print(f"[{i}/{COUNT}] seed={seed} → {output}")

        try:
            generator.generate_to_file(
                prompt=PROMPT,
                output_path=output,
                duration=DURATION,
                negative_prompt=NEGATIVE_PROMPT,
                seed=seed,
                steps=STEPS,
                mp3_bitrate=MP3_BITRATE,
            )
        except MusicGeneratorError as exc:
            print(f"Erreur: {exc}", file=sys.stderr)
            sys.exit(1)

        print(f"  Fichier généré: {output} ({DURATION:g} s)")


if __name__ == "__main__":
    main()
