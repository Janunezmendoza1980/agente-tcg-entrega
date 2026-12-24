-- Fase 11.3. Creación única, por el propietario y dentro de una transacción.
CREATE SCHEMA rag_v2;
REVOKE ALL ON SCHEMA rag_v2 FROM PUBLIC;
CREATE TABLE rag_v2.documentos (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 juego text NOT NULL, familia text NOT NULL, idioma text NOT NULL, ambito text NOT NULL,
 tipo text NOT NULL CHECK(tipo IN ('reglamento','guia','faq','errata','torneo','suplemento','glosario')),
 nombre text NOT NULL, version text, fuente text NOT NULL,
 sha256_archivo text NOT NULL CHECK(sha256_archivo ~ '^[0-9a-f]{64}$'),
 perfil_ingesta text NOT NULL,
 sha256_contenido text NOT NULL CHECK(sha256_contenido ~ '^[0-9a-f]{64}$'),
 sha256_paquete text NOT NULL CHECK(sha256_paquete ~ '^[0-9a-f]{64}$'),
 modelo_embedding text NOT NULL, dimensiones integer NOT NULL CHECK(dimensiones=768),
 vigente_desde date, vigente_hasta date,
 estado text NOT NULL DEFAULT 'preparacion'
  CHECK(estado IN ('preparacion','verificado','publicado','retirado','rechazado')),
 creado_en timestamptz NOT NULL DEFAULT now(), publicado_en timestamptz, retirado_en timestamptz,
 metadatos jsonb NOT NULL CHECK(jsonb_typeof(metadatos)='object'),
 transiciones jsonb NOT NULL DEFAULT '[]',
 CHECK(vigente_desde IS NULL OR vigente_hasta IS NULL OR vigente_desde<vigente_hasta),
 UNIQUE(juego,familia,idioma,ambito,sha256_paquete)
);
CREATE UNIQUE INDEX una_edicion ON rag_v2.documentos(juego,familia,idioma,ambito) WHERE estado='publicado';
CREATE INDEX por_juego ON rag_v2.documentos(juego,estado);
CREATE TABLE rag_v2.fragmentos (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 documento_id uuid NOT NULL REFERENCES rag_v2.documentos ON DELETE RESTRICT,
 clave text NOT NULL, orden integer NOT NULL CHECK(orden>0), padre_id uuid,
 tipo text NOT NULL CHECK(tipo IN ('seccion','regla','definicion','paso','excepcion','ejemplo','pregunta','respuesta','correccion','figura','indice','historial','credito')),
 titulo text, referencia text,
 uso text NOT NULL CHECK(uso IN ('estructura','evidencia','apoyo','excluido')),
 contenido_original text, contenido_normalizado text,
 pagina_inicio integer CHECK(pagina_inicio>0), pagina_fin integer CHECK(pagina_fin>=pagina_inicio),
 localizadores jsonb NOT NULL CHECK(jsonb_array_length(localizadores)>0),
 metodo_extraccion text NOT NULL CHECK(metodo_extraccion IN ('texto','ocr','visual','mixto')),
 estado_revision text NOT NULL CHECK(estado_revision IN ('pendiente','automatico','humano','rechazado')),
 embedding vector(768), lexico tsvector, metadatos jsonb NOT NULL DEFAULT '{}',
 CHECK(uso NOT IN ('evidencia','apoyo') OR
  (coalesce(length(trim(contenido_original)),0)>0 AND coalesce(length(trim(contenido_normalizado)),0)>0)),
 CHECK(tipo<>'ejemplo' OR uso IN ('apoyo','excluido')),
 CHECK(tipo NOT IN ('indice','historial','credito') OR uso='excluido'),
 UNIQUE(documento_id,id), UNIQUE(documento_id,clave), UNIQUE(documento_id,orden),
 FOREIGN KEY(documento_id,padre_id) REFERENCES rag_v2.fragmentos(documento_id,id) ON DELETE RESTRICT
);
CREATE INDEX por_referencia ON rag_v2.fragmentos(documento_id,referencia);
CREATE INDEX por_padre ON rag_v2.fragmentos(documento_id,padre_id,orden);
CREATE INDEX texto ON rag_v2.fragmentos USING gin(lexico);
CREATE TABLE rag_v2.relaciones (
 origen_id uuid NOT NULL REFERENCES rag_v2.fragmentos ON DELETE RESTRICT,
 destino_id uuid NOT NULL REFERENCES rag_v2.fragmentos ON DELETE RESTRICT,
 tipo text NOT NULL CHECK(tipo IN ('referencia','excepcion','ejemplo','aclaracion','correccion','sustituye')),
 origen_relacion text NOT NULL CHECK(origen_relacion IN ('explicita','editorial','inferida')),
 estado_revision text NOT NULL CHECK(estado_revision IN ('pendiente','automatico','humano','rechazado')),
 metadatos jsonb NOT NULL DEFAULT '{}',
 PRIMARY KEY(origen_id,destino_id,tipo),
 CHECK(origen_id<>destino_id),
 CHECK(tipo NOT IN ('correccion','sustituye') OR
  (origen_relacion<>'inferida' AND metadatos ? 'ancla_origen'))
);
CREATE INDEX inversas ON rag_v2.relaciones(destino_id,tipo);

