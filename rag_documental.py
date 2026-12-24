"""Selección por juego, revisión fija y recuperación híbrida para el corpus documental."""
from contextvars import ContextVar
from datetime import datetime, timezone
import os
import re
import unicodedata
import config
from seguridad_prompt import intento_inyeccion

SWU='star_wars_unlimited'
# El cambio de modo nunca publica una revisión ni concede permisos.
MODOS={SWU:'actual'}
turno=ContextVar('corpus_documental',default=None)

def modo(juego):
    if juego not in MODOS:
        return 'actual'
    return os.getenv('RAG_MODO_'+juego.upper(),MODOS[juego])


def tablas(consulta, juego):
    """Las evaluaciones usan el propietario. Producción solo necesita las vistas."""
    return consulta if modo(juego)=='comparacion' else consulta.replace('rag_v2.', 'rag_v2.lectura_')


def fijar(db,juego):
    contexto=turno.get()
    if contexto is None or modo(juego)=='actual':
        return None
    if juego in contexto:
        return contexto[juego]
    alternativa=modo(juego)=='comparacion'
    if not alternativa and modo(juego)!='v2':
        raise ValueError('Modo de recuperación desconocido')
    firma=os.getenv('RAG_REVISION','')
    if alternativa and not re.fullmatch('[a-f0-9]{64}',firma):
        raise ValueError('Se requiere la huella candidata')
    hoy=datetime.now(timezone.utc).date()
    # La aplicación de producción solo puede leer revisiones publicadas o históricas.
    consulta="""SELECT id::text,sha256_paquete FROM rag_v2.documentos
        WHERE juego=%s AND idioma='en' AND ambito='general' AND familia='reglamento_general'
        AND modelo_embedding=%s AND dimensiones=%s
        AND (vigente_desde<=%s OR (vigente_desde IS NULL AND metadatos ? 'evidencia_vigencia'))
        AND (vigente_hasta IS NULL OR vigente_hasta>%s)"""
    args=[juego,config.MODELO_EMBEDDINGS,config.DIMENSIONES,hoy,hoy]
    if alternativa:
        consulta+=" AND estado='verificado' AND sha256_paquete=%s"
        args.append(firma)
    else:
        consulta+=" AND estado='publicado'"
    filas=db.ejecutar(tablas(consulta,juego),args)
    if len(filas)!=1:
        raise LookupError('Revisión no disponible')
    contexto[juego]=(*filas[0],hoy.isoformat())
    return contexto[juego]


# Vocabulario de búsqueda. Las traducciones nunca se incorporan a la evidencia.
VOCABULARIO={
 'mano':'hand','mazo':'deck','baraja':'deck','jugar':'play','juega':'play','unidad':'unit',
 'unidades':'units','accion':'action','iniciativa':'initiative','ataque':'attack','atacar':'attack',
 'fase':'phase','ronda':'round','turno':'turn','reagrupamiento':'regroup','reagrupar':'regroup',
 'danos':'damage','dano':'damage','curar':'heal','cura':'heal','vida':'hp','fuerza':'power',
 'coste':'cost','costes':'cost','penalizacion':'penalties','aspecto':'aspect','aspectos':'aspect',
 'recursos':'resources','recurso':'resource','lider':'leader','lideres':'leaders','desplegar':'deploy',
 'escudo':'shield','escudos':'shield','escudado':'shielded','sabotaje':'saboteur','centinela':'sentinel',
 'incursion':'raid','recuperacion':'restore','emboscada':'ambush','teson':'grit','arrollar':'overwhelm',
 'formidable':'overwhelm','ficha':'token','fichas':'tokens','mejora':'upgrade','mejoras':'upgrades',
 'robo':'draw','robar':'draw','roba':'draw','descartar':'discard','vacio':'empty','unica':'unique',
 'unico':'unique','agotada':'exhausted','preparada':'ready','derrotado':'defeated','derrotada':'defeated',
 'inicial':'starting','sellado':'sealed','sobres':'packs','copias':'copies','experiencia':'experience',
 'espacial':'space','terrestre':'ground','credito':'credit','revelar':'reveal','habilidad':'ability',
 'obligatorio':'must','otra':'another','hasta':'up','restante':'remaining','capturar':'capture',
 'simultaneo':'simultaneously','evento':'event','devolver':'return','partida':'game'}
CONSERVAR=set(VOCABULARIO.values()) | set('arena base mulligan premier eternal draft twin suns token damage ambush indirect combat bounty attack force'.split())

def terminos(texto):
    palabras=re.findall('[a-z]+',unicodedata.normalize('NFKD',texto.casefold()).encode('ascii','ignore').decode())
    return ' | '.join(dict.fromkeys(VOCABULARIO.get(t,t) for t in palabras[:80]
                                     if t in VOCABULARIO or t in CONSERVAR))


