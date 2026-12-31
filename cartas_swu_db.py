"""Consultas de solo lectura al inventario de Star Wars Unlimited."""
from contextlib import contextmanager
import json
import re
import unicodedata
import uuid

import psycopg
from psycopg.rows import dict_row

import config
from caras_swu import proyectar
from codigos_swu import separar_referencia
from colecciones_swu import filtros, coleccion as resolver_coleccion
from imagenes_swu import imagenes

MAX_CARTAS = 12
TIPOS = {'Unit': 'unidad', 'Leader': 'líder', 'Base': 'base', 'Event': 'evento',
         'Force Token': 'ficha de Fuerza', 'Credit Token': 'ficha de crédito',
         'Upgrade': 'mejora', 'Token Unit': 'ficha de unidad', 'Token Upgrade': 'ficha de mejora'}


def _clave(texto):
    texto = unicodedata.normalize('NFKD', texto).casefold()
    return re.sub('[^a-z0-9]', '', texto)


def _referencia(valor, pos):
    if not isinstance(valor, str) or not 1 <= len(valor) <= 120 or not valor.isprintable():
        raise ValueError('Cada referencia debe ser texto de hasta 120 caracteres.')
    texto = valor.strip()
    ref = {'pos': pos, 'codigo': None, 'uid': None, 'clave': None}
    if re.fullmatch(r'[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}', texto):
        ref['uid'] = str(uuid.UUID(texto))
    else:
        identificador, nombre = separar_referencia(texto, admitir_nuevos=True)
        ref['codigo'] = identificador or None
        if not identificador:
            nombre, serie, tipo = filtros(nombre)
            if serie:
                ref.update(serie=serie, clase=_tipo(tipo))
        if nombre or not identificador:
            ref['clave'] = _clave(nombre)
            # «Vader» como nombre aislado no incluye posesivos como Vader's First Legion.
            if ref.get('serie') and ref['clave'] == 'vader':
                ref['clave'] = 'darthvader'
            if not ref['clave'] or (not identificador and len(ref['clave']) < 2):
                raise ValueError('Indica al menos dos letras o números.')
    return ref


def _tipo(texto):
    if texto is None:
        return None
    if isinstance(texto, str) and 1 <= len(texto) <= 32:
        for en, es in TIPOS.items():
            if _clave(texto) in (_clave(en), _clave(es)):
                return en
    raise ValueError('Tipo de carta desconocido.')


@contextmanager
def _conexion():
    if not config.DATABASE_URL:
        raise RuntimeError('El catálogo SWU no está configurado.')
    try:
        with psycopg.connect(config.DATABASE_URL, connect_timeout=8, row_factory=dict_row) as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            conn.execute("SET LOCAL statement_timeout = '5s'")
            yield conn
    except psycopg.Error:
        raise RuntimeError('No se pudo leer el catálogo SWU.') from None


