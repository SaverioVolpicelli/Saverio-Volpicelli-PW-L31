-- Richieste totali
SELECT COUNT(*) AS richieste_totali
FROM fact_richieste;

-- Incassi totali
SELECT ROUND(SUM(importo), 2) AS incassi_totali
FROM fact_richieste;

-- Tempo medio di erogazione, annullate escluse
SELECT ROUND(AVG(tempo_erogazione_min), 1) AS tempo_medio_minuti
FROM fact_richieste
WHERE is_annullata = 0;

-- Clienti attivi
SELECT COUNT(DISTINCT cliente_key) AS clienti_attivi
FROM fact_richieste
WHERE is_annullata = 0;

-- Tasso di ritorno
WITH clienti_non_annullati AS (
    SELECT cliente_key, COUNT(*) AS richieste_valide
    FROM fact_richieste
    WHERE is_annullata = 0
    GROUP BY cliente_key
)
SELECT ROUND(
    SUM(CASE WHEN richieste_valide >= 2 THEN 1 ELSE 0 END) * 1.0 / COUNT(*),
    4
) AS tasso_ritorno
FROM clienti_non_annullati;

-- Andamento richieste nel tempo
SELECT data, COUNT(*) AS richieste
FROM v_richieste_analisi
GROUP BY data
ORDER BY data;

-- Top 5 fornitori per incassi
SELECT nome_fornitore, ROUND(SUM(importo), 2) AS incassi
FROM v_richieste_analisi
GROUP BY nome_fornitore
ORDER BY incassi DESC
LIMIT 5;

-- Richieste per zona cliente
SELECT zona_cliente, COUNT(*) AS richieste
FROM v_richieste_analisi
GROUP BY zona_cliente
ORDER BY richieste DESC;

-- Richieste per categoria servizio
SELECT categoria_servizio, COUNT(*) AS richieste
FROM v_richieste_analisi
GROUP BY categoria_servizio
ORDER BY richieste DESC;
