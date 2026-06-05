"""Генерация изображений через ProxyAPI (OpenAI Images API)."""

from __future__ import annotations

import base64
import os
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import APIStatusError, OpenAI

from utils.ai_processor import _get_client

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "reports" / "assets"
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_IMAGE_MODEL = "gpt-image-2"
DEFAULT_IMAGE_SIZE = "1024x1024"
DEFAULT_IMAGE_QUALITY = "auto"


def _build_image_filename() -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return f"mockup_{timestamp}.png"


def _extract_image_bytes(response: Any) -> bytes:
    if not response.data:
        raise RuntimeError("API не вернул данные изображения")

    item = response.data[0]
    if getattr(item, "b64_json", None):
        return base64.b64decode(item.b64_json)

    if getattr(item, "url", None):
        with urllib.request.urlopen(item.url) as resp:
            return resp.read()

    raise RuntimeError("Не удалось извлечь изображение из ответа API")


def generate_design_image(prompt: str, output_dir: Path | None = None) -> Path:
    """
    Генерирует изображение-макет по промпту и сохраняет в reports/assets/.

    Returns:
        Путь к сохранённому PNG-файлу.
    """
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("Промпт для генерации изображения пуст")

    model = os.getenv("IMAGE_MODEL", DEFAULT_IMAGE_MODEL).strip()
    size = os.getenv("IMAGE_SIZE", DEFAULT_IMAGE_SIZE).strip()
    quality = os.getenv("IMAGE_QUALITY", DEFAULT_IMAGE_QUALITY).strip()

    client = _get_client()
    try:
        response = client.images.generate(
            model=model,
            prompt=prompt,
            size=size,
            quality=quality,
            n=1,
        )
    except APIStatusError as exc:
        raise RuntimeError(
            f"Images API ({exc.status_code}): {exc.message}"
        ) from exc

    image_bytes = _extract_image_bytes(response)

    target_dir = output_dir or ASSETS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    output_path = target_dir / _build_image_filename()
    output_path.write_bytes(image_bytes)
    return output_path
