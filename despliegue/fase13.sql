-- Ejecutar como propietario de la memoria. Repetible, conserva los ajustes.
CREATE SCHEMA IF NOT EXISTS control_tcg;
REVOKE ALL ON SCHEMA control_tcg FROM PUBLIC;
CREATE TABLE IF NOT EXISTS control_tcg.cuentas (
 id text PRIMARY KEY, nombre text NOT NULL,
 colaborador boolean NOT NULL DEFAULT false, suspendido boolean NOT NULL DEFAULT false,
 consentimiento timestamptz, alta timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS control_tcg.perfiles (
 rol text PRIMARY KEY CHECK(rol IN ('usuario','colaborador')),
 consultas integer NOT NULL CHECK(consultas>=0),
 imagenes integer NOT NULL CHECK(imagenes>=0),
 minuto integer NOT NULL CHECK(minuto>=0)
);
INSERT INTO control_tcg.perfiles VALUES ('usuario',10,3,3),('colaborador',50,15,8)
 ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS control_tcg.limites (
 unico boolean PRIMARY KEY CHECK(unico), diario bigint NOT NULL CHECK(diario>=0),
 mensual bigint NOT NULL CHECK(mensual>=0)
);
INSERT INTO control_tcg.limites VALUES(true,2000000,30000000) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS control_tcg.turnos (
 id uuid PRIMARY KEY, cuenta text NOT NULL REFERENCES control_tcg.cuentas,
 fecha timestamptz NOT NULL DEFAULT clock_timestamp(), imagenes integer NOT NULL CHECK(imagenes>=0),
 consulta boolean NOT NULL, juego text, ms integer
);
CREATE INDEX IF NOT EXISTS turnos_cuenta ON control_tcg.turnos(cuenta,fecha);
CREATE TABLE IF NOT EXISTS control_tcg.cargos (
 id uuid PRIMARY KEY, turno uuid NOT NULL REFERENCES control_tcg.turnos,
 fecha timestamptz NOT NULL DEFAULT clock_timestamp(), modelo text NOT NULL,
 micros bigint NOT NULL CHECK(micros>=0), tokens bigint, confirmado boolean DEFAULT false
);
CREATE INDEX IF NOT EXISTS cargos_fecha ON control_tcg.cargos(fecha);
CREATE INDEX IF NOT EXISTS cargos_turno ON control_tcg.cargos(turno);
