"""Собирает реальные HTTP-обмены проекта для иллюстраций отчёта.

Запускать при поднятом docker compose. Скрипт создаёт только новые
синтетические записи и не изменяет существующие данные.
"""
import json
import uuid
from pathlib import Path

import requests

DRIVERS = "http://localhost:5001"
PRICING = "http://localhost:5002"
TRIPS = "http://localhost:5003"
OUT = Path(__file__).resolve().parent / "api_examples.json"

session = requests.Session()
examples = []


def call(title, method, url, body=None, note=""):
    response = session.request(method, url, json=body, timeout=10)
    try:
        payload = response.json()
    except ValueError:
        payload = response.text
    examples.append({
        "title": title,
        "method": method,
        "url": url,
        "request": body,
        "status": response.status_code,
        "response": payload,
        "note": note,
    })
    print(f"{method:4} {url} -> {response.status_code}")
    return response


suffix = uuid.uuid4().hex[:6]
driver_ref = f"DRV-DEMO-{suffix}"
vehicle_ref = f"VEH-DEMO-{suffix}"
driver_payload = {
    "driver_reference": driver_ref,
    "display_name": "Учебный Водитель",
    "vehicle_reference": vehicle_ref,
    "vehicle_type": "sedan",
}

# 1. Создание водителя и чтение его карточки.
r = call("Создание водителя", "POST", f"{DRIVERS}/api/v1/drivers", driver_payload)
driver = r.json()
driver_id = driver["id"]
call("Карточка водителя", "GET", f"{DRIVERS}/api/v1/drivers/{driver_id}")

# 2. Два запроса на одного водителя: первый успешен, второй отклонён.
trip_a_ref = f"TRIP-DEMO-A-{suffix}"
trip_b_ref = f"TRIP-DEMO-B-{suffix}"
base_trip = {
    "rider_reference": "rider-demo-001",
    "origin_zone": "ZONE-A",
    "destination_zone": "ZONE-B",
    "tariff_code": "TEST-STANDARD",
}
trip_a = call("Поездка A", "POST", f"{TRIPS}/api/v1/trips", {**base_trip, "trip_reference": trip_a_ref}).json()
trip_b = call("Поездка B", "POST", f"{TRIPS}/api/v1/trips", {**base_trip, "trip_reference": trip_b_ref}).json()
call("Назначение водителя на поездку A", "POST", f"{TRIPS}/api/v1/trips/{trip_a['id']}/assign", {"driver_id": driver_id})
call("Повторное назначение того же водителя на поездку B", "POST",
     f"{TRIPS}/api/v1/trips/{trip_b['id']}/assign", {"driver_id": driver_id},
     "Ожидается 409 DRIVER_NOT_AVAILABLE")
call("Освобождение водителя отменой поездки A", "POST", f"{TRIPS}/api/v1/trips/{trip_a['id']}/cancel")

# 3. Полный успешный сценарий поездки на отдельном водителе.
driver2_payload = {
    "driver_reference": f"DRV-TRIP-{suffix}",
    "display_name": "Водитель Поездки",
    "vehicle_reference": f"VEH-TRIP-{suffix}",
    "vehicle_type": "comfort",
}
driver2 = call("Создание водителя для поездки", "POST", f"{DRIVERS}/api/v1/drivers", driver2_payload).json()
driver2_id = driver2["id"]
trip_c_ref = f"TRIP-DEMO-C-{suffix}"
trip_c = call("Поездка C", "POST", f"{TRIPS}/api/v1/trips", {**base_trip, "trip_reference": trip_c_ref}).json()
call("Назначение водителя на поездку C", "POST", f"{TRIPS}/api/v1/trips/{trip_c['id']}/assign", {"driver_id": driver2_id})
call("Начало поездки C", "POST", f"{TRIPS}/api/v1/trips/{trip_c['id']}/start")
call("Завершение поездки C", "POST", f"{TRIPS}/api/v1/trips/{trip_c['id']}/complete",
     {"actual_distance_m": 12500, "actual_duration_seconds": 1500})
call("Итоговое состояние поездки C", "GET", f"{TRIPS}/api/v1/trips/{trip_c['id']}")
call("Стоимость поездки C", "GET", f"{PRICING}/api/v1/trips/{trip_c['id']}/fare")

# 4. Повторное завершение уже завершённой поездки.
call("Повторное завершение поездки C", "POST", f"{TRIPS}/api/v1/trips/{trip_c['id']}/complete",
     {"actual_distance_m": 99999, "actual_duration_seconds": 9999},
     "Ожидается 409 INVALID_TRANSITION")

# 5. Отмена назначенной поездки и освобождение водителя.
trip_d_ref = f"TRIP-DEMO-D-{suffix}"
trip_d = call("Поездка D", "POST", f"{TRIPS}/api/v1/trips", {**base_trip, "trip_reference": trip_d_ref}).json()
call("Назначение водителя на поездку D", "POST", f"{TRIPS}/api/v1/trips/{trip_d['id']}/assign", {"driver_id": driver2_id})
call("Отмена поездки D", "POST", f"{TRIPS}/api/v1/trips/{trip_d['id']}/cancel")
call("Состояние водителя после отмены", "GET", f"{DRIVERS}/api/v1/drivers/{driver2_id}")

# 6. Попытка начать поездку без водителя.
trip_e_ref = f"TRIP-DEMO-E-{suffix}"
trip_e = call("Поездка E", "POST", f"{TRIPS}/api/v1/trips", {**base_trip, "trip_reference": trip_e_ref}).json()
call("Начало поездки без водителя", "POST", f"{TRIPS}/api/v1/trips/{trip_e['id']}/start",
     note="Ожидается 409 INVALID_TRANSITION")

# 7. Тариф и повторное создание тарифа.
call("Тариф TEST-STANDARD", "GET", f"{PRICING}/api/v1/tariffs/TEST-STANDARD")
call("Повторное создание тарифа", "POST", f"{PRICING}/api/v1/tariffs", {
    "code": "TEST-STANDARD",
    "base_fare_minor": 10000,
    "per_km_minor": 2500,
    "per_minute_minor": 500,
    "minimum_fare_minor": 15000,
    "currency": "RUB",
}, "Ожидается 409 DUPLICATE_TARIFF")

# 8. Ранее сохранённая поездка, завершённая при недоступном Pricing.
call("Поездка с fare_status=pending", "GET", f"{TRIPS}/api/v1/trips/20",
     note="Пример результата сценария pricing_unavailable")

# 9. Ошибка валидации.
call("Неполный запрос на создание водителя", "POST", f"{DRIVERS}/api/v1/drivers",
     {"driver_reference": f"DRV-BAD-{suffix}"}, "Ожидается 400 VALIDATION_ERROR")

OUT.write_text(json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8")
print("saved", OUT)
print(json.dumps({"driver_id": driver_id, "driver2_id": driver2_id,
                  "trip_a": trip_a["id"], "trip_b": trip_b["id"],
                  "trip_c": trip_c["id"], "trip_d": trip_d["id"], "trip_e": trip_e["id"]}, ensure_ascii=False))
