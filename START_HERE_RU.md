# Быстрый запуск End-term (Mac / VS Code)

Проект **Perfume Atlas** — развитие My Perfume Collection. Старую папку и её Docker volume можно оставить без изменений.

## 1. Настройка

Выполни в терминале новой папки проекта:

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Открой `.env` в VS Code и **замени** оба значения:

- `POSTGRES_PASSWORD` — на собственный приватный пароль PostgreSQL.
- `JWT_SECRET_KEY` — на полученную случайную строку.

Если используешь старый том PostgreSQL, обязательно оставь прежние `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` из старого `.env`, иначе аутентификация к существующему тому не пройдёт.

## 2. Запуск

```bash
docker compose -p perfume-endterm up -d --build
docker compose -p perfume-endterm ps
```

Открой: **http://localhost:5173**. Проверка backend: **http://localhost:5051/api/health**.

Если старая домашка заняла порты 5051 или 5173, сначала **останови** старую (не удаляй том): открой в терминале старую папку и выполни `docker compose stop`.

## 3. Короткая ручная проверка

1. **Как гость:** открывается Explore, поиск `amber`, фильтрация объёма, сортировка по цене и переход на следующую страницу. Обнови браузер: URL и результаты сохраняются. `/perfumes` должен перенаправить на Login.
2. **Создай аккаунт** через Signup, затем Login; никакие демо-пароли не нужны.
3. **My Collection:** Add perfume → Edit → Delete. После добавления он приватный; после переключения `Share publicly` он появляется в Explore.
4. **Price Offers:** открой свой парфюм, добавь цену в магазин (при необходимости создай собственный магазин), измени и удали предложение. Сравнение цен должно учитывать объём и наличие.
5. **Profile:** измени username, затем пароль — после смены пароля потребуется войти снова.
6. **Logout:** выход из аккаунта, а старый токен должен отклоняться сервером.

## 4. Postman

Файл: `postman/Perfume_Atlas_Endterm.postman_collection.json`.

Импортируй его в Postman, открой Collection Runner и запусти папки **по порядку**. Всего **50 запросов**, некоторые намеренно проверяют `400`, `401`, `403`, `404`, `409`. Runner генерирует случайные тестовые аккаунты и удаляет их в конце.

## 5. Если пропал старый Musc Ravageur

Он **не удалён**. Старые строки без owner_id остаются в базе, но не присваиваются первому попавшемуся зарегистрированному пользователю. Для переноса к своей учётной записи после её создания:

```bash
docker compose -p perfume-endterm exec backend python claim_legacy.py --list
docker compose -p perfume-endterm exec backend python claim_legacy.py --username ТВОЙ_USERNAME --perfume-id 1
```

Используй реальный ID. Скрипт откажется переносить чужой или уже закреплённый парфюм.

## 6. После тестов

Проверь, что `.env` не попадёт на GitHub. Отправь **все файлы проекта**, включая `frontend/`, `postman/`, README и `API_DOCUMENTATION.md`. В Teams вставь ссылку и обязательно нажми **Turn in**.
