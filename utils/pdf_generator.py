"""Генерация PDF-отчётов из HTML-шаблонов через Jinja2 и WeasyPrint."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Literal

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"
REPORTS_DIR = PROJECT_ROOT / "reports"

ReportType = Literal["client", "design"]

REPORT_CONFIG: dict[ReportType, dict[str, str]] = {
    "client": {
        "template": "report_template.html",
        "prefix": "report",
    },
    "design": {
        "template": "design_report_template.html",
        "prefix": "design_report",
    },
}


def _build_filename(report_type: ReportType) -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    prefix = REPORT_CONFIG[report_type]["prefix"]
    return f"{prefix}_{timestamp}.pdf"


def render_report_html(
    report_data: dict[str, str],
    report_type: ReportType = "client",
    generated_at: datetime | None = None,
    image_path: Path | None = None,
) -> str:
    """Рендерит HTML-отчёт по данным из AI."""
    env = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template_name = REPORT_CONFIG[report_type]["template"]
    template = env.get_template(template_name)

    context: dict[str, str] = {
        "report": report_data,
        "generated_at": (generated_at or datetime.now()).strftime("%d.%m.%Y %H:%M"),
    }
    if report_type == "design" and image_path:
        context["image_uri"] = image_path.resolve().as_uri()

    return template.render(**context)


def generate_pdf(
    report_data: dict[str, str],
    report_type: ReportType = "client",
    output_dir: Path | None = None,
    image_path: Path | None = None,
) -> Path:
    """
    Подставляет данные в HTML-шаблон и сохраняет PDF.

    Returns:
        Путь к созданному PDF-файлу.
    """
    if report_type == "design" and image_path is None:
        raise ValueError("Для отчёта design необходимо изображение макета")

    target_dir = output_dir or REPORTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    html_content = render_report_html(
        report_data,
        report_type=report_type,
        image_path=image_path,
    )
    filename = _build_filename(report_type)
    output_path = target_dir / filename

    HTML(string=html_content, base_url=str(PROJECT_ROOT)).write_pdf(output_path)
    return output_path
