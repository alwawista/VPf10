# VPf10 — AI Client Report Generator

Автоматическое формирование PDF-отчётов по диалогам с клиентами с помощью ИИ (ProxyAPI), HTML-шаблонов (Jinja2) и WeasyPrint.

## Структура проекта

```
VPf10/
├── main.py                 # точка входа (CLI / Flask API)
├── templates/              # HTML-шаблоны отчётов
├── reports/                # готовые PDF и макеты
├── utils/
│   ├── ai_processor.py     # анализ диалога → JSON
│   ├── image_generator.py  # генерация макета (design)
│   └── pdf_generator.py    # HTML → PDF
├── sample_dialog.txt       # пример для client-отчёта
├── sample_design_dialog.txt
├── EnvExample
└── requirements.txt
```

## Установка

```powershell
cd D:\vibe-coding\VPf10
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Скопируйте `EnvExample` в `.env` и укажите `PROXY_API_KEY`.

## Запуск

### Отчёт по диалогу с клиентом

```powershell
.\venv\Scripts\python.exe main.py -t client -f sample_dialog.txt
```

### Отчёт по заказу дизайна сайта (с макетом)

```powershell
.\venv\Scripts\python.exe main.py -t design -f sample_design_dialog.txt
```

С готовым промптом для изображения:

```powershell
.\venv\Scripts\python.exe main.py -t design -f sample_design_dialog.txt --image-prompt-file prompts/greenbox_image_prompt.txt
```

### Интерактивный режим

```powershell
.\venv\Scripts\python.exe main.py
```

### Flask API

```powershell
.\venv\Scripts\python.exe main.py --api
```

```json
POST /generate-report
{
  "type": "client",
  "dialog": "текст транскрибации..."
}
```

Для design-отчёта: `"type": "design"`, опционально `"image_prompt": "..."`.

## Типы отчётов

| Тип | Описание |
|-----|----------|
| `client` | Анализ диалога → JSON → PDF |
| `design` | Заказ дизайна сайта → промпт → изображение макета → PDF |

## Переменные окружения

| Переменная | Назначение |
|------------|------------|
| `PROXY_API_KEY` | Ключ ProxyAPI |
| `OPENAI_BASE_URL` | `https://api.proxyapi.ru/openai/v1` |
| `CHAT_MODEL` | Модель для анализа текста |
| `IMAGE_MODEL` | Модель для генерации макета (`gpt-image-2`) |

## Логирование

```powershell
.\venv\Scripts\python.exe main.py -t client -f sample_dialog.txt --log-level DEBUG
```
