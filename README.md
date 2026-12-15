# VetAI для владельцев кошек и собак

[Открыть VetAI в Telegram](https://t.me/vetai_app_bot?startapp=src_github_readme) · [Сайт](https://andrew32bit.github.io/vetai/) · [Канал проекта](https://t.me/vetai_channel)

Получили результаты анализов перед приёмом? Загрузите фото бланка или одностраничный PDF в VetAI. ИИ объяснит названия показателей и поможет подготовить вопросы ветеринару. В приложении также можно показать фотографию питомца и описать изменения в его поведении.

В бета-версии доступны 10 бесплатных запросов в день. Откройте приложение в Telegram и выберите кошку или собаку.

## Подготовка к приёму

[Составить заметку для врача](https://andrew32bit.github.io/vetai/zametka/?src=github) · [Скачать бланк PDF](https://andrew32bit.github.io/vetai/VetAI-blank.pdf) · [Посмотреть пример за 19 секунд](https://andrew32bit.github.io/vetai/visit.mp4)

Шаблон работает в браузере без регистрации. Перед закрытием страницы скопируйте текст или сохраните его в PDF. Кнопка «Поделиться» передаёт только ссылку на пустую форму.

- [Как вести дневник наблюдений всей семьёй](https://andrew32bit.github.io/vetai/dnevnik/)
- [Что взять на первый приём с питомцем из приюта](https://andrew32bit.github.io/vetai/iz-priyuta/)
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
