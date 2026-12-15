# Такси — микросервисная платформа

Учебный проект по дисциплине «Технологии информационных сетей»: три Flask-микросервиса,
PostgreSQL и вспомогательная панель, запуск через Docker Compose.

Все данные учебные: вымышленные водители, пассажиры, автомобили и условные зоны
`ZONE-A` / `ZONE-B`. Реальная геолокация и платёжные системы не используются.

## Состав

| Сервис | Порт на хосте | Ответственность |
|--------|---------------|-----------------|
| `drivers_service` | 5001 | Реестр водителей, атомарное назначение и идемпотентное освобождение |
| `pricing_service` | 5002 | Тарифы, расчёт стоимости, идемпотентная обработка событий |
| `trips_service` | 5003 | Жизненный цикл поездки, оркестрация Drivers и Pricing |
| `frontend` | 8080 | HTML-панель проверки состояния сервисов |
| `db` | 5432 | PostgreSQL 15, база `main_db` |

## Схема взаимодействия

```text
frontend ──HTTP──> trips_service ──HTTP──> drivers_service
                        │
                        └──HTTP──> pricing_service

все сервисы ──SQL──> PostgreSQL (общая БД main_db, таблицы разделены логически)
```

Trips не обращается к таблицам Drivers и Pricing: он вызывает их внутренние HTTP-маршруты.
Каждый сервис — единственный владелец своего состояния.

## Жизненный цикл поездки

```text
requested → driver_assigned → in_progress → completed
     │              │
     └──────────────┴──→ cancelled
```

`completed` и `cancelled` — конечные статусы. Начать поездку без водителя нельзя.
Отдельно ведётся состояние расчёта: `not_requested`, `pending`, `calculated`.

## Правила расчёта стоимости

Денежные значения — целые числа в минимальных единицах, `float` не используется.

```text
distance_units = ceil(actual_distance_m / 1000)
duration_units = ceil(actual_duration_seconds / 60)
amount  = base_fare + distance_units * per_km + duration_units * per_minute
final   = max(amount, minimum_fare)
```

Пример: 12 500 м, 1 500 с, тариф `TEST-STANDARD` → 13 × 2500 + 25 × 500 + 10 000 = **55 000**.

## Запуск

Нужен Docker Desktop. Из корня проекта:

```bash
docker compose up --build -d    # сборка и запуск в фоне
docker compose ps               # пять контейнеров, db (healthy)
curl http://localhost:5001/health
docker compose down             # остановка, данные сохраняются
docker compose down -v          # остановка + удаление тома БД
```

Перед первым запуском при необходимости скопируйте `.env.example` в `.env`
в корне и в каталогах сервисов.

Бэкенд: 5001 / 5002 / 5003, панель: <http://localhost:8080>.

## Инициализация базы

Таблицы `drivers`, `trips`, `tariffs`, `fares`, `events` создаются автоматически при старте
сервисов (`CREATE TABLE IF NOT EXISTS`). Отдельные миграции не используются.

Подключение из DBeaver: `127.0.0.1:5432`, база `main_db`, пользователь `admin`.

## Примеры HTTP-запросов

```bash
# Создать водителя
curl -X POST http://localhost:5001/api/v1/drivers -H "Content-Type: application/json" \
  -d '{"driver_reference":"drv-1","display_name":"Иван","vehicle_reference":"v-1","vehicle_type":"sedan"}'

# Создать тариф
curl -X POST http://localhost:5002/api/v1/tariffs -H "Content-Type: application/json" \
  -d '{"code":"TEST-STANDARD","base_fare_minor":10000,"per_km_minor":2500,"per_minute_minor":500,"minimum_fare_minor":15000}'

# Создать поездку
curl -X POST http://localhost:5003/api/v1/trips -H "Content-Type: application/json" \
  -d '{"trip_reference":"t-1","rider_reference":"r-1","origin_zone":"ZONE-A","destination_zone":"ZONE-B","tariff_code":"TEST-STANDARD"}'

# Назначить / начать / завершить
curl -X POST http://localhost:5003/api/v1/trips/1/assign -H "Content-Type: application/json" -d '{"driver_id":1}'
curl -X POST http://localhost:5003/api/v1/trips/1/start
curl -X POST http://localhost:5003/api/v1/trips/1/complete -H "Content-Type: application/json" \
  -d '{"actual_distance_m":12500,"actual_duration_seconds":1500}'

# Узнать стоимость
curl http://localhost:5002/api/v1/trips/1/fare
```

## Симулятор

```bash
python simulator/trip_simulator.py                 # список сценариев
python simulator/trip_simulator.py normal_trip
python simulator/trip_simulator.py duplicate_completion
python simulator/trip_simulator.py pricing_unavailable
python simulator/trip_simulator.py driver_already_assigned
python simulator/trip_simulator.py cancel_assigned_trip
```

Симулятор запускается с хоста и обращается к опубликованным портам 5001–5003.

## Тесты

```bash
pip install -r tests/requirements-test.txt
pytest tests/ -v
```

Пять интеграционных тестов. Стенд должен быть запущен: внешние вызовы не подменяются заглушками.

## Поведение при недоступности сервисов

- Drivers недоступен при назначении → `503`/`504`, поездка остаётся `requested`, водитель не занят.
- Pricing недоступен при завершении → поездка остаётся `completed`, `fare_status = pending`,
  факт завершения не откатывается.
- Не удалось освободить водителя → поездка остаётся `completed`, водитель остаётся `on_trip`;
  отдельного поля `driver_release_pending` в текущей версии нет.
- Все межсервисные вызовы — таймаут 5 секунд, бесконечных повторов нет.
- Сквозной `X-Correlation-ID` передаётся во всех вызовах.

## Ограничения

- Все сервисы используют одну базу `main_db`; разделение таблиц логическое, не физическое.
- Нет application factory и Blueprint: каждый сервис — один модуль `app.py`.
- Вместо SQLAlchemy — `psycopg2` с ручными SQL-запросами, миграций нет.
- В контейнерах запущен dev-сервер Flask с `debug=True`, а не Gunicorn.
- `GET /api/v1/drivers` возвращает всех водителей, фильтра по статусу нет.
- Состояние `fare_status = failed` описано, но не выставляется; автоматического повторного
  расчёта нет.
- Тесты только интеграционные, конкурентное назначение отдельно не проверяется.
- Внутренние маршруты `/internal/...` не защищены и доступны любому участнику сети `ms_network`.
- Пароли БД — учебные, вынесены в `.env` и не должны попадать в Git.

## Документация

- `Отчёт_Файзуллин_АР_Вариант_3_ИВТ-ИПОАС-104М.docx` — отчёт по работе.
- `Сценарий_защиты_Файзуллин_АР.docx` / `.md` — текст выступления и ответы на вопросы.
- `Инструкция_запуск_и_работа.md` / `.docx` — запуск, операции, DBeaver, Git.