SQL="""WITH candidatos AS MATERIALIZED (
 SELECT f.id,f.documento_id,f.orden,f.padre_id,f.referencia,f.uso,
        f.embedding <=> %s AS distancia,
        CASE WHEN q IS NOT NULL AND f.lexico @@ q THEN ts_rank_cd(f.lexico,q,32) ELSE 0 END AS relevancia
 FROM rag_v2.fragmentos f CROSS JOIN (SELECT to_tsquery('simple',nullif(%s,'')) q) t
 WHERE f.documento_id=%s AND f.uso IN ('evidencia','apoyo')
   AND f.estado_revision IN ('humano','automatico') AND f.embedding IS NOT NULL
), ranking AS (
 SELECT *,row_number() over(order by distancia,orden) v,
 row_number() over(order by relevancia desc,distancia,orden) l
 FROM candidatos WHERE NOT (orden=ANY(%s::integer[]))
), top AS (
 SELECT *, (CASE WHEN v<=10 THEN 1.0/(60+v) ELSE 0 END +
 CASE WHEN l<=10 AND relevancia>0 THEN 1.0/(60+l) ELSE 0 END) AS puntuacion
 FROM ranking WHERE v<=10 OR (l<=10 AND relevancia>0) OR referencia=ANY(%s::text[])
 ORDER BY (referencia=ANY(%s::text[])) DESC,puntuacion DESC,distancia,orden LIMIT 10
), asociados AS (
 SELECT t.id semilla,t.id,'directo' tipo FROM top t
 UNION SELECT t.id,c.id,'continuacion' FROM top t JOIN candidatos c
 ON c.padre_id=t.padre_id AND c.referencia=t.referencia AND c.id<>t.id
 UNION SELECT t.id,r.origen_id,r.tipo FROM top t JOIN rag_v2.relaciones r ON r.destino_id=t.id
 WHERE r.tipo IN ('excepcion','correccion','aclaracion') AND r.origen_relacion<>'inferida'
 UNION SELECT t.id,r.destino_id,r.tipo FROM top t JOIN rag_v2.relaciones r ON r.origen_id=t.id
 WHERE r.tipo IN ('ejemplo','referencia') AND r.origen_relacion<>'inferida'
)
SELECT t.id::text, a.tipo, f.id::text,d.nombre,d.version,f.orden,f.pagina_inicio,f.pagina_fin,
       f.titulo,f.referencia,f.localizadores,f.contenido_normalizado,c.distancia,t.puntuacion,
       c.uso, t.distancia
FROM asociados a JOIN top t ON t.id=a.semilla JOIN candidatos c ON c.id=a.id
JOIN rag_v2.fragmentos f ON f.id=a.id JOIN rag_v2.documentos d ON d.id=f.documento_id
ORDER BY (t.referencia=ANY(%s::text[])) DESC,t.puntuacion DESC,t.distancia,t.orden,
         (a.tipo='directo') DESC,f.orden"""


def recuperar(db,juego,revision,vector,texto,excluidos=()):
    refs=re.findall(r'(?<![\d.])\d+(?:[.-]\d+){1,6}[a-z]?(?!\d)',texto,re.I)
    omitir=[i for d,i in excluidos if d==revision[0]]
    filas=db.ejecutar(tablas(SQL,juego),[vector,terminos(texto),revision[0],omitir,refs,refs,refs])
    grupos={}
    for semilla,tipo,uid,nom,ver,orden,ini,fin,titulo,ref,loc,contenido,dist,score,uso,distancia in filas:
        if intento_inyeccion(f'{nom} {titulo} {ref} {contenido}'):
            raise ValueError('Fuente no fiable')
        if not ini or not fin or len(contenido)>config.MAX_CHARS_EVALUACION:
            raise ValueError('Localizador o tamaño incompatible con el piloto')
        r=dict(juego=juego,documento_id=revision[0],fragmento_id=uid,version=ver,
               nombre_documento=nom,numero_chunk=orden,pagina_inicio=ini,pagina_fin=fin,
               seccion=titulo,numero_regla=ref,localizadores=loc,contenido=f'{titulo} — {contenido}',uso=uso,
               distancia=float(dist),origen_recuperacion=tipo,puntuacion=float(score))
        grupos.setdefault(semilla,[]).append(r)
    salida=[]
    vistos=set()
    for grupo in grupos.values():
        base=grupo[0]
        if base['fragmento_id'] in vistos:
            continue
        if base['uso']=='apoyo' and not any(g['uso']=='evidencia' for g in grupo):
            continue
        incluidos=[g for g in grupo if g['origen_recuperacion']!='referencia']
        vistos.update(g['fragmento_id'] for g in incluidos)
        if base['numero_regla'] in refs:
            base['puntuacion']+=1
        salida.append(dict(base,vinculados=incluidos[1:]))
    return salida


def expandir(filas):
    """Una unidad seleccionada incluye sus condiciones y excepciones, con citas separadas."""
    vistos={}
    for f in filas:
        for x in [f,*f.get('vinculados',[])]:
            vistos.setdefault((x['documento_id'],x['numero_chunk']),x)
    return list(vistos.values())
