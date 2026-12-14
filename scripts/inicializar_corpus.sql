-- Ejecutar solo en una base PostgreSQL propia, con la extensión pgvector disponible.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documentos_rag (
    id bigserial PRIMARY KEY,
    juego text NOT NULL,
    documento_id text NOT NULL,
    nombre_documento text NOT NULL,
    contenido text NOT NULL,
    numero_chunk integer NOT NULL,
    pagina_inicio integer,
    pagina_fin integer,
    seccion text,
    numero_regla text,
    metadatos jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(768) NOT NULL,
    fecha_insercion timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS documentos_rag_juego_idx ON documentos_rag (juego);
