-- Fase 3. Esquema aditivo en la misma transacción que la carga.
CREATE TABLE IF NOT EXISTS public.swu_carta (
    carta_id uuid PRIMARY KEY,
    clave_juego text NOT NULL UNIQUE,
    codigo_ref text NOT NULL UNIQUE,
    tipo text NOT NULL, tipo_secundario text, arena text,
    coste integer CHECK (coste >= 0), fuerza integer, vida integer,
    fuerza_mejora integer, vida_mejora integer,
    rasgos text[] NOT NULL, palabras_clave text[] NOT NULL,
    unica boolean NOT NULL, doble_cara boolean NOT NULL,
    fuente text NOT NULL, consultado date NOT NULL,
    revision integer NOT NULL DEFAULT 1 CHECK (revision > 0)
);
CREATE TABLE IF NOT EXISTS public.swu_texto (
    carta_id uuid NOT NULL REFERENCES public.swu_carta,
    idioma text NOT NULL CHECK (idioma IN ('en','es')),
    nombre text NOT NULL CHECK (btrim(nombre) <> ''), subtitulo text,
    nombre_clave text NOT NULL, subtitulo_clave text NOT NULL,
    anverso text, reverso text, despliegue text, accion_epica text,
    correcciones jsonb NOT NULL CHECK (jsonb_typeof(correcciones) = 'object'),
    fuente text NOT NULL, revision integer NOT NULL CHECK (revision > 0),
    PRIMARY KEY (carta_id, idioma)
);
-- Migración también para el piloto ya cargado en la fase 3.
ALTER TABLE public.swu_texto
    ADD COLUMN IF NOT EXISTS imagen_anverso_url text,
    ADD COLUMN IF NOT EXISTS imagen_reverso_url text;
CREATE TABLE IF NOT EXISTS public.swu_aspecto (
    carta_id uuid NOT NULL REFERENCES public.swu_carta,
    aspecto text NOT NULL, cantidad integer NOT NULL CHECK (cantidad > 0),
    PRIMARY KEY (carta_id, aspecto)
);
CREATE TABLE IF NOT EXISTS public.swu_nota (
    nota_id uuid PRIMARY KEY,
    carta_id uuid NOT NULL REFERENCES public.swu_carta,
    categoria text NOT NULL CHECK (categoria IN ('errata','aclaracion')),
    zona text, texto_en text NOT NULL CHECK (btrim(texto_en) <> ''), texto_es text,
    fuente text NOT NULL, publicada date, vigente_desde date, vigente_hasta date,
    verificacion text NOT NULL CHECK (verificacion IN ('importada','contrastada','oficial')),
    UNIQUE (carta_id,texto_en),
    CHECK (vigente_hasta >= vigente_desde)
);
CREATE INDEX IF NOT EXISTS swu_nombre_idx ON public.swu_texto(nombre_clave, subtitulo_clave);
CREATE INDEX IF NOT EXISTS swu_tipo_idx ON public.swu_carta(tipo, coste);
CREATE INDEX IF NOT EXISTS swu_aspecto_idx ON public.swu_aspecto(aspecto, cantidad);
CREATE INDEX IF NOT EXISTS swu_nota_idx ON public.swu_nota(carta_id, vigente_hasta);
-- Códigos estándar de reimpresiones de nuevas colecciones.
CREATE TABLE IF NOT EXISTS public.swu_referencia (
    codigo text PRIMARY KEY, carta_id uuid NOT NULL REFERENCES public.swu_carta
);