# Los títulos se buscan en ambos idiomas. Los códigos nunca se buscan por subcadena.
_BUSCAR = """
WITH refs AS (
    SELECT r.pos,r.codigo,coalesce(r.uid,x.carta_id) AS uid,r.clave,r.serie,r.clase
    FROM jsonb_to_recordset(%s::jsonb) AS r(pos int, codigo text, uid uuid, clave text, serie text, clase text)
    LEFT JOIN public.swu_referencia x ON x.codigo=r.codigo
), nombres AS MATERIALIZED (
    SELECT carta_id,
           regexp_replace(nombre_clave, '[^a-z0-9]', '', 'g') AS titulo,
           regexp_replace(subtitulo_clave, '[^a-z0-9]', '', 'g') AS sub
    FROM public.swu_texto
    UNION ALL
    SELECT carta_id, regexp_replace(lower(correcciones->>'nombre'), '[^a-z0-9]', '', 'g'),
           regexp_replace(subtitulo_clave, '[^a-z0-9]', '', 'g')
    FROM public.swu_texto WHERE correcciones ? 'nombre'
    UNION ALL
    SELECT carta_id, alias, sub FROM public.swu_carta
    CROSS JOIN (VALUES ('cancillerpalpatine','juegaadosbandas'),
                       ('darthsidious','playingbothsides'),
                       ('darthsidious','juegaadosbandas')) AS lados(alias,sub)
    WHERE codigo_ref='TWI-017'
), aciertos AS (
    SELECT r.pos, c.carta_id, (r.clave IS NULL OR EXISTS (
        SELECT 1 FROM nombres n WHERE n.carta_id=c.carta_id
        AND r.clave IN (n.titulo, n.titulo || n.sub)
    )) AS exacta
    FROM refs r JOIN public.swu_carta c ON c.carta_id=r.uid OR c.codigo_ref=r.codigo
    UNION ALL
    SELECT r.pos, n.carta_id, bool_or(r.clave IN (n.titulo, n.titulo || n.sub))
    FROM refs r JOIN nombres n ON r.codigo IS NULL AND strpos(n.titulo || n.sub, r.clave) > 0
    GROUP BY r.pos, n.carta_id
), filtrados AS (
    SELECT a.* FROM aciertos a JOIN refs r USING(pos)
    JOIN public.swu_carta c ON c.carta_id=a.carta_id
    WHERE c.tipo=coalesce(%s::text,c.tipo) AND (r.clase IS NULL OR c.tipo=r.clase)
      AND (r.serie IS NULL OR split_part(c.codigo_ref,'-',1)=r.serie OR EXISTS (
        SELECT 1 FROM public.swu_referencia z WHERE z.carta_id=a.carta_id
          AND split_part(z.codigo,'-',1)=r.serie))
), ordenados AS (
    SELECT a.pos,a.exacta,c.carta_id::text,c.codigo_ref,c.tipo,c.coste,
           en.imagen_anverso_url AS frente_en, en.imagen_reverso_url AS dorso_en,
           es.imagen_anverso_url AS frente_es, es.imagen_reverso_url AS dorso_es,
           coalesce(t.correcciones->>'nombre',t.nombre,en.correcciones->>'nombre',en.nombre) AS nombre,
           CASE WHEN t.nombre IS NULL THEN en.subtitulo ELSE t.subtitulo END AS subtitulo,
           count(*) OVER (PARTITION BY a.pos) AS total,
           row_number() OVER (PARTITION BY a.pos ORDER BY a.exacta DESC,c.codigo_ref) AS fila
    FROM filtrados a JOIN public.swu_carta c USING(carta_id)
    JOIN public.swu_texto en ON en.carta_id=c.carta_id AND en.idioma='en'
    LEFT JOIN public.swu_texto es ON es.carta_id=c.carta_id AND es.idioma='es'
    LEFT JOIN public.swu_texto t ON t.carta_id=c.carta_id AND t.idioma=%s
    WHERE (NOT %s OR a.exacta OR NOT EXISTS (
          SELECT 1 FROM filtrados x WHERE x.pos=a.pos AND x.exacta))
)
SELECT * FROM ordenados WHERE fila<=%s ORDER BY pos,fila
"""

_FICHAS = """
SELECT c.carta_id::text, c.codigo_ref, c.tipo, c.tipo_secundario, c.arena, c.coste,
       c.fuerza, c.vida, c.fuerza_mejora, c.vida_mejora, c.rasgos, c.palabras_clave,
       c.unica, c.doble_cara, c.fuente, c.consultado::text, c.revision,
       (SELECT jsonb_object_agg(a.aspecto, a.cantidad) FROM public.swu_aspecto a
        WHERE a.carta_id=c.carta_id) AS aspectos,
       (SELECT jsonb_object_agg(t.idioma, to_jsonb(t)) FROM public.swu_texto t
        WHERE t.carta_id=c.carta_id) AS textos,
       (SELECT jsonb_agg(to_jsonb(n) ORDER BY n.categoria DESC, n.publicada, n.nota_id)
        FROM public.swu_nota n WHERE n.carta_id=c.carta_id
        AND (n.vigente_desde IS NULL OR n.vigente_desde<=current_date)
        AND (n.vigente_hasta IS NULL OR n.vigente_hasta>=current_date)
        AND (%s OR n.categoria='errata')) AS notas
FROM public.swu_carta c WHERE c.carta_id=ANY(%s::uuid[])
"""


def _resolver(conn, refs, idioma, tipo=None, limite=8, preferir_exactas=False):
    grupos = [[] for _ in refs]
    for fila in conn.execute(_BUSCAR, (json.dumps(refs), tipo, idioma, preferir_exactas, limite)):
        grupos[fila['pos']].append(fila)
    resultados = []
    for ref, grupo in zip(refs, grupos, strict=True):
        total = grupo[0]['total'] if grupo else 0
        candidatas = []
        for f in grupo:
            candidata = {k: f[k] for k in ('carta_id', 'codigo_ref', 'nombre', 'subtitulo',
                                           'tipo', 'coste', 'exacta')}
            candidata['imagenes'] = imagenes({
                lang: {'imagen_anverso_url': f.get('frente_' + lang),
                       'imagen_reverso_url': f.get('dorso_' + lang)}
                for lang in ('es', 'en')})
            candidatas.append(candidata)
        if not total:
            estado = 'sin_coincidencia'
        elif total > 1:
            estado = 'ambigua'
        elif ref.get('codigo') and not grupo[0]['exacta']:
            estado = 'incompatible'
        else:
            estado = 'identificada' if grupo[0]['exacta'] else 'parcial'
        resultados.append(dict(estado=estado, total=total, candidatas=candidatas))
    return resultados


