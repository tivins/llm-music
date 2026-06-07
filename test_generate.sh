#!/usr/bin/env bash
# Génère un lot de morceaux instrumentaux pour tester et s'inspirer.
#
# Usage:
#   ./test_generate.sh              # tout le catalogue (long !)
#   ./test_generate.sh 03           # une piste par numéro
#   ./test_generate.sh 01 05        # pistes 01 à 05 incluses
#   DURATION=90 ./test_generate.sh  # durée personnalisée
#   FORMAT=mp3 MP3_BITRATE=320k ./test_generate.sh 07
#
# Qualité : WAV lossless, 150 s, steps=8 (optimal Medium), prompts détaillés.
# Chaque appel recharge le modèle (~20 s) — commence par une piste seule.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${OUT_DIR:-$ROOT/test_outputs}"
VENV="$ROOT/.venv/bin/activate"

# --- réglages qualité (surchargeables via env) ---
DURATION="${DURATION:-150}"
STEPS="${STEPS:-8}"
FORMAT="${FORMAT:-wav}"          # wav = meilleure qualité ; mp3 possible
MP3_BITRATE="${MP3_BITRATE:-320k}"
SEED_BASE="${SEED_BASE:-1000}"   # graines fixes pour rejouer une piste

NEGATIVE_PROMPT="${NEGATIVE_PROMPT:-vocals, singing, speech, lyrics, voice, human voice, choir, rap, spoken word, low quality, distorted, muddy mix, clipping, noise}"

# --- catalogue : id|prompt ---
# Conseils prompt : genre + humeur + instruments + BPM + "instrumental" + "no vocals"
read -r -d '' TRACKS <<'EOF' || true
01|Ambient electronic instrumental, slow tempo, warm analog pads, subtle arpeggios, deep reverb, spacious mix, meditative and cinematic, 70 BPM, no vocals
02|Dark ambient drone, ominous sub bass, distant metallic textures, evolving soundscape, horror film underscore, 60 BPM, instrumental only
03|Uplifting ambient, bright shimmering synths, gentle pulse, sunrise mood, hopeful and expansive, 80 BPM, no singing
04|Lo-fi hip hop beat, dusty vinyl crackle, mellow Rhodes piano, soft kick and snare, relaxed study vibe, 85 BPM, instrumental
05|Boom bap instrumental, punchy drums, jazz sample feel, vinyl warmth, head-nodding groove, 92 BPM, no vocals
06|Chillhop instrumental, lazy swing drums, muted guitar licks, hazy summer afternoon, 78 BPM, no voice
07|Deep house instrumental, rolling bassline, crisp hi-hats, lush chord stabs, club groove, 124 BPM, no vocals
08|Melodic techno instrumental, hypnotic arpeggiated synths, driving kick, euphoric breakdown, 126 BPM, no singing
09|Synthwave instrumental, retro 80s analog synths, gated reverb drums, neon night drive, 110 BPM, no vocals
10|IDM electronic instrumental, glitchy percussion, complex rhythms, icy digital textures, experimental but musical, 130 BPM, no voice
11|Cinematic orchestral strings, emotional and sweeping, slow build, film trailer mood, 72 BPM, instrumental only
12|Epic hybrid trailer music, orchestral brass and strings, pounding taiko drums, triumphant and intense, 100 BPM, no vocals
13|Minimal piano and strings, intimate and melancholic, solo felt piano, sparse cello, 65 BPM, no singing
14|Neo-classical instrumental, delicate piano motif, ambient string pad, bittersweet and reflective, 68 BPM, no vocals
15|Jazz lounge instrumental, upright bass, brushed drums, smoky tenor sax melody, late-night bar, 95 BPM, no vocals
16|Bossa nova instrumental, nylon guitar, soft percussion, breezy and romantic, Rio beach mood, 120 BPM, no singing
17|Acoustic folk instrumental, fingerpicked guitar, light mandolin, pastoral and gentle, countryside morning, 88 BPM, no voice
18|Indie rock instrumental, jangly electric guitar, steady drums, nostalgic road trip energy, 118 BPM, no vocals
19|Post-rock instrumental, delayed guitars, crescendo build, atmospheric and expansive, 90 BPM, no singing
20|Psychedelic rock instrumental, wah guitar, swirling organ, groovy bass, 70s jam feel, 105 BPM, no vocals
21|World fusion instrumental, hand percussion, oud-like plucked melody, desert dusk atmosphere, 100 BPM, no voice
22|African percussion instrumental, polyrhythmic djembe and shakers, earthy and hypnotic, 115 BPM, no vocals
23|Latin jazz instrumental, congas and piano montuno, bright horns section, danceable and sunny, 128 BPM, no singing
24|Liquid drum and bass instrumental, rolling breakbeats, Reese bass, airy pads, smooth and energetic, 174 BPM, no vocals
25|Downtempo trip hop instrumental, heavy downtuned beats, noir mood, smoky textures, 90 BPM, no voice
26|New age instrumental, crystal bowls and soft synth choir pads, healing spa atmosphere, 55 BPM, no vocals
27|8-bit chiptune instrumental, nostalgic video game level music, catchy melody, upbeat and playful, 140 BPM, no singing
28|Industrial ambient instrumental, grinding textures, rhythmic machine pulse, dystopian factory mood, 100 BPM, no voice
EOF

