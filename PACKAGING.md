# Сборка EXE для Windows

Приложение: **Electron** (окно) + **React** (интерфейс) + **Python FastAPI** (backend в `resources/backend`).

## Важно

- **PyInstaller** собирает backend только **на Windows** (на macOS/Linux получится другая платформа).
- Готовый установщик: `AI Laboratory Assistant-Setup-0.1.0.exe` (NSIS).

## Способ 1 — GitHub Actions (рекомендуется)

1. Залейте проект в GitHub.
2. **Actions** → **Build Windows installer** → **Run workflow**.
3. Скачайте артефакт **AI-Laboratory-Assistant-Windows** (файл `.exe`).

Или создайте тег `v0.1.0` — сборка запустится автоматически.

## Способ 2 — сборка на Windows вручную

### Требования

- Windows 10/11 x64
- [Node.js](https://nodejs.org/) 20+
- [Python](https://www.python.org/) 3.12

### Команды (PowerShell)

```powershell
cd путь\к\AI

# Backend
cd backend
.\scripts\build-windows.ps1
cd ..

# Frontend + Electron + установщик
npm install
npm run dist:win
```

Установщик появится в папке **`release/`**.

### Настройка API (GateLLM)

После первого запуска отредактируйте файл:

`%APPDATA%\ai-laboratory-assistant\.env`

(создаётся из `.env.example` автоматически)

```env
OPENAI_API_KEY=ваш_ключ
OPENAI_BASE_URL=https://gatellm.ru/v1
OPENAI_MODEL=openai/gpt-4o-mini
```

Перезапустите приложение.

## Режим разработки (без EXE)

```bash
npm run dev
```

Backend и Vite запускаются отдельно; Electron подключается к `http://127.0.0.1:5173`.