def _ficha(fila, idioma, detalle):
    textos = fila['textos']
    en = textos['en']
    t = textos.get(idioma, en)
    notas = fila['notas'] or []
    ficha = {k: v for k, v in fila.items() if k not in ('textos', 'notas') and v is not None}
    ficha.update(nombre=t['correcciones'].get('nombre', t['nombre']),
                 subtitulo=t['subtitulo'], idioma=t['idioma'], imagenes=imagenes(textos),
                 aspectos=fila.get('aspectos') or {}, fuente_texto=t['fuente'])
    ficha['titulos'] = {idioma: [v['nombre'], v.get('subtitulo')] for idioma, v in textos.items()}
    for lang, v in textos.items():
        if 'nombre' in v['correcciones']:
            ficha['titulos'][lang + '_corregido'] = [v['correcciones']['nombre'], v.get('subtitulo')]
    if detalle != 'notas':
        zonas = {}
        for zona in ('anverso', 'reverso', 'despliegue', 'accion_epica'):
            # Una enmienda en inglés prevalece sobre una traducción sin corregir.
            corregida = zona in en['correcciones'] or zona in t['correcciones']
            fuente = t if t.get(zona) else en
            if corregida:
                fuente = t if zona in t['correcciones'] else en
            contenido = fuente['correcciones'].get(zona) if corregida else fuente.get(zona)
            if contenido:
                zonas[zona] = dict(texto=contenido, idioma=fuente['idioma'], corregido=corregida)
        if zonas.get('despliegue') == zonas.get('reverso'):
            zonas.pop('despliegue', None)
        ficha['textos'] = zonas
    ficha['notas'] = []
    for n in notas:
        lang = 'es' if idioma == 'es' and n.get('texto_es') else 'en'
        dato = {k: n[k] for k in ('nota_id', 'categoria', 'zona', 'fuente', 'publicada',
                                   'verificacion') if n.get(k) is not None}
        dato.update(idioma=lang, texto=n['texto_' + lang])
        ficha['notas'].append(dato)
    return proyectar(ficha)


def fichas_con_errata(idioma='es'):
    """Una lectura para la galería, incluidas notas sin cambio de texto impreso."""
    with _conexion() as conn:
        ids = [r['id'] for r in conn.execute("""
            SELECT carta_id AS id FROM public.swu_nota WHERE categoria='errata'
              AND (vigente_desde IS NULL OR vigente_desde<=current_date)
              AND (vigente_hasta IS NULL OR vigente_hasta>=current_date)
            UNION SELECT carta_id FROM public.swu_texto WHERE correcciones <> '{}'::jsonb
        """)]
        return [_ficha(f, idioma, 'ficha') for f in conn.execute(_FICHAS, (False, ids))] if ids else []


def buscar(consulta, idioma='es', tipo=None, limite=8, coleccion=None):
    if idioma not in ('es', 'en') or type(limite) is not int or not 1 <= limite <= 12:
        raise ValueError('Usa es o en y un límite de 1 a 12.')
    ref, filtro = _referencia(consulta, 0), _tipo(tipo)
    if coleccion:
        serie = resolver_coleccion(coleccion)
        if ref.get('serie', serie) != serie:
            raise ValueError('Colecciones contradictorias.')
        ref['serie'] = serie
        if ref.get('clave') == 'vader':
            ref['clave'] = 'darthvader'
    with _conexion() as conn:
        return _resolver(conn, [ref], idioma, filtro, limite)[0]


def consultar(referencias, idioma='es', detalle='completo'):
    if isinstance(referencias, str):
        referencias = [referencias]
    if not isinstance(referencias, list) or not 1 <= len(referencias) <= MAX_CARTAS:
        raise ValueError('Indica entre 1 y 12 referencias de cartas.')
    if idioma not in ('es', 'en') or detalle not in ('ficha', 'notas', 'completo'):
        raise ValueError('Idioma o detalle inválido.')
    refs = [_referencia(v, i) for i, v in enumerate(referencias)]
    with _conexion() as conn:
        resultados = _resolver(conn, refs, idioma, limite=12, preferir_exactas=True)
        ids = []
        for r in resultados:
            if r['estado'] == 'identificada':
                uid = r.pop('candidatas')[0]['carta_id']
                r['carta_id'] = uid
                if uid not in ids:
                    ids.append(uid)
        fichas = {}
        if ids:
            for fila in conn.execute(_FICHAS, (detalle != 'ficha', ids)):
                fichas[fila['carta_id']] = _ficha(fila, idioma, detalle)
            if set(fichas) != set(ids):
                raise RuntimeError('No se pudieron recuperar todas las cartas identificadas.')
    return dict(resultados=resultados, fichas=fichas)