CREATE FUNCTION rag_v2.proteger() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE doc uuid;
BEGIN
 IF TG_OP='UPDATE' AND NEW.id IS DISTINCT FROM OLD.id THEN RAISE EXCEPTION 'Identidad inmutable'; END IF;
 IF TG_OP='UPDATE' AND NEW.documento_id<>OLD.documento_id THEN RAISE EXCEPTION 'Revisión inmutable'; END IF;
 doc:=CASE WHEN TG_OP='DELETE' THEN OLD.documento_id ELSE NEW.documento_id END;
 IF (SELECT estado FROM rag_v2.documentos WHERE id=doc FOR SHARE)<>'preparacion'
 THEN RAISE EXCEPTION 'Revisión cerrada'; END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 IF NEW.padre_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM rag_v2.fragmentos
 WHERE id=NEW.padre_id AND documento_id=doc AND orden<NEW.orden) THEN RAISE EXCEPTION 'Padre inválido'; END IF;
 IF TG_OP='UPDATE' AND NEW.orden<>OLD.orden THEN RAISE EXCEPTION 'Orden inmutable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER integridad BEFORE INSERT OR UPDATE OR DELETE ON rag_v2.fragmentos
 FOR EACH ROW EXECUTE FUNCTION rag_v2.proteger();
CREATE FUNCTION rag_v2.enlace() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE j text; e text;
BEGIN
 IF TG_OP='UPDATE' THEN RAISE EXCEPTION 'Enlace inmutable'; END IF;
 SELECT d.juego,d.estado INTO j,e FROM rag_v2.fragmentos f JOIN rag_v2.documentos d ON d.id=f.documento_id
 WHERE f.id=CASE WHEN TG_OP='DELETE' THEN OLD.origen_id ELSE NEW.origen_id END FOR SHARE OF d;
 IF e<>'preparacion' THEN RAISE EXCEPTION 'Revisión cerrada'; END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 IF NOT EXISTS(SELECT 1 FROM rag_v2.fragmentos f JOIN rag_v2.documentos d ON d.id=f.documento_id
 WHERE f.id=NEW.destino_id AND d.juego=j) THEN RAISE EXCEPTION 'Destino inválido'; END IF;
 IF NEW.tipo='sustituye' AND EXISTS(WITH RECURSIVE ruta(id) AS (SELECT NEW.destino_id UNION
 SELECT r.destino_id FROM ruta JOIN rag_v2.relaciones r ON r.origen_id=ruta.id WHERE r.tipo='sustituye')
 SELECT 1 FROM ruta WHERE id=NEW.origen_id) THEN RAISE EXCEPTION 'Ciclo'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER enlace BEFORE INSERT OR UPDATE OR DELETE ON rag_v2.relaciones
 FOR EACH ROW EXECUTE FUNCTION rag_v2.enlace();
CREATE FUNCTION rag_v2.control() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF TG_OP='INSERT' THEN
  IF NEW.estado<>'preparacion' THEN RAISE EXCEPTION 'Estado inicial inválido'; END IF;
  RETURN NEW;
 END IF;
 IF (to_jsonb(OLD)-ARRAY['estado','publicado_en','retirado_en','transiciones']) IS DISTINCT FROM
    (to_jsonb(NEW)-ARRAY['estado','publicado_en','retirado_en','transiciones'])
 THEN RAISE EXCEPTION 'Datos editoriales inmutables'; END IF;
 IF NOT ((OLD.estado='preparacion' AND NEW.estado IN ('verificado','rechazado')) OR
   (OLD.estado='verificado' AND NEW.estado IN ('publicado','rechazado')) OR
   (OLD.estado='publicado' AND NEW.estado='retirado') OR
   (OLD.estado='retirado' AND NEW.estado='publicado')) THEN RAISE EXCEPTION 'Transición inválida'; END IF;
 IF NEW.estado='verificado' THEN
  IF NOT EXISTS(SELECT 1 FROM rag_v2.fragmentos WHERE documento_id=NEW.id AND uso='evidencia')
  OR EXISTS(SELECT 1 FROM rag_v2.fragmentos WHERE documento_id=NEW.id AND uso IN ('evidencia','apoyo')
   AND (embedding IS NULL OR lexico IS NULL OR estado_revision NOT IN ('humano','automatico')
   OR ((metodo_extraccion IN ('ocr','visual','mixto') OR metadatos @> '{"requiere_revision_visual":true}') AND estado_revision<>'humano')))
  OR EXISTS(SELECT 1 FROM rag_v2.relaciones r JOIN rag_v2.fragmentos f ON f.id=r.origen_id
   WHERE f.documento_id=NEW.id AND r.estado_revision NOT IN ('humano','automatico'))
  THEN RAISE EXCEPTION 'Evidencia incompleta'; END IF;
 END IF;
 IF NEW.estado='publicado' THEN
  IF NEW.vigente_desde>current_date OR NEW.vigente_hasta<=current_date OR
     (NEW.vigente_desde IS NULL AND NOT NEW.metadatos ? 'evidencia_vigencia') THEN RAISE EXCEPTION 'Vigencia desconocida'; END IF;
  NEW.publicado_en:=now(); NEW.retirado_en:=NULL;
 ELSIF NEW.estado='retirado' THEN NEW.retirado_en:=now(); END IF;
 NEW.transiciones:=OLD.transiciones || jsonb_build_array(jsonb_build_object('estado',NEW.estado,'instante',now(),'rol',current_user));
 RETURN NEW;
END $$;
CREATE TRIGGER control BEFORE INSERT OR UPDATE ON rag_v2.documentos
 FOR EACH ROW EXECUTE FUNCTION rag_v2.control();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA rag_v2 FROM PUBLIC;
