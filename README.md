<div align="center">

# 📢 Telegram Broadcast Bot

[![Python](https://img.shields.io/badge/python-3.10%2B-blue?style=flat)](https://www.python.org/)
[![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?style=flat&logo=telegram)](https://github.com/aiogram/aiogram)
[![Telethon](https://img.shields.io/badge/telethon-userbot-2CA5E0?style=flat&logo=telegram)](https://github.com/LonamiWebs/Telethon)

Автоматическая рассылка сообщений в Telegram-группы и каналы по расписанию, с гибкими настройками для каждого чата. Управление через Telegram-бота, отправка — через userbot (Telethon).

</div>

---

## Возможности

- Добавление групп/каналов через кнопку выбора, ID/username или пересланное сообщение
- Контент: текст с форматированием, фото, видео, GIF, медиагруппа (альбом), premium-эмодзи
- Индивидуальный интервал отправки для каждого чата (от 1 минуты)
- Часы отправки по МСК для каждого чата — окно может переходить через полночь
- Отправка в конкретный топик (тему) группы
- Уведомления администраторам об ошибках отправки — включаются отдельно для каждого чата
- Включение/выключение любого чата или всех сразу
- Статистика: успешные и неуспешные отправки, время последней отправки
- Автоматическая пауза при FloodWait от Telegram

---

## Быстрый старт

**Требуется:** Python 3.10+ (или Docker), Telegram Bot Token, API ID/Hash, аккаунт для userbot

```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo
cp .env.example .env   # заполните BOT_TOKEN, API_ID, API_HASH, ADMIN_IDS
```

```bash
# Docker (рекомендуется)
docker compose run --rm bot   # первый запуск — интерактивная авторизация userbot
docker compose up -d          # последующие запуски

# или локально
pip install -r requirements.txt
python main.py
```

При первом запуске userbot запросит авторизацию (номер телефона, код из Telegram, при необходимости пароль 2FA). После этого создаётся файл сессии, и при следующих запусках вход не требуется.

---

## Настройка

Токен бота — [@BotFather](https://t.me/BotFather), API ID/Hash — [my.telegram.org](https://my.telegram.org), свой Telegram ID — [@userinfobot](https://t.me/userinfobot).

| Переменная     | Обязательна | По умолчанию | Описание                                        |
| -------------- | ------------ | ------------ | ------------------------------------------------ |
| `BOT_TOKEN`    | ✅           | —            | Токен бота от @BotFather                          |
| `API_ID`       | ✅           | —            | ID приложения с my.telegram.org                   |
| `API_HASH`     | ✅           | —            | Hash приложения с my.telegram.org                  |
| `ADMIN_IDS`    | ✅           | —            | Telegram ID администраторов через запятую          |
| `SESSION_NAME` | —            | `userbot`    | Имя файла сессии userbot                           |
| `DB_PATH`      | —            | `bot.db`     | Путь к базе данных SQLite                          |

---

## Использование

Откройте бота в Telegram и отправьте `/start` или `/menu`.

### Добавление чата

1. Нажмите **➕ Добавить чат**
2. Нажмите **📌 Выбрать группу** и выберите чат, либо отправьте ID (`-1001234567890`), username (`@mygroup`) или перешлите сообщение из нужной группы/канала

### Карточка чата

| Кнопка | Действие |
|---|---|
| 🔌 Включить / Выключить | Включить или остановить рассылку для этого чата |
| ⏱ Изменить интервал | Периодичность отправки: `15м`, `2ч`, `1д` и т.д. |
| 🕐 Часы отправки | Окно по МСК, например `09:00-22:00`; `0` — снять ограничение |
| 🧵 Изменить тему | Топик группы (ID или пересланное сообщение) |
| ✍️ Изменить текст | Текст или медиа для рассылки |
| 🔔 Уведомления об ошибках | Присылать админам сообщение при ошибке отправки в этот чат (по умолчанию выключено) |
| 🗑 Удалить чат | Удалить чат из рассылки |

### Форматы интервала

| Суффикс | Значение |
|---|---|
| `с` / `s` | секунды |
| `м` / `m` | минуты |
| `ч` / `h` | часы |
| `д` / `d` | дни |

Примеры: `30м`, `2ч`, `1д`, `90s`.

### Команды

| Команда | Описание |
|---|---|
| `/start`, `/menu` | Открыть главное меню |
| `/status` | Статус userbot и ближайшая отправка |

---

## Структура проекта

```
├── main.py                  # Точка входа, инициализация и запуск
├── config.py                # Загрузка переменных окружения
├── app/
│   ├── handlers/router.py   # Обработчики команд и callback-ов
│   ├── services/
│   │   ├── sender.py        # Фоновый цикл рассылки
│   │   └── media.py         # Загрузка, хранение и отправка медиа
│   ├── db/repository.py     # Работа с SQLite (чаты и медиафайлы)
│   ├── models/
│   │   ├── chat.py          # Датакласс Chat
│   │   └── payload.py       # Модели контента и сериализация
│   ├── callbacks.py         # CallbackData-классы для aiogram
│   ├── keyboards.py         # Inline и Reply клавиатуры
│   ├── middleware.py        # Инъекция зависимостей в хендлеры
│   ├── states.py            # FSM-состояния
│   └── utils.py             # Вспомогательные функции
├── Dockerfile
└── docker-compose.yml
```

---

## Стек

| Пакет | Назначение |
|---|---|
| [aiogram](https://github.com/aiogram/aiogram) | Telegram Bot API |
| [Telethon](https://github.com/LonamiWebs/Telethon) | Telegram userbot (MTProto) |
| [aiosqlite](https://github.com/omnilib/aiosqlite) | Асинхронная работа с SQLite |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | Загрузка `.env` |
