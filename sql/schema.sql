PRAGMA foreign_keys = ON;

CREATE TABLE dim_cliente (
    cliente_key INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id_sorgente TEXT NOT NULL UNIQUE,
    zona TEXT NOT NULL,
    data_iscrizione TEXT NOT NULL
);

CREATE TABLE dim_fornitore (
    fornitore_key INTEGER PRIMARY KEY AUTOINCREMENT,
    fornitore_id_sorgente TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    categoria_servizio TEXT NOT NULL,
    zona TEXT NOT NULL
);

CREATE TABLE dim_operatore (
    operatore_key INTEGER PRIMARY KEY AUTOINCREMENT,
    operatore_id_sorgente TEXT NOT NULL UNIQUE,
    zona TEXT NOT NULL,
    tipo_attivita TEXT NOT NULL
);

CREATE TABLE dim_tempo (
    tempo_key INTEGER PRIMARY KEY,
    data TEXT NOT NULL UNIQUE,
    anno INTEGER NOT NULL,
    mese INTEGER NOT NULL,
    settimana INTEGER NOT NULL,
    giorno_settimana INTEGER NOT NULL,
    nome_giorno TEXT NOT NULL,
    is_weekend INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE fact_richieste (
    richiesta_key INTEGER PRIMARY KEY AUTOINCREMENT,
    richiesta_id TEXT NOT NULL UNIQUE,
    cliente_key INTEGER NOT NULL,
    fornitore_key INTEGER NOT NULL,
    operatore_key INTEGER NOT NULL,
    tempo_key INTEGER NOT NULL,
    timestamp_richiesta TEXT NOT NULL,
    ora INTEGER NOT NULL CHECK (ora BETWEEN 0 AND 23),
    fascia_oraria TEXT NOT NULL,
    importo REAL NOT NULL CHECK (importo >= 0),
    tempo_erogazione_min INTEGER,
    stato TEXT NOT NULL CHECK (stato IN ('completata', 'in_ritardo', 'annullata')),
    is_completata INTEGER NOT NULL CHECK (is_completata IN (0, 1)),
    is_annullata INTEGER NOT NULL CHECK (is_annullata IN (0, 1)),
    FOREIGN KEY (cliente_key) REFERENCES dim_cliente(cliente_key),
    FOREIGN KEY (fornitore_key) REFERENCES dim_fornitore(fornitore_key),
    FOREIGN KEY (operatore_key) REFERENCES dim_operatore(operatore_key),
    FOREIGN KEY (tempo_key) REFERENCES dim_tempo(tempo_key)
);

CREATE INDEX idx_fact_cliente ON fact_richieste(cliente_key);
CREATE INDEX idx_fact_fornitore ON fact_richieste(fornitore_key);
CREATE INDEX idx_fact_operatore ON fact_richieste(operatore_key);
CREATE INDEX idx_fact_tempo ON fact_richieste(tempo_key);
CREATE INDEX idx_fact_stato ON fact_richieste(stato);
CREATE INDEX idx_cliente_zona ON dim_cliente(zona);
CREATE INDEX idx_fornitore_categoria ON dim_fornitore(categoria_servizio);

CREATE VIEW v_richieste_analisi AS
SELECT
    f.richiesta_id,
    t.data,
    t.anno,
    t.mese,
    t.settimana,
    t.giorno_settimana,
    t.nome_giorno,
    t.is_weekend,
    f.timestamp_richiesta,
    f.ora,
    f.fascia_oraria,
    c.cliente_id_sorgente AS cliente_id,
    c.zona AS zona_cliente,
    p.fornitore_id_sorgente AS fornitore_id,
    p.nome AS nome_fornitore,
    p.categoria_servizio,
    p.zona AS zona_fornitore,
    o.operatore_id_sorgente AS operatore_id,
    o.zona AS zona_operatore,
    o.tipo_attivita,
    f.importo,
    f.tempo_erogazione_min,
    f.stato,
    f.is_completata,
    f.is_annullata
FROM fact_richieste f
JOIN dim_tempo t ON t.tempo_key = f.tempo_key
JOIN dim_cliente c ON c.cliente_key = f.cliente_key
JOIN dim_fornitore p ON p.fornitore_key = f.fornitore_key
JOIN dim_operatore o ON o.operatore_key = f.operatore_key;
