"""Строит схемы для отчёта: архитектура, последовательность, статусы, БД."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Ellipse

OUT = Path(__file__).resolve().parent / "screenshots"
OUT.mkdir(exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["font.size"] = 10

INK = "#1f2937"
MUTED = "#4b5563"
BLUE = "#dbeafe"
BLUE_E = "#2563eb"
GREEN = "#dcfce7"
GREEN_E = "#16a34a"
ORANGE = "#ffedd5"
ORANGE_E = "#ea580c"
PURPLE = "#ede9fe"
PURPLE_E = "#7c3aed"
GRAY = "#f1f5f9"
GRAY_E = "#64748b"
RED = "#fee2e2"
RED_E = "#dc2626"


def box(ax, x, y, w, h, text, fc=GRAY, ec=GRAY_E, fs=10, bold=False, rounding=0.08):
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.02,rounding_size={rounding}",
                       linewidth=1.5, edgecolor=ec, facecolor=fc)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=INK, fontweight="bold" if bold else "normal", linespacing=1.35)
    return p


def arrow(ax, p1, p2, text="", color=MUTED, style="-|>", ls="-", rad=0.0,
          fs=8.5, text_offset=(0, 0), lw=1.4):
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=12, linewidth=lw,
                        color=color, linestyle=ls,
                        connectionstyle=f"arc3,rad={rad}")
    ax.add_patch(a)
    if text:
        mx, my = (p1[0] + p2[0]) / 2 + text_offset[0], (p1[1] + p2[1]) / 2 + text_offset[1]
        ax.text(mx, my, text, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.92))


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", name)


# ---------------------------------------------------------------- architecture
fig, ax = plt.subplots(figsize=(16, 8.6))
ax.set_xlim(0, 16); ax.set_ylim(0, 8.6); ax.axis("off")

ax.add_patch(FancyBboxPatch((0.25, 0.25), 15.5, 8.05,
                            boxstyle="round,pad=0.02,rounding_size=0.12",
                            linewidth=1.2, edgecolor="#94a3b8", facecolor="#f8fafc",
                            linestyle=(0, (6, 4))))
ax.text(0.45, 8.05, "Docker Compose · сеть ms_network", fontsize=10, color=MUTED)

box(ax, 5.6, 7.05, 4.8, 0.9, "Клиент\nбраузер · curl · симулятор", GRAY, GRAY_E, 10.5, True)

box(ax, 0.65, 4.55, 3.25, 1.35,
    "Frontend · nginx\n:8080\nпанель проверки", GRAY, GRAY_E, 10, True)
box(ax, 4.45, 4.55, 3.25, 1.35,
    "Drivers · Flask\n:5001\nводители и доступность", BLUE, BLUE_E, 10, True)
box(ax, 8.25, 4.55, 3.25, 1.35,
    "Trips · Flask\n:5003\nжизненный цикл поездки", GREEN, GREEN_E, 10, True)
box(ax, 12.05, 4.55, 3.25, 1.35,
    "Pricing · Flask\n:5002\nтарифы и стоимость", ORANGE, ORANGE_E, 10, True)

for x in (2.28, 6.08, 9.88, 13.68):
    arrow(ax, (8.0, 7.05), (x, 5.92), "", color="#64748b", rad=0.0, lw=1.2)
ax.text(8.0, 6.62, "HTTP-запросы", ha="center", fontsize=9, color=MUTED,
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none"))

arrow(ax, (8.25, 5.22), (7.70, 5.22), "assign / release", color=BLUE_E, rad=0.0,
      fs=8.2, text_offset=(0, 0.30))
arrow(ax, (11.50, 5.22), (12.05, 5.22), "TripCompleted", color=ORANGE_E, rad=0.0,
      fs=8.2, text_offset=(0, 0.30))

ax.add_patch(FancyBboxPatch((5.0, 1.35), 6.0, 1.30, boxstyle="round,pad=0.02,rounding_size=0.08",
                            linewidth=1.5, edgecolor=PURPLE_E, facecolor=PURPLE))
ax.add_patch(Ellipse((8.0, 2.65), 6.0, 0.34, facecolor="#ddd6fe", edgecolor=PURPLE_E, linewidth=1.2))
ax.text(8.0, 1.92, "PostgreSQL 15 · main_db\nединый экземпляр\nлогическое разделение таблиц",
        ha="center", va="center", fontsize=10, color=INK, fontweight="bold", linespacing=1.35)

for x in (6.08, 9.88, 13.68):
    arrow(ax, (x, 4.55), (min(max(x, 5.8), 10.2), 2.65), "", color=PURPLE_E, ls=(0, (4, 3)), lw=1.2)
ax.text(8.0, 3.45, "SQL · только собственные таблицы", ha="center", fontsize=9, color=PURPLE_E,
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none"))

ax.text(6.08, 4.12, "drivers", ha="center", fontsize=8.5, color=BLUE_E)
ax.text(9.88, 4.12, "trips", ha="center", fontsize=8.5, color=GREEN_E)
ax.text(13.68, 4.12, "tariffs · fares · events", ha="center", fontsize=8.5, color=ORANGE_E)

ax.plot([0.8, 1.6], [0.75, 0.75], color=BLUE_E, lw=1.5)
ax.text(1.75, 0.75, "межсервисный HTTP", va="center", fontsize=9, color=MUTED)
ax.plot([5.0, 5.8], [0.75, 0.75], color=PURPLE_E, lw=1.5, ls=(0, (4, 3)))
ax.text(5.95, 0.75, "SQL", va="center", fontsize=9, color=MUTED)
ax.plot([7.6, 8.4], [0.75, 0.75], color=GRAY_E, lw=1.5, ls=(0, (6, 4)))
ax.text(8.55, 0.75, "граница Docker Compose", va="center", fontsize=9, color=MUTED)

save(fig, "fig01_architecture.png")


# ---------------------------------------------------------------- sequence
fig, ax = plt.subplots(figsize=(14, 8.2))
ax.set_xlim(0, 14); ax.set_ylim(0, 8.2); ax.axis("off")

parts = [("Клиент", 1.4), ("Trips", 4.1), ("Drivers", 6.8), ("Pricing", 9.5), ("PostgreSQL", 12.4)]
for name, x in parts:
    box(ax, x - 0.8, 7.15, 1.6, 0.55, name, GRAY, GRAY_E, 9.5, True)
    ax.plot([x, x], [0.55, 7.15], color="#cbd5e1", lw=1.1, ls=(0, (4, 3)), zorder=0)

steps = [
    ("1", 1.4, 4.1, "POST /api/v1/trips/{id}/complete", "--", "#2563eb"),
    ("2", 4.1, 12.4, "UPDATE trips: completed, fare_status=pending; COMMIT", "-", "#7c3aed"),
    ("3", 4.1, 9.5, "POST /internal/v1/events/trip-completed", "-", "#ea580c"),
    ("4", 9.5, 12.4, "INSERT events, fares; amount = max(...)", "-", "#7c3aed"),
    ("5", 9.5, 4.1, "201 fare", "--", "#ea580c"),
    ("6", 4.1, 12.4, "UPDATE fare_status=calculated", "-", "#7c3aed"),
    ("7", 4.1, 6.8, "POST .../release", "-", "#2563eb"),
    ("8", 6.8, 12.4, "UPDATE drivers: available", "-", "#7c3aed"),
    ("9", 4.1, 1.4, "200 completed / calculated", "--", "#2563eb"),
]
y = 6.55
for num, x1, x2, text, ls, color in steps:
    arrow(ax, (x1, y), (x2, y), text, color=color, ls=ls, rad=0.0, fs=8.3, lw=1.5)
    ax.text(min(x1, x2) - 0.18, y + 0.14, num, fontsize=8, color=color, ha="right")
    y -= 0.62

ax.text(0.2, 0.2, "Сплошная линия — запрос/команда; пунктир — ответ. Таймаут HTTP — 5 с; "
                  "при недоступности Pricing поездка остаётся completed, fare_status=pending.",
        fontsize=8.5, color=MUTED)
save(fig, "fig02_sequence.png")


# ---------------------------------------------------------------- lifecycle
fig, ax = plt.subplots(figsize=(12.5, 6.4))
ax.set_xlim(0, 12.5); ax.set_ylim(0, 6.4); ax.axis("off")

ax.text(0.35, 5.85, "Статусы поездки", fontsize=12, fontweight="bold", color=INK)
states = [("requested", 0.6, 4.55), ("driver_assigned", 3.55, 4.55),
          ("in_progress", 6.5, 4.55), ("completed", 9.45, 4.55)]
for text, x, y in states:
    box(ax, x, y, 2.45, 0.75, text, GREEN, GREEN_E, 9.5, True)
arrow(ax, (3.05, 4.92), (3.55, 4.92), "", color=GREEN_E)
arrow(ax, (6.0, 4.92), (6.5, 4.92), "", color=GREEN_E)
arrow(ax, (8.95, 4.92), (9.45, 4.92), "", color=GREEN_E)
box(ax, 3.55, 2.85, 2.45, 0.75, "cancelled", RED, RED_E, 9.5, True)
arrow(ax, (1.82, 4.55), (4.30, 3.60), "cancel", color=RED_E, rad=-0.18, fs=8.5,
      text_offset=(-0.25, 0.20))
arrow(ax, (4.78, 4.55), (4.78, 3.60), "cancel", color=RED_E, fs=8.5, text_offset=(0.40, 0))

ax.text(0.35, 2.05, "Статусы расчёта стоимости", fontsize=12, fontweight="bold", color=INK)
fare = [("not_requested", 0.6, 0.95), ("pending", 3.55, 0.95),
        ("calculated", 6.5, 0.95)]
for text, x, y in fare:
    box(ax, x, y, 2.45, 0.65, text, ORANGE, ORANGE_E, 9.5, True)
arrow(ax, (3.05, 1.27), (3.55, 1.27), "", color=ORANGE_E)
arrow(ax, (6.0, 1.27), (6.5, 1.27), "", color=ORANGE_E)
box(ax, 9.45, 0.95, 2.45, 0.65, "failed", GRAY, GRAY_E, 9.5, True)
ax.text(0.6, 0.30, "Фактические переходы: completed и cancelled — конечные; "
                   "failed описан в перечислении, но в текущей версии не используется.",
        fontsize=8.5, color=MUTED)
save(fig, "fig03_lifecycle.png")


# ---------------------------------------------------------------- database schema
fig, ax = plt.subplots(figsize=(16, 10))
ax.set_xlim(0, 16); ax.set_ylim(0, 10); ax.axis("off")

def table(x, y, w, title, lines, fc=GRAY, ec=GRAY_E):
    h = 0.55 + 0.30 * len(lines) + 0.18
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=1.5))
    ax.add_patch(Rectangle((x, y + h - 0.55), w, 0.55, facecolor=ec, edgecolor=ec, linewidth=1.5))
    ax.text(x + 0.15, y + h - 0.28, title, color="white", fontsize=10.5, fontweight="bold", va="center")
    for i, line in enumerate(lines):
        ax.text(x + 0.15, y + h - 0.80 - i * 0.30, line, fontsize=8.0, color=INK, va="center")
    return h

table(0.35, 5.55, 4.4, "drivers", [
    "id  SERIAL  PK",
    "driver_reference  VARCHAR(100)  UNIQUE",
    "display_name  VARCHAR(100)",
    "vehicle_reference  VARCHAR(100)",
    "vehicle_type  VARCHAR(50)",
    "status  VARCHAR(20) = available",
    "current_trip_id  INTEGER",
    "created_at  TIMESTAMP",
], BLUE, BLUE_E)

table(5.60, 4.55, 4.50, "trips", [
    "id  SERIAL  PK",
    "trip_reference  VARCHAR(100)  UNIQUE",
    "rider_reference  VARCHAR(100)",
    "origin_zone / destination_zone",
    "tariff_code  VARCHAR(50)",
    "driver_id  INTEGER",
    "status  VARCHAR(20) = requested",
    "fare_status  VARCHAR(20) = not_requested",
    "actual_distance_m  INTEGER",
    "actual_duration_seconds  INTEGER",
    "created_at  TIMESTAMP",
], GREEN, GREEN_E)

table(11.45, 6.65, 4.3, "tariffs", [
    "id  SERIAL  PK",
    "code  VARCHAR(50)  UNIQUE",
    "base_fare_minor  INTEGER",
    "per_km_minor  INTEGER",
    "per_minute_minor  INTEGER",
    "minimum_fare_minor  INTEGER",
    "currency  VARCHAR(10) = RUB",
], ORANGE, ORANGE_E)

table(11.45, 3.75, 4.3, "fares", [
    "id  SERIAL  PK",
    "trip_id  INTEGER  UNIQUE",
    "distance_units  INTEGER",
    "duration_units  INTEGER",
    "amount_minor  INTEGER",
    "currency  VARCHAR(10)",
    "created_at  TIMESTAMP",
], ORANGE, ORANGE_E)

table(11.45, 0.55, 4.3, "events", [
    "id  SERIAL  PK",
    "event_id  VARCHAR(100)  UNIQUE",
    "event_type / trip_id",
    "tariff_code / actual_distance_m",
    "actual_duration_seconds",
    "completed_at / processed",
    "created_at  TIMESTAMP",
], ORANGE, ORANGE_E)

arrow(ax, (5.60, 7.55), (4.75, 7.55), "driver_id", color=GRAY_E, ls=(0, (4, 3)), fs=8.2,
      text_offset=(0, 0.22))
arrow(ax, (10.10, 7.60), (11.45, 7.60), "tariff_code", color=GRAY_E, ls=(0, (4, 3)), fs=7.6,
      text_offset=(0, 0.22))
arrow(ax, (10.10, 5.45), (11.45, 5.00), "trip_id\nUNIQUE", color=GRAY_E, ls=(0, (4, 3)),
      rad=-0.10, fs=7.4, text_offset=(0.10, 0.30))
arrow(ax, (10.10, 5.05), (11.45, 1.95), "trip_id", color=GRAY_E, ls=(0, (4, 3)),
      rad=-0.12, fs=7.6, text_offset=(0.42, -0.05))

ax.text(0.35, 0.18, "Одна БД main_db. Пунктир — логические ссылки по идентификаторам; "
                    "внешние ключи между таблицами разных сервисов не созданы.",
        fontsize=8.8, color=MUTED)
save(fig, "fig04_database.png")
