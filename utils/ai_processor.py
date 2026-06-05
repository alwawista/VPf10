"""Взаимодействие с OpenAI через ProxyAPI для анализа диалогов с клиентами."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

CLIENT_REQUIRED_FIELDS = (
    "client_name",
    "topic",
    "main_request",
    "deadlines_and_cost",
    "product_requirements",
    "mood",
    "next_steps",
)

DESIGN_REQUIRED_FIELDS = (
    "client_name",
    "project_summary",
    "target_audience",
    "design_style",
    "color_preferences",
    "key_pages_sections",
    "deadlines_and_cost",
    "additional_requirements",
    "image_prompt",
)

CLIENT_SYSTEM_PROMPT = """Ты — аналитик клиентских диалогов.
По транскрибации разговора извлеки структурированную информацию.

Верни ТОЛЬКО валидный JSON без markdown-обёртки со следующими полями:
- client_name: имя или компания клиента (если неизвестно — «Не указано»)
- topic: тема обращения (кратко, 1–2 предложения)
- main_request: основной запрос или проблема клиента
- deadlines_and_cost: желаемые сроки и стоимость/бюджет (всё, что клиент назвал по срокам, дедлайнам и деньгам)
- product_requirements: что точно должно быть в финальном продукте — основные пожелания, обязательные функции и условия
- mood: эмоциональный тон клиента (например: спокойный, раздражённый, заинтересованный)
- next_steps: рекомендуемые следующие шаги для менеджера

Все значения — строки на русском языке."""

DESIGN_SYSTEM_PROMPT = """Ты — аналитик заказов на дизайн сайтов.
По транскрибации разговора с клиентом подготовь данные для отчёта по заказу дизайна.

Верни ТОЛЬКО валидный JSON без markdown-обёртки со следующими полями:
- client_name: имя или компания клиента (если неизвестно — «Не указано»)
- project_summary: краткое описание проекта и цели сайта
- target_audience: целевая аудитория сайта
- design_style: желаемый стиль (минимализм, корпоративный, яркий и т.д.)
- color_preferences: цветовые предпочтения клиента
- key_pages_sections: ключевые страницы и блоки (главная, каталог, контакты и т.д.)
- deadlines_and_cost: желаемые сроки и бюджет
- additional_requirements: дополнительные пожелания и ограничения
- image_prompt: подробный промпт НА АНГЛИЙСКОМ для генерации изображения-макета главной страницы сайта.
  Промпт должен описывать layout, стиль, цвета, типографику, ключевые секции (hero, навигация, CTA).
  Это промпт для image generation model — без markdown, одной строкой или абзацем.

Поля client_name … additional_requirements — на русском. image_prompt — только на английском."""

DEFAULT_BASE_URL = "https://api.proxyapi.ru/openai/v1"
DEFAULT_MODEL = "gpt-5-mini-2025-08-07"


def _get_api_key() -> str:
    api_key = os.getenv("PROXY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Не задан PROXY_API_KEY в .env")
    return api_key


def _get_client() -> OpenAI:
    base_url = os.getenv("OPENAI_BASE_URL", "").strip() or DEFAULT_BASE_URL
    return OpenAI(api_key=_get_api_key(), base_url=base_url)


def _validate_fields(
    data: dict[str, Any],
    required_fields: tuple[str, ...],
) -> dict[str, str]:
    result: dict[str, str] = {}
    for field in required_fields:
        value = data.get(field)
        if value is None or not str(value).strip():
            result[field] = "Не указано"
        else:
            result[field] = str(value).strip()
    return result


def _call_json_model(system_prompt: str, user_content: str) -> dict[str, Any]:
    model = os.getenv("CHAT_MODEL", DEFAULT_MODEL).strip()
    client = _get_client()

    response = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )

    raw_content = response.choices[0].message.content
    if not raw_content:
        raise RuntimeError("Модель вернула пустой ответ")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Не удалось разобрать JSON от модели: {exc}") from exc

    if not isinstance(parsed, dict):
        raise RuntimeError("Ответ модели должен быть JSON-объектом")

    return parsed


def process_dialog_with_ai(dialog_text: str) -> dict[str, str]:
    """
    Анализирует транскрибацию диалога и возвращает структурированные данные.

    Returns:
        dict с ключами: client_name, topic, main_request, deadlines_and_cost,
        product_requirements, mood, next_steps
    """
    dialog_text = dialog_text.strip()
    if not dialog_text:
        raise ValueError("Текст диалога пуст")

    parsed = _call_json_model(
        CLIENT_SYSTEM_PROMPT,
        f"Транскрибация диалога с клиентом:\n\n{dialog_text}",
    )
    return _validate_fields(parsed, CLIENT_REQUIRED_FIELDS)


def process_design_order_with_ai(dialog_text: str) -> dict[str, str]:
    """
    Анализирует транскрибацию заказа дизайна сайта.

    Returns:
        dict с полями отчёта и image_prompt для генерации макета.
    """
    dialog_text = dialog_text.strip()
    if not dialog_text:
        raise ValueError("Текст диалога пуст")

    parsed = _call_json_model(
        DESIGN_SYSTEM_PROMPT,
        f"Транскрибация заказа на дизайн сайта:\n\n{dialog_text}",
    )
    report_data = _validate_fields(parsed, DESIGN_REQUIRED_FIELDS)

    if report_data["image_prompt"] == "Не указано":
        raise RuntimeError("Модель не сформировала промпт для генерации изображения")

    report_data["image_prompt_display"] = report_data["image_prompt"]
    return report_data
