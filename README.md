# Project Work

Prototipo minimale per analizzare i dati operativi di una startup digitale di servizi su richiesta. Il progetto genera dati sintetici, costruisce un data warehouse SQLite a stella e mostra i KPI principali in una dashboard Streamlit.

## Requisiti

- Python 3.10 o superiore
- `pip`
- Su Windows, Python Launcher (`py`), incluso nell'installazione standard di Python

## Installazione e avvio

### macOS e Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt

python3 src/generate_data.py
python3 src/build_warehouse.py
python3 src/check_pipeline.py
streamlit run src/dashboard.py
```

### Windows (PowerShell)

Eseguire i comandi dalla cartella principale del progetto:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

python src\generate_data.py
python src\build_warehouse.py
python src\check_pipeline.py
python -m streamlit run src\dashboard.py
```

La dashboard sara' disponibile all'indirizzo mostrato nel terminale, normalmente
`http://localhost:8501`. Per interromperla premere `Ctrl+C`.

## Artefatti

```text
data/raw/                 CSV sintetici sorgenti
data/warehouse/           database SQLite analitico
sql/schema.sql            schema a stella e vista analitica
sql/kpi_queries.sql       query SQL dei KPI principali
src/generate_data.py      generatore dati sintetici
src/build_warehouse.py    ETL CSV -> SQLite
src/check_pipeline.py     controllo automatico della pipeline
src/dashboard.py          dashboard Streamlit con KPI, trend, donut chart e tabella completa
report/report.md          relazione tecnica
```

## Dataset

Il generatore usa un seed fisso (`42`) e produce:

- 400 clienti
- 320 fornitori
- 340 operatori
- 600 richieste

Le richieste simulano un semestre operativo con maggiore volume nei giorni feriali e nelle fasce mattina, pomeriggio e sera. Le richieste annullate hanno importo pari a zero e durata vuota.

## Data warehouse

Il modello e' organizzato a stella:

- `fact_richieste`: importo, durata, stato e chiavi dimensionali.
- `dim_cliente`: zona e data di iscrizione.
- `dim_fornitore`: nome, categoria di servizio e zona.
- `dim_operatore`: zona e tipo di attivita'.
- `dim_tempo`: data, anno, mese, settimana, giorno della settimana e weekend.

La vista `v_richieste_analisi` unisce fatto e dimensioni ed e' usata dalla dashboard. L'ETL normalizza zona, categoria e stato per tollerare piccole varianti nei CSV, ad esempio maiuscole, spazi, trattini e `in ritardo` / `in_ritardo`.

## KPI

- Richieste totali: `COUNT(*)`.
- Incassi totali: `SUM(importo)`.
- Tempo medio: media dei minuti di erogazione, annullate escluse.
- Clienti attivi: clienti con almeno una richiesta non annullata.
- Tasso di ritorno: clienti con almeno due richieste non annullate diviso clienti attivi.

La dashboard mette in primo piano l'andamento delle richieste nel tempo e usa grafici donut/barre per stato, categoria, zona e incassi.

## Controllo qualita'

`python3 src/check_pipeline.py` verifica:

- numero di record CSV nel range 300-600;
- chiavi sorgente valide tra richieste e anagrafiche;
- 600 righe nella fact table;
- foreign key SQLite valide;
- importi non negativi;
- assenza di parametri Streamlit deprecati nel dashboard;
- query KPI eseguibili e non vuote.