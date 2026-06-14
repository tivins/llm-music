#!/usr/bin/env python3
"""API HTTP — modèle chargé une fois, générations via POST /generate."""

from __future__ import annotations

import asyncio
import base64
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from music_generator import (
    DEFAULT_DURATION,
    DEFAULT_MP3_BITRATE,
    DEFAULT_NEGATIVE_PROMPT,
    MAX_DURATION,
    MusicGenerator,
    MusicGeneratorError,
)

_generation_lock = asyncio.Lock()


def _resolve_negative_prompt(value: str | None) -> str:
    if value is None or not value.strip():
        return DEFAULT_NEGATIVE_PROMPT
    return value.strip()


def _resolve_mp3_bitrate(value: str | None) -> str:
    if value is None or not value.strip():
        return DEFAULT_MP3_BITRATE
    return value.strip()


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    duration: float = Field(default=DEFAULT_DURATION, gt=0, le=MAX_DURATION)
    negative_prompt: str | None = Field(
        default=None,
        description=f"Qualités à éviter (défaut: {DEFAULT_NEGATIVE_PROMPT!r})",
    )
    seed: int = Field(
        default=-1,
        ge=-1,
        description="Graine (-1 = aléatoire, résolue côté serveur)",
    )
    steps: int = Field(default=8, gt=0)
    mp3_bitrate: str | None = Field(
        default=None,
        description=f"Débit MP3 (défaut: {DEFAULT_MP3_BITRATE})",
    )
    title: str | None = None
    author: str | None = None
    album: str | None = None


class GenerateResponse(BaseModel):
    seed: int
    duration: float
    prompt: str
    negative_prompt: str
    steps: int
    mp3_bitrate: str
    title: str
    author: str
    album: str | None
    content_type: str
    filename: str
    size_bytes: int
    data: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.generator = MusicGenerator()
    except MusicGeneratorError as exc:
        raise RuntimeError(f"Échec chargement modèle: {exc}") from exc
    yield


app = FastAPI(
    title="llm-music",
    description="Génération musicale Stable Audio 3 Medium (modèle chargé au démarrage).",
    lifespan=lifespan,
)


@app.get("/health", response_model=None)
async def health() -> dict[str, Any] | JSONResponse:
    generator: MusicGenerator | None = getattr(app.state, "generator", None)
    body = {
        "status": "ok" if generator is not None else "loading",
        "model_loaded": generator is not None,
        "busy": _generation_lock.locked(),
    }
    if body["status"] != "ok":
        return JSONResponse(status_code=503, content=body)
    return body


def _generate_mp3_bytes(
    generator: MusicGenerator,
    request: GenerateRequest,
) -> tuple[bytes, int, str, str]:
    negative_prompt = _resolve_negative_prompt(request.negative_prompt)
    mp3_bitrate = _resolve_mp3_bitrate(request.mp3_bitrate)
    with tempfile.TemporaryDirectory(prefix="llm-music-") as tmp_dir:
        output_path = Path(tmp_dir) / "output.mp3"
        _, seed = generator.generate_to_file(
            prompt=request.prompt.strip(),
            output_path=output_path,
            duration=request.duration,
            negative_prompt=negative_prompt,
            seed=request.seed,
            steps=request.steps,
            mp3_bitrate=mp3_bitrate,
            title=request.title,
            artist=request.author,
            album=request.album,
        )
        return output_path.read_bytes(), seed, negative_prompt, mp3_bitrate


@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    generator: MusicGenerator = app.state.generator

    async with _generation_lock:
        try:
            mp3_bytes, seed, negative_prompt, mp3_bitrate = await asyncio.to_thread(
                _generate_mp3_bytes,
                generator,
                request,
            )
        except MusicGeneratorError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    prompt = request.prompt.strip()
    title = request.title if request.title is not None else prompt
    author = request.author if request.author is not None else "Stable Audio 3"

    return GenerateResponse(
        seed=seed,
        duration=request.duration,
        prompt=prompt,
        negative_prompt=negative_prompt,
        steps=request.steps,
        mp3_bitrate=mp3_bitrate,
        title=title,
        author=author,
        album=request.album,
        content_type="audio/mpeg",
        filename="output.mp3",
        size_bytes=len(mp3_bytes),
        data=base64.b64encode(mp3_bytes).decode("ascii"),
    )
