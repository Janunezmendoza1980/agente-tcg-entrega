"""Publicación de una serie documental mediante comparación de huellas y bloqueo por juego."""
import argparse
import json
from pathlib import Path
import sys
import psycopg2
from psycopg2 import sql

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    sys.path.insert(0,str(ROOT))


def intercambiar(c,juego,actual,nueva):
    """Una revisión por serie. Se exige el manifiesto activo exacto de todo el juego."""
    c.execute("SET LOCAL TIME ZONE 'UTC'")
    c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",('rag_v2:'+juego,))
    c.execute("SELECT sha256_paquete FROM rag_v2.documentos WHERE juego=%s AND estado='publicado' FOR UPDATE",(juego,))
    anteriores={f[0] for f in c.fetchall()}
    if anteriores!=set(actual):
        raise ValueError('Ha cambiado el manifiesto activo')
    nuevas=set(nueva)
    if nuevas:
        c.execute("""SELECT sha256_paquete FROM rag_v2.documentos WHERE juego=%s
                     AND sha256_paquete=ANY(%s) AND estado IN ('verificado','publicado','retirado')
                     AND (vigente_desde IS NULL OR vigente_desde<=current_date)
                     AND (vigente_hasta IS NULL OR vigente_hasta>current_date) FOR UPDATE""",(juego,list(nuevas)))
        if {f[0] for f in c.fetchall()}!=nuevas:
            raise ValueError('Revisión no disponible')
    for estado,firmas in [('retirado',anteriores-nuevas),('publicado',nuevas-anteriores)]:
        if firmas:
            c.execute("UPDATE rag_v2.documentos SET estado=%s WHERE juego=%s AND sha256_paquete=ANY(%s)",
                      (estado,juego,list(firmas)))
    c.execute("""SELECT count(*) FROM rag_v2.relaciones r
     JOIN rag_v2.fragmentos f ON f.id=r.origen_id JOIN rag_v2.documentos o ON o.id=f.documento_id
     JOIN rag_v2.fragmentos g ON g.id=r.destino_id JOIN rag_v2.documentos d ON d.id=g.documento_id
     WHERE o.juego=%s AND o.estado='publicado' AND r.tipo<>'sustituye'
     AND (d.estado<>'publicado' OR d.juego<>o.juego OR g.uso='excluido')""",(juego,))
    if c.fetchone()[0]:
        raise ValueError('Faltan dependencias activas')
    return {'juego':juego,'antes':sorted(anteriores),'despues':sorted(nuevas)}


def lector(c):
    """Solo lectura sobre vistas de versiones que han llegado a producción."""
    c.execute("""SELECT rolname FROM pg_roles WHERE rolname LIKE 'tcg_lectura_%%'
        AND has_table_privilege(oid,'public.swu_carta','SELECT')
        AND has_table_privilege(oid,'public.documentos_rag','SELECT')
        AND has_table_privilege(oid,'public.banlist_juegos','SELECT')
        AND has_table_privilege(oid,'public.banlist_restricciones','SELECT')""")
    [(rol,)]=c.fetchall()
    c.execute(sql.SQL("GRANT USAGE ON SCHEMA rag_v2 TO {}").format(sql.Identifier(rol)))
    for vista in ('lectura_documentos','lectura_fragmentos','lectura_relaciones'):
        c.execute(sql.SQL('GRANT SELECT ON rag_v2.{} TO {}').format(sql.Identifier(vista),sql.Identifier(rol)))
        c.execute("SELECT has_table_privilege(%s,%s,'INSERT,UPDATE,DELETE,TRUNCATE')",(rol,'rag_v2.'+vista))
        if c.fetchone()[0]:
            raise ValueError('El lector tiene permisos excesivos')
    return rol


if __name__=='__main__':
    import config
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('juego')
    cli.add_argument('--actual',nargs='*',required=True)
    cli.add_argument('--nueva',nargs='*',required=True)
    cli.add_argument('--ejecutar',action='store_true')
    cli.add_argument('--lector',action='store_true')
    args=cli.parse_args()
    db=psycopg2.connect(config.DATABASE_URL)
    try:
        with db.cursor() as c:
            control=intercambiar(c,args.juego,args.actual,args.nueva)
            if args.lector:
                lector(c)
        if args.ejecutar:
            db.commit()
        else:
            db.rollback()
        print(json.dumps(dict(control,aplicado=args.ejecutar)))
    finally:
        db.close()