die() { echo "Erreur: $*" >&2; exit 1; }

[[ -f "$VENV" ]] || die "venv introuvable — voir install.md"
# shellcheck source=/dev/null
source "$VENV"

command -v python >/dev/null || die "python introuvable dans le venv"
[[ -f "$ROOT/music.py" ]] || die "music.py introuvable"

if [[ "$FORMAT" == "mp3" ]]; then
  command -v ffmpeg >/dev/null || die "ffmpeg requis pour FORMAT=mp3"
fi

mkdir -p "$OUT_DIR"

generate_one() {
  local id="$1"
  local prompt="$2"
  local seed="$3"
  local ext="$FORMAT"
  local out="$OUT_DIR/${id}.${ext}"
  local -a extra=()

  echo ""
  echo "════════════════════════════════════════════════════════════"
  echo "  #$id  →  $out"
  echo "  durée: ${DURATION}s | steps: $STEPS | seed: $seed"
  echo "────────────────────────────────────────────────────────────"
  echo "  $prompt"
  echo "════════════════════════════════════════════════════════════"

  if [[ "$FORMAT" == "mp3" ]]; then
    extra+=(--mp3-bitrate "$MP3_BITRATE")
  fi

  # stdin détaché : sinon python/tqdm consomment les lignes du catalogue
  python "$ROOT/music.py" \
    -p "$prompt" \
    -o "$out" \
    -d "$DURATION" \
    --steps "$STEPS" \
    --seed "$seed" \
    --negative-prompt "$NEGATIVE_PROMPT" \
    "${extra[@]}" \
    < /dev/null
}

track_seed() {
  local id="$1"
  # seed déterministe par piste pour rejouer : SEED_BASE + numéro
  echo $((SEED_BASE + 10#${id#0}))
}

should_run() {
  local id="$1"
  shift
  local num=$((10#${id#0}))

  # pas d'argument filtre → tout le catalogue
  if [[ $# -eq 0 ]]; then
    return 0
  fi

  local from=$((10#${1#0}))
  local to="${2:-$1}"
  to=$((10#${to#0}))

  [[ "$num" -ge "$from" && "$num" -le "$to" ]]
}

# Filtre par arguments : numéro unique ou plage from [to]
FILTER_ARGS=("$@")

total=0
ran=0
start=$(date +%s)

while IFS='|' read -r id prompt <&3 || [[ -n "${id:-}" ]]; do
  [[ -n "$id" ]] || continue
  total=$((total + 1))

  if ! should_run "$id" "${FILTER_ARGS[@]}"; then
    continue
  fi

  generate_one "$id" "$prompt" "$(track_seed "$id")"
  ran=$((ran + 1))
done 3<<< "$TRACKS"

elapsed=$(( $(date +%s) - start ))

echo ""
echo "────────────────────────────────────────────────────────────"
if [[ "$ran" -eq 0 ]]; then
  echo "Aucune piste générée."
  echo "Numéros disponibles : 01–28"
  echo "Exemple : ./test_generate.sh 04"
  exit 1
fi

echo "Terminé : $ran piste(s) dans $OUT_DIR"
echo "Durée totale script : ${elapsed}s"
echo ""
echo "Réécouter une piste avec la même seed :"
echo "  python music.py -p \"<prompt>\" -o out.wav -d $DURATION --seed <seed> --steps $STEPS"
