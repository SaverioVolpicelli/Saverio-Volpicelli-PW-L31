from __future__ import annotations

import csv
import sqlite3
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse" / "on_demand_dw.sqlite"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"

EXPECTED_COLUMNS = {
    "clienti.csv": ["cliente_id", "zona", "data_iscrizione"],
    "fornitori.csv": ["fornitore_id", "nome", "categoria_servizio", "zona"],
    "operatori.csv": ["operatore_id", "zona", "tipo_attivita"],
    "richieste.csv": [
        "richiesta_id",
        "cliente_id",
        "fornitore_id",
        "operatore_id",
        "timestamp_richiesta",
        "importo",
        "tempo_erogazione_min",
        "stato",
    ],
}

VALID_STATES = {"completata", "in_ritardo", "annullata"}
ZONES = {
    "nord ovest": "Nord-Ovest",
    "nord est": "Nord-Est",
    "centro": "Centro",
    "sud": "Sud",
    "isole": "Isole",
}
CATEGORIES = {
    "pulizie": "Pulizie",
    "manutenzione": "Manutenzione",
    "assistenza informatica": "Assistenza informatica",
    "tutoring": "Tutoring",
    "benessere": "Benessere",
    "logistica": "Logistica",
}
STATES = {
    "completata": "completata",
    "in ritardo": "in_ritardo",
    "in_ritardo": "in_ritardo",
    "annullata": "annullata",
}
ITALIAN_WEEKDAYS = {
    1: "Lunedi",
    2: "Martedi",
    3: "Mercoledi",
    4: "Giovedi",
    5: "Venerdi",
    6: "Sabato",
    7: "Domenica",
}


def clean_key(value: str) -> str:
    return " ".join(value.strip().lower().replace("-", " ").replace("_", " ").split())


def normalize_zona(value: str) -> str:
    key = clean_key(value)
    if key not in ZONES:
        raise ValueError(f"Invalid zona {value!r}")
    return ZONES[key]


def normalize_category(value: str) -> str:
    key = clean_key(value)
    if key not in CATEGORIES:
        raise ValueError(f"Invalid categoria_servizio {value!r}")
    return CATEGORIES[key]


def normalize_state(value: str) -> str:
    key = clean_key(value)
    if key not in STATES:
        raise ValueError(f"Invalid stato {value!r}")
    return STATES[key]


def read_csv(name: str) -> list[dict[str, str]]:
    path = RAW_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Run src/generate_data.py first.")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != EXPECTED_COLUMNS[name]:
            raise ValueError(f"{name}: expected columns {EXPECTED_COLUMNS[name]}, got {reader.fieldnames}")
        rows = [{key: value.strip() for key, value in row.items()} for row in reader]
    for row in rows:
        if "zona" in row:
            row["zona"] = normalize_zona(row["zona"])
        if "categoria_servizio" in row:
            row["categoria_servizio"] = normalize_category(row["categoria_servizio"])
        if "stato" in row:
            row["stato"] = normalize_state(row["stato"])
    return rows


def tempo_key(value: datetime) -> int:
    return int(value.strftime("%Y%m%d"))


def fascia_oraria(hour: int) -> str:
    if 8 <= hour <= 12:
        return "Mattina"
    if 13 <= hour <= 18:
        return "Pomeriggio"
    if 19 <= hour <= 22:
        return "Sera"
    return "Notte"


def load_dimensions(conn: sqlite3.Connection, table: str, rows: list[tuple[object, ...]]) -> None:
    placeholders = ",".join("?" for _ in rows[0])
    conn.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)


def build_maps(conn: sqlite3.Connection) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    cliente_map = dict(conn.execute("SELECT cliente_id_sorgente, cliente_key FROM dim_cliente"))
    fornitore_map = dict(conn.execute("SELECT fornitore_id_sorgente, fornitore_key FROM dim_fornitore"))
    operatore_map = dict(conn.execute("SELECT operatore_id_sorgente, operatore_key FROM dim_operatore"))
    return cliente_map, fornitore_map, operatore_map


