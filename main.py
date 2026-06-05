"""
AI Client Report Generator — автоматическое формирование PDF-отчётов
по диалогам с клиентами с помощью ИИ и HTML-шаблонов.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from utils.ai_processor import process_design_order_with_ai, process_dialog_with_ai
from utils.image_generator import generate_design_image
from utils.pdf_generator import ReportType, generate_pdf

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

REPORT_TYPE_LABELS = {
    "client": "Отчёт по диалогу с клиентом",
    "design": "Отчёт по заказу дизайна сайта",
}


def read_dialog_text(file_path: Path | None) -> str:
    """Читает транскрибацию из файла или запрашивает ввод вручную."""
    if file_path:
        if not file_path.exists():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        logger.info("Чтение транскрибации из файла: %s", file_path)
        text = file_path.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"Файл пуст: {file_path}")
        logger.info("Транскрибация загружена (%d символов)", len(text))
        return text

    print("Введите транскрибацию диалога (пустая строка — завершить ввод):")
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line == "" and lines:
            break
        lines.append(line)

    text = "\n".join(lines).strip()
    if not text:
        raise ValueError("Транскрибация не введена")
    return text


def choose_report_type(explicit: ReportType | None) -> ReportType:
    """Возвращает тип отчёта из аргумента CLI или интерактивного выбора."""
    if explicit:
        return explicit

    print("Выберите тип отчёта:")
    print("  1 — Отчёт по диалогу с клиентом")
    print("  2 — Отчёт по заказу дизайна сайта")
    choice = input("Номер [1]: ").strip() or "1"
    return "design" if choice == "2" else "client"


def create_client_report(dialog_text: str) -> Path:
    """Полный цикл: ИИ-анализ → HTML → PDF."""
    logger.info("Анализ диалога через ProxyAPI...")
    report_data = process_dialog_with_ai(dialog_text)
    logger.info("Структурированные данные получены: client=%s", report_data.get("client_name"))

    logger.info("Генерация PDF...")
    pdf_path = generate_pdf(report_data, report_type="client")
    logger.info("PDF сохранён: %s", pdf_path)
    return pdf_path


def create_design_report(
    dialog_text: str,
    image_prompt: str | None = None,
) -> Path:
    """Полный цикл: ИИ-анализ → промпт → изображение → PDF."""
    logger.info("Анализ заказа дизайна через ProxyAPI...")
    report_data = process_design_order_with_ai(dialog_text)
    logger.info("Данные заказа получены: client=%s", report_data.get("client_name"))

    if image_prompt:
        report_data["image_prompt"] = image_prompt.strip()
        report_data["image_prompt_display"] = report_data["image_prompt"]
        logger.info("Используется заданный промпт для макета")
    else:
        logger.info("Промпт для макета сформирован моделью")

    logger.info("Генерация изображения макета...")
    image_path = generate_design_image(report_data["image_prompt"])
    logger.info("Изображение сохранено: %s", image_path)

    logger.info("Генерация PDF с макетом...")
    pdf_path = generate_pdf(
        report_data,
        report_type="design",
        image_path=image_path,
    )
    logger.info("PDF сохранён: %s", pdf_path)
    return pdf_path


def create_report(
    dialog_text: str,
    report_type: ReportType,
    image_prompt: str | None = None,
) -> Path:
    if report_type == "design":
        return create_design_report(dialog_text, image_prompt=image_prompt)
    return create_client_report(dialog_text)


def read_image_prompt(
    inline_prompt: str | None,
    prompt_file: Path | None,
) -> str | None:
    if inline_prompt:
        return inline_prompt.strip()
    if prompt_file:
        if not prompt_file.exists():
            raise FileNotFoundError(f"Файл промпта не найден: {prompt_file}")
        text = prompt_file.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"Файл промпта пуст: {prompt_file}")
        return text
    return None


def run_cli(
    file_path: Path | None,
    report_type: ReportType | None,
    image_prompt: str | None = None,
    image_prompt_file: Path | None = None,
) -> None:
    selected_type = choose_report_type(report_type)
    logger.info("Тип отчёта: %s", REPORT_TYPE_LABELS[selected_type])

    prompt_override = read_image_prompt(image_prompt, image_prompt_file)
    if prompt_override and selected_type != "design":
        raise ValueError("Промпт макета (--image-prompt) доступен только для type=design")
    if prompt_override:
        logger.info("Загружен внешний промпт для макета (%d символов)", len(prompt_override))

    dialog_text = read_dialog_text(file_path)
    pdf_path = create_report(dialog_text, selected_type, image_prompt=prompt_override)
    logger.info(
        "Отчёт успешно создан: %s",
        pdf_path.relative_to(PROJECT_ROOT).as_posix(),
    )


def run_api() -> None:
    import os

    from flask import Flask, jsonify, request

    app = Flask(__name__)

    @app.post("/generate-report")
    def generate_report_endpoint():
        payload = request.get_json(silent=True) or {}
        dialog_text = (payload.get("dialog") or "").strip()
        report_type = (payload.get("type") or "client").strip()
        image_prompt = (payload.get("image_prompt") or "").strip() or None

        if not dialog_text:
            return jsonify({"error": "Поле 'dialog' обязательно"}), 400
        if report_type not in REPORT_TYPE_LABELS:
            return jsonify({"error": "Поле 'type' должно быть 'client' или 'design'"}), 400
        if image_prompt and report_type != "design":
            return jsonify({"error": "Поле 'image_prompt' доступно только для type=design"}), 400

        try:
            logger.info("API-запрос: type=%s, dialog_len=%d", report_type, len(dialog_text))
            pdf_path = create_report(
                dialog_text,
                report_type,  # type: ignore[arg-type]
                image_prompt=image_prompt,
            )
        except (ValueError, RuntimeError) as exc:
            logger.warning("Ошибка запроса: %s", exc)
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            logger.exception("Внутренняя ошибка API")
            return jsonify({"error": f"Внутренняя ошибка: {exc}"}), 500

        return jsonify(
            {
                "message": "Отчёт успешно создан",
                "type": report_type,
                "pdf_path": pdf_path.relative_to(PROJECT_ROOT).as_posix(),
            }
        )

    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    logger.info("Flask API: http://%s:%d/generate-report", host, port)
    app.run(host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Client Report Generator — PDF-отчёты по диалогам с клиентами"
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        help="Путь к текстовому файлу с транскрибацией диалога",
    )
    parser.add_argument(
        "-t",
        "--type",
        choices=["client", "design"],
        default=None,
        help="Тип отчёта: client — диалог с клиентом, design — заказ дизайна сайта",
    )
    parser.add_argument(
        "--image-prompt",
        help="Готовый промпт для генерации макета (только type=design)",
    )
    parser.add_argument(
        "--image-prompt-file",
        type=Path,
        help="Файл с промптом для макета (только type=design)",
    )
    parser.add_argument(
        "--api",
        action="store_true",
        help="Запустить Flask API вместо CLI",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Уровень логирования (по умолчанию: INFO)",
    )
    args = parser.parse_args()

    setup_logging(level=getattr(logging, args.log_level))
    logger.info("Запуск AI Client Report Generator")

    try:
        if args.api:
            run_api()
        else:
            run_cli(
                args.file,
                args.type,
                image_prompt=args.image_prompt,
                image_prompt_file=args.image_prompt_file,
            )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        logger.error("Ошибка: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
