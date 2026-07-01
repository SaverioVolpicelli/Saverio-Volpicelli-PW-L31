from __future__ import annotations

import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SEED = 42

ZONES = ["Nord-Ovest", "Nord-Est", "Centro", "Sud", "Isole"]
ZONE_WEIGHTS = [0.28, 0.22, 0.24, 0.18, 0.08]

CATEGORIES = [
    "Pulizie",
    "Manutenzione",
    "Assistenza informatica",
    "Tutoring",
    "Benessere",
    "Logistica",
]
CATEGORY_WEIGHTS = [0.24, 0.20, 0.16, 0.13, 0.12, 0.15]

ACTIVITIES = [
    "Intervento operativo",
    "Assistenza cliente",
    "Coordinamento",
    "Controllo qualita",
]

AMOUNT_BASE = {
    "Pulizie": 45,
    "Manutenzione": 78,
    "Assistenza informatica": 62,
    "Tutoring": 38,
    "Benessere": 55,
    "Logistica": 34,
}

DURATION_BASE = {
    "Pulizie": 75,
    "Manutenzione": 110,
    "Assistenza informatica": 65,
    "Tutoring": 60,
    "Benessere": 55,
    "Logistica": 40,
}


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def weighted_date(start: date, end: date) -> date:
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    weights = []
    for day in days:
        month_index = (day.year - start.year) * 12 + day.month - start.month
        trend = 1 + month_index * 0.10
        weekday = day.weekday()
        weekday_weight = 1.35 if weekday < 5 else 0.65
        if weekday == 4:
            weekday_weight += 0.20
        weights.append(trend * weekday_weight)
    return random.choices(days, weights=weights, k=1)[0]


def weighted_hour() -> int:
    hours = list(range(24))
    weights = []
    for hour in hours:
        if 8 <= hour <= 11:
            weights.append(0.35)
        elif 15 <= hour <= 18:
            weights.append(0.32)
        elif 19 <= hour <= 21:
            weights.append(0.24)
        elif 12 <= hour <= 14:
            weights.append(0.12)
        elif hour == 7:
            weights.append(0.08)
        elif 22 <= hour <= 23:
            weights.append(0.07)
        else:
            weights.append(0.02)
    return random.choices(hours, weights=weights, k=1)[0]


def generate_clienti() -> list[dict[str, object]]:
    start = date(2024, 7, 1)
    end = date(2025, 6, 30)
    return [
        {
            "cliente_id": f"C{i:03d}",
            "zona": random.choices(ZONES, weights=ZONE_WEIGHTS, k=1)[0],
            "data_iscrizione": (start + timedelta(days=random.randint(0, (end - start).days))).isoformat(),
        }
        for i in range(1, 401)
    ]


def generate_fornitori() -> list[dict[str, object]]:
    rows = []
    for i in range(1, 321):
        categoria = random.choices(CATEGORIES, weights=CATEGORY_WEIGHTS, k=1)[0]
        rows.append(
            {
                "fornitore_id": f"F{i:03d}",
                "nome": f"Partner {categoria} {i:03d}",
                "categoria_servizio": categoria,
                "zona": random.choices(ZONES, weights=ZONE_WEIGHTS, k=1)[0],
            }
        )
    return rows


def generate_operatori() -> list[dict[str, object]]:
    return [
        {
            "operatore_id": f"O{i:03d}",
            "zona": random.choices(ZONES, weights=ZONE_WEIGHTS, k=1)[0],
            "tipo_attivita": random.choices(ACTIVITIES, weights=[0.50, 0.25, 0.15, 0.10], k=1)[0],
        }
        for i in range(1, 341)
    ]


def choose_by_zone(rows: list[dict[str, object]], zone: str) -> dict[str, object]:
    same_zone = [row for row in rows if row["zona"] == zone]
    return random.choice(same_zone or rows)


def generate_richieste(
    clienti: list[dict[str, object]],
    fornitori: list[dict[str, object]],
    operatori: list[dict[str, object]],
) -> list[dict[str, object]]:
    start = date(2025, 1, 1)
    end = date(2025, 6, 30)
    loyal_customers = random.sample(clienti, 90)
    rows = []

    for i in range(1, 601):
        cliente = random.choice(loyal_customers) if random.random() < 0.45 else random.choice(clienti)
        zona = str(cliente["zona"])
        categoria = random.choices(CATEGORIES, weights=CATEGORY_WEIGHTS, k=1)[0]
        fornitori_categoria = [row for row in fornitori if row["categoria_servizio"] == categoria]
        fornitore = choose_by_zone(fornitori_categoria, zona)
        operatore = choose_by_zone(operatori, zona)

        request_date = weighted_date(start, end)
        request_time = time(
            hour=weighted_hour(),
            minute=random.choice([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]),
        )
        timestamp = datetime.combine(request_date, request_time)

        stato = random.choices(
            ["completata", "in_ritardo", "annullata"],
            weights=[0.82, 0.08, 0.10],
            k=1,
        )[0]

        if stato == "annullata":
            importo = "0.00"
            durata = ""
        else:
            base_amount = AMOUNT_BASE[categoria]
            base_duration = DURATION_BASE[categoria]
            importo = f"{max(12, random.gauss(base_amount, base_amount * 0.18)):.2f}"
            duration = max(15, int(random.gauss(base_duration, base_duration * 0.25)))
            if stato == "in_ritardo":
                duration += random.randint(45, 120)
            durata = str(duration)

        rows.append(
            {
                "richiesta_id": f"R{i:04d}",
                "cliente_id": cliente["cliente_id"],
                "fornitore_id": fornitore["fornitore_id"],
                "operatore_id": operatore["operatore_id"],
                "timestamp_richiesta": timestamp.isoformat(sep=" "),
                "importo": importo,
                "tempo_erogazione_min": durata,
                "stato": stato,
            }
        )

    return rows


def main() -> None:
    random.seed(SEED)
    clienti = generate_clienti()
    fornitori = generate_fornitori()
    operatori = generate_operatori()
    richieste = generate_richieste(clienti, fornitori, operatori)

    write_csv(RAW_DIR / "clienti.csv", clienti, ["cliente_id", "zona", "data_iscrizione"])
    write_csv(RAW_DIR / "fornitori.csv", fornitori, ["fornitore_id", "nome", "categoria_servizio", "zona"])
    write_csv(RAW_DIR / "operatori.csv", operatori, ["operatore_id", "zona", "tipo_attivita"])
    write_csv(
        RAW_DIR / "richieste.csv",
        richieste,
        [
            "richiesta_id",
            "cliente_id",
            "fornitore_id",
            "operatore_id",
            "timestamp_richiesta",
            "importo",
            "tempo_erogazione_min",
            "stato",
        ],
    )

    print("Generated CSV files in data/raw")


if __name__ == "__main__":
    main()