def validate_request(
    row: dict[str, str],
    cliente_ids: set[str],
    fornitore_ids: set[str],
    operatore_ids: set[str],
) -> tuple[datetime, float, int | None]:
    if row["cliente_id"] not in cliente_ids:
        raise ValueError(f"Unknown cliente_id {row['cliente_id']}")
    if row["fornitore_id"] not in fornitore_ids:
        raise ValueError(f"Unknown fornitore_id {row['fornitore_id']}")
    if row["operatore_id"] not in operatore_ids:
        raise ValueError(f"Unknown operatore_id {row['operatore_id']}")
    if row["stato"] not in VALID_STATES:
        raise ValueError(f"Invalid stato {row['stato']}")

    timestamp = datetime.fromisoformat(row["timestamp_richiesta"])
    amount = float(row["importo"])
    if amount < 0:
        raise ValueError(f"Negative importo in {row['richiesta_id']}")

    duration = int(row["tempo_erogazione_min"]) if row["tempo_erogazione_min"] else None
    if row["stato"] == "annullata" and (amount != 0 or duration is not None):
        raise ValueError(f"Cancelled request must have zero amount and no duration: {row['richiesta_id']}")
    return timestamp, amount, duration


def main() -> None:
    clienti = read_csv("clienti.csv")
    fornitori = read_csv("fornitori.csv")
    operatori = read_csv("operatori.csv")
    richieste = read_csv("richieste.csv")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

        with conn:
            load_dimensions(
                conn,
                "dim_cliente (cliente_id_sorgente, zona, data_iscrizione)",
                [(row["cliente_id"], row["zona"], row["data_iscrizione"]) for row in clienti],
            )
            load_dimensions(
                conn,
                "dim_fornitore (fornitore_id_sorgente, nome, categoria_servizio, zona)",
                [
                    (row["fornitore_id"], row["nome"], row["categoria_servizio"], row["zona"])
                    for row in fornitori
                ],
            )
            load_dimensions(
                conn,
                "dim_operatore (operatore_id_sorgente, zona, tipo_attivita)",
                [(row["operatore_id"], row["zona"], row["tipo_attivita"]) for row in operatori],
            )

            cliente_map, fornitore_map, operatore_map = build_maps(conn)
            cliente_ids = set(cliente_map)
            fornitore_ids = set(fornitore_map)
            operatore_ids = set(operatore_map)

            parsed_requests = []
            dates: dict[int, datetime] = {}
            for row in richieste:
                timestamp, amount, duration = validate_request(row, cliente_ids, fornitore_ids, operatore_ids)
                dates[tempo_key(timestamp)] = timestamp
                parsed_requests.append((row, timestamp, amount, duration))

            conn.executemany(
                """
                INSERT INTO dim_tempo (
                    tempo_key, data, anno, mese, settimana,
                    giorno_settimana, nome_giorno, is_weekend
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        key,
                        value.date().isoformat(),
                        value.year,
                        value.month,
                        value.isocalendar().week,
                        value.isoweekday(),
                        ITALIAN_WEEKDAYS[value.isoweekday()],
                        1 if value.weekday() >= 5 else 0,
                    )
                    for key, value in sorted(dates.items())
                ],
            )

            conn.executemany(
                """
                INSERT INTO fact_richieste (
                    richiesta_id, cliente_key, fornitore_key, operatore_key, tempo_key,
                    timestamp_richiesta, ora, fascia_oraria, importo, tempo_erogazione_min,
                    stato, is_completata, is_annullata
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row["richiesta_id"],
                        cliente_map[row["cliente_id"]],
                        fornitore_map[row["fornitore_id"]],
                        operatore_map[row["operatore_id"]],
                        tempo_key(timestamp),
                        timestamp.isoformat(sep=" "),
                        timestamp.hour,
                        fascia_oraria(timestamp.hour),
                        amount,
                        duration,
                        row["stato"],
                        1 if row["stato"] == "completata" else 0,
                        1 if row["stato"] == "annullata" else 0,
                    )
                    for row, timestamp, amount, duration in parsed_requests
                ],
            )

    print(f"Built warehouse at {DB_PATH}")


if __name__ == "__main__":
    main()
