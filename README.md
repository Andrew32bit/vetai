# VetAI для владельцев кошек и собак

[Открыть VetAI в Telegram](https://t.me/vetai_app_bot?start=src_github_readme) · [Сайт](https://andrew32bit.github.io/vetai/) · [Канал проекта](https://t.me/vetai_channel)

Получили результаты анализов перед приёмом? Загрузите фото бланка или одностраничный PDF в VetAI. ИИ объяснит названия показателей и поможет подготовить вопросы ветеринару. В приложении также можно показать фотографию питомца и описать изменения в его поведении.

В бета-версии доступны 10 бесплатных запросов в день. В Telegram нажмите «Старт», затем «Открыть VetAI» и выберите кошку или собаку.

## Подготовка к приёму

- [Как подготовить бланк анализа крови и сверить распознанные цифры](https://andrew32bit.github.io/vetai/analizy/)
- [Как сфотографировать кожу, уши или глаза питомца](https://andrew32bit.github.io/vetai/foto/)
- [Как описать симптомы и составить список вопросов врачу](https://andrew32bit.github.io/vetai/simptomy/)

Перед загрузкой скройте персональные данные. Запросы обрабатывают внешние провайдеры ИИ. Сервис сохраняет переписку и результаты проверок. Ответы могут содержать ошибки. Диагноз и лечение обсуждайте с ветеринаром.

## Для разработчиков

Сервер использует FastAPI и SQLite, клиент — React и Vite. Для локального запуска используйте отдельного тестового бота и базу. Укажите его токен в `backend/.env`. Вне Telegram сайт показывает публичную страницу. Mini App передаёт `WebApp.initData` в заголовке `x-telegram-init-data`. Сервер проверяет подпись и срок действия.

```sh
cd backend
python -m pip install -r requirements.txt
python tests/test_ai_fallback.py
python tests/test_growth.py
uvicorn app.main:app --port 8000
```

В другом терминале соберите статические страницы и приложение.

```sh
cd frontend
npm ci
VITE_API_URL=http://localhost:8000 BASE_PATH=/vetai/ npm run build
BASE_PATH=/vetai/ npm run preview
```
