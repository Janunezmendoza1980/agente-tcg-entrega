-- Las revisiones no verificadas y las candidatas quedan fuera de producción.
CREATE VIEW rag_v2.lectura_documentos WITH (security_barrier=true) AS
 SELECT id,juego,nombre,version,idioma,ambito,familia,sha256_paquete,modelo_embedding,dimensiones,
        vigente_desde,vigente_hasta,estado,metadatos
 FROM rag_v2.documentos WHERE estado IN ('publicado','retirado') AND publicado_en IS NOT NULL;
CREATE VIEW rag_v2.lectura_fragmentos WITH (security_barrier=true) AS
 SELECT f.id,f.documento_id,f.orden,f.padre_id,f.referencia,f.uso,f.embedding,f.lexico,f.estado_revision,
        f.pagina_inicio,f.pagina_fin,f.titulo,f.localizadores,f.contenido_normalizado
 FROM rag_v2.fragmentos f JOIN rag_v2.lectura_documentos d ON f.documento_id=d.id
 WHERE f.uso<>'excluido' AND f.estado_revision IN ('humano','automatico');
CREATE VIEW rag_v2.lectura_relaciones WITH (security_barrier=true) AS
 SELECT r.origen_id,r.destino_id,r.tipo,r.origen_relacion
 FROM rag_v2.relaciones r
 JOIN rag_v2.lectura_fragmentos f ON f.id=r.origen_id
 JOIN rag_v2.lectura_fragmentos g ON g.id=r.destino_id
 WHERE r.estado_revision IN ('humano','automatico');
