#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

from music_generator import (
    DEFAULT_DURATION,
    DEFAULT_MP3_BITRATE,
    DEFAULT_NEGATIVE_PROMPT,
    MusicGenerator,
    MusicGeneratorError,
    read_prompt_file,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Génération musicale instrumentale Stable Audio 3 Medium à partir d'un prompt.",
    )
    prompt_group = parser.add_mutually_exclusive_group(required=False)
    prompt_group.add_argument(
        "-p",
        "--prompt",
        metavar="TEXT",
        help="Prompt texte décrivant la musique à générer",
    )
    prompt_group.add_argument(
        "-f",
        "--file",
        metavar="PATH",
        help="Fichier texte (UTF-8) contenant le prompt",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="Chemin de sortie (.wav ou .mp3 — conversion MP3 via ffmpeg)",
    )
    parser.add_argument(
        "--mp3-bitrate",
        default=DEFAULT_MP3_BITRATE,
        metavar="RATE",
        help=f"Débit MP3 si -o finit par .mp3 (défaut: {DEFAULT_MP3_BITRATE})",
    )
    parser.add_argument(
        "-d",
        "--duration",
        type=float,
        default=DEFAULT_DURATION,
        metavar="SECONDS",
        help=f"Durée en secondes (défaut: {DEFAULT_DURATION})",
    )
    parser.add_argument(
        "--negative-prompt",
        default=DEFAULT_NEGATIVE_PROMPT,
        metavar="TEXT",
        help=f"Qualités à éviter (défaut: {DEFAULT_NEGATIVE_PROMPT!r})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=-1,
        metavar="N",
        help="Graine aléatoire (-1 = aléatoire, défaut: -1)",
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=8,
        metavar="N",
        help="Nombre d'étapes de diffusion (défaut: 8)",
    )
    return parser.parse_args()


def resolve_prompt(args: argparse.Namespace) -> str:
    if args.prompt:
        return args.prompt.strip()
    if args.file:
        return read_prompt_file(args.file)
    print("Erreur: -p ou -f est requis.", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    args = parse_args()

    if not args.output:
        print("Erreur: -o est requis.", file=sys.stderr)
        sys.exit(2)

    try:
        prompt = resolve_prompt(args)
        generator = MusicGenerator()
        output_path, seed = generator.generate_to_file(
            prompt=prompt,
            output_path=args.output,
            duration=args.duration,
            negative_prompt=args.negative_prompt,
            seed=args.seed,
            steps=args.steps,
            mp3_bitrate=args.mp3_bitrate,
        )
    except MusicGeneratorError as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Fichier généré: {output_path} ({args.duration:g} s, seed={seed})")


if __name__ == "__main__":
    main()
