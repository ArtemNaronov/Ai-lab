# Backend — AI Laboratory Assistant

Требуется **Python 3.10+** (рекомендуется **3.12**) из‑за [MarkItDown](https://github.com/microsoft/markitdown).

## Установка

```bash
cd backend
chmod +x scripts/setup_venv.sh
./scripts/setup_venv.sh
cp .env.example .env
```

Или вручную:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Запуск

```bash
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## PDF pipeline

1. **MarkItDown** — PDF → Markdown для LLM
2. **pdfplumber / pymupdf** — fallback при ошибке или скудном тексте
3. **GateLLM** — извлечение поручений (см. `OPENAI_*` в `.env`)
