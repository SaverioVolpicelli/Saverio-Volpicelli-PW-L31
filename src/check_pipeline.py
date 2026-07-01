from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from build_warehouse import normalize_category, normalize_state, normalize_zona


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse" / "on_demand_dw.sqlite"
KPI_SQL = ROOT / "sql" / "kpi_queries.sql"
DASHBOARD_PATH = ROOT / "src" / "dashboard.py"
ITALIAN_WEEKDAYS = {"Lunedi", "Martedi", "Mercoledi", "Giovedi", "Venerdi", "Sabato", "Domenica"}

CSV_COLUMNS = {
    "clienti.csv": {"cliente_id", "zona", "data_iscrizione"},
    "fornitori.csv": {"fornitore_id", "nome", "categoria_servizio", "zona"},
    "operatori.csv": {"operatore_id", "zona", "tipo_attivita"},
    "richieste.csv": {
        "richiesta_id",
        "cliente_id",
        "fornitore_id",
        "operatore_id",
        "timestamp_richiesta",
        "importo",
        "tempo_erogazione_min",
        "stato",
    },
}


def read_csv(name: str) -> list[dict[str, str]]:
    path = RAW_DIR / name
    assert path.exists(), f"Missing {path}"
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert set(rows[0]) == CSV_COLUMNS[name], f"Unexpected columns in {name}"
    assert 300 <= len(rows) <= 600, f"{name} has {len(rows)} rows"
    return rows


def split_sql_statements(sql: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    for line in sql.splitlines():
        line = line.strip()
        if not line or line.startswith("--"):
            continue
        current.append(line)
        if line.endswith(";"):
            statements.append(" ".join(current).rstrip(";"))
            current = []
    return statements


def check_transform_helpers() -> None:
    assert normalize_state(" Completata ") == "completata"
    assert normalize_state("in ritardo") == "in_ritardo"
    assert normalize_zona("nord ovest") == "Nord-Ovest"
    assert normalize_category("assistenza informatica") == "Assistenza informatica"


def check_dashboard_source() -> None:
    source = DASHBOARD_PATH.read_text(encoding="utf-8")
    assert "use_container_width" not in source


def main() -> None:
    check_transform_helpers()
    check_dashboard_source()

    clienti = read_csv("clienti.csv")
    fornitori = read_csv("fornitori.csv")
    operatori = read_csv("operatori.csv")
    richieste = read_csv("richieste.csv")

    clienti_ids = {row["cliente_id"] for row in clienti}
    fornitori_ids = {row["fornitore_id"] for row in fornitori}
    operatori_ids = {row["operatore_id"] for row in operatori}

    for row in richieste:
        assert row["cliente_id"] in clienti_ids
        assert row["fornitore_id"] in fornitori_ids
        assert row["operatore_id"] in operatori_ids
        assert float(row["importo"]) >= 0
        if row["stato"] == "annullata":
            assert float(row["importo"]) == 0
            assert row["tempo_erogazione_min"] == ""

    assert DB_PATH.exists(), f"Missing {DB_PATH}"
    assert KPI_SQL.exists(), f"Missing {KPI_SQL}"

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        fact_count = conn.execute("SELECT COUNT(*) FROM fact_richieste").fetchone()[0]
        assert fact_count == 600, f"fact_richieste has {fact_count} rows"

        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        assert not fk_errors, fk_errors

        weekdays = {row[0] for row in conn.execute("SELECT DISTINCT nome_giorno FROM dim_tempo")}
        assert weekdays <= ITALIAN_WEEKDAYS, weekdays

        bad_amounts = conn.execute(
            "SELECT COUNT(*) FROM fact_richieste WHERE importo < 0"
        ).fetchone()[0]
        assert bad_amounts == 0

        bad_cancelled = conn.execute(
            """
            SELECT COUNT(*)
            FROM fact_richieste
            WHERE stato = 'annullata'
              AND (importo <> 0 OR tempo_erogazione_min IS NOT NULL)
            """
        ).fetchone()[0]
        assert bad_cancelled == 0

        active_customers = conn.execute(
            """
            SELECT COUNT(DISTINCT cliente_key)
            FROM fact_richieste
            WHERE is_annullata = 0
            """
        ).fetchone()[0]
        returning_customers = conn.execute(
            """
            SELECT COUNT(*)
            FROM (
                SELECT cliente_key
                FROM fact_richieste
                WHERE is_annullata = 0
                GROUP BY cliente_key
                HAVING COUNT(*) >= 2
            )
            """
        ).fetchone()[0]
        return_rate = returning_customers / active_customers
        assert 0 <= return_rate <= 1

        for statement in split_sql_statements(KPI_SQL.read_text(encoding="utf-8")):
            rows = conn.execute(statement).fetchall()
            assert rows, f"KPI query returned no rows: {statement[:80]}"

    print("Pipeline check passed")


if __name__ == "__main__":
    main()
