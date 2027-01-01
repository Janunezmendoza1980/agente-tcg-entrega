"""Visor de evidencias documentales, separado de los mensajes enviados al modelo."""
import re
from pathlib import Path

from idioma_jc import tr, idioma

CDN = 'https://cdn.svc.asmodee.net/production-payload-swu/media/'
PDF = {
    'SWH_Comp_Rules_v9_0': 'SWH_Comp_Rules_v9_0.pdf',
    'Comprehensive Event Guide v1.6': 'IC27%20Comprehensive%20Event%20Guide%20v1.6_FINAL.pdf',
    'FFG Code of Conduct': 'Fantasy_Flight_Games_Code_of_Conduct_EN.pdf',
}


# Solo para estos textos exactos de la edición 9.0. Nunca sustituir una revisión nueva.
TRADUCCIONES = {
    'd. Shuffle decks and draw opening hands. Each player shuffles their deck, then draws 6 cards.':
        'd. Barajar los mazos y robar las manos iniciales. Cada jugador baraja su mazo y después roba 6 cartas.',
    'e. Choose whether to take a mulligan. Each player may take a mulligan by shuffling their entire hand into their deck and drawing a new hand of 6 cards. Each player may only take one mulligan, and if they take a mulligan, they must keep their new hand. The player with the initiative must be the first to decide whether to take a mulligan, then their opponent decides.':
        'e. Decidir si se hace mulligan. Cada jugador puede barajar toda su mano con su mazo y robar una nueva mano de 6 cartas. Solo puede hacerlo una vez y debe quedarse la nueva mano. Decide primero quien tenga la iniciativa y después su oponente.',
}


def documentar(resultado):
    """Guardar solo las evidencias del reglamento que ya acompañan a la respuesta."""
    fuentes = []
    for f in resultado.fuentes:
        texto = next((x.get('contenido') for x in resultado.fragmentos if x.get('fuente') == f), None)
        if f.get('documento') and isinstance(texto, str) and texto.strip():
            f = dict(f, extracto=texto)
        fuentes.append(f)
    return fuentes


def recuperar(f):
    """Historial previo. Nunca adivinar otra revisión a partir de una página."""
    import config
    import psycopg
    from seguridad_prompt import intento_inyeccion
    try:
        with psycopg.connect(config.DATABASE_URL, connect_timeout=5) as conn:
            if f.get('fragmento_id') and f.get('revision_id'):
                rows = conn.execute("""SELECT f.contenido_normalizado FROM rag_v2.fragmentos f
                    JOIN rag_v2.documentos d ON d.id=f.documento_id
                    WHERE f.id=%s AND d.id=%s AND d.nombre=%s""",
                    (f['fragmento_id'], f['revision_id'], f['documento'])).fetchall()
            else:
                rows = conn.execute("""SELECT contenido FROM documentos_rag
                    WHERE nombre_documento=%s AND numero_chunk=%s AND pagina_inicio=%s AND pagina_fin=%s LIMIT 2""",
                    (f['documento'],f['chunk'],int(f['paginas'].split('-')[0]),int(f['paginas'].split('-')[-1]))).fetchall()
        if len(rows)==1 and rows[0][0] and not intento_inyeccion(rows[0][0]):
            return rows[0][0]
    except (psycopg.Error, ValueError, KeyError, TypeError):
        pass
    return ''


def entradas(fuentes):
    items = []
    for f in fuentes:
        doc = f['documento']
        ref = f.get('referencia') or ''
        page = str(f['paginas'])
        url = CDN + PDF[doc] + '#page=' + page.split('-')[0] if doc in PDF else ''
        texto = f.get('extracto','').strip()
        ruta = f.get('ruta') or ''
        if ruta and texto.startswith(ruta + ' — '):
            texto = texto[len(ruta)+3:]
        partes = [('', texto)]
        if doc == 'SWH_Comp_Rules_v9_0' and re.fullmatch(r'[0-9.]+',ref) and re.search(r'(?:^|\s)a\. ',texto):
            # Solo subdividir secuencias consecutivas, sin descartar la cabecera.
            marcas = list(re.finditer(r'(?<!\S)([a-z])\. (?=[A-Z])', texto))
            if len(marcas)>1 and ''.join(m[1] for m in marcas)=='abcdefghijklmnopqrstuvwxyz'[:len(marcas)]:
                partes = [('',texto[:marcas[0].start()].strip())] + [
                    ('.'+m[1],texto[m.start():marcas[i+1].start() if i+1<len(marcas) else None].strip())
                    for i,m in enumerate(marcas)]
        for sufijo,parte in partes:
            if not parte:
                continue
            items.append(dict(original=doc,doc=doc.replace('_',' '), ref=ref+sufijo, pagina=page,
                              version=f.get('version'), ruta=ruta, texto=parte, pdf=url,
                              es=TRADUCCIONES.get(parte), contexto=texto if parte!=texto else ''))
    return items


def agrupar(fuentes, cartas):
    """Una carta por código aunque figure en varios formatos o también en el catálogo."""
    fichas = {c['codigo']:c for c in cartas}
    sin_imagen, docs, otras = {}, {}, {}
    for f in fuentes:
        if f.get('documento'):
            clave = (f['documento'],f.get('version'),f.get('referencia'),f.get('paginas'),
                     f.get('fragmento_id') or f.get('chunk'))
            if clave not in docs or f.get('extracto'):
                docs[clave] = f
            continue
        titulo = f.get('titulo') or tr('Fuente','Source')
        url = f.get('url') or ''
        if f.get('tipo')=='catalogo_swu' or any(h in url.lower() for h in
                ('api.swu-db.com','api.swuapi.com','/api/cards')):
            codigo = titulo.rsplit(' · ',1)[-1]
            if codigo not in fichas:
                sin_imagen[codigo] = titulo
        else:
            otras[url or titulo] = (titulo,url)
    return list(fichas.values()), list(sin_imagen.values()), list(docs.values()), list(otras.values())


def enlazar(texto, fuentes, clave):
    """Enlazar solo citas y extractos identificables en esta respuesta."""
    docs = agrupar(fuentes, [])[2]
    items = entradas(docs)
    if not items:
        return texto
    destinos = {}
    def agregar(cita,i):
        destinos.setdefault(cita,set()).add(i)
    for i,x in enumerate(items):
        ref, pag = x['ref'],x['pagina']
        for label in ('pág.', 'p.', 'págs.', 'pp.'):
            base = f"{x['original']}, {label} {pag}"
            agregar(base,i)
            if ref:
                agregar(f'{base} · § {ref}',i)
                agregar(f"{x['original']} § {ref}, {label} {pag}",i)
        if ref:
            agregar(f'§ {ref}',i)
            for prefijo in ('regla','Regla','Rule','rule'):
                agregar(f'{prefijo} {ref}',i)
    opciones = sorted(destinos,key=len,reverse=True)
    patron = re.compile(r'\[[^\]\n]*\]\([^)\n]*\)|\x60[^\x60\n]+\x60|[«“"][^»”"\n]{3,500}[»”"]|'
                        +r'(?<!\w)(?:'+'|'.join(map(re.escape,opciones))+r')(?![\w.-]\w|\w)')
    def normal(t):
        return ' '.join(t.casefold().split())
    def sustituir(m):
        valor = m[0]
        if valor.startswith('['):
            label, _, url = valor[1:-1].partition('](')
            ids = {i for i,x in enumerate(items) if x['pdf'] and x['pdf']==url
                   and x['ref'] and ('§ '+x['ref'].split()[-1]) in label}
            valor = label
        elif valor.startswith(chr(96)) or '[' in valor or ']' in valor:
            return valor
        elif valor[0] in '«“"':
            cita = normal(valor[1:-1])
            ids = destinos.get(valor[1:-1],set())
            if not ids and len(cita)>=12:
                ids = {i for i,x in enumerate(items) if any(cita in normal(v) for v in (x['texto'],x['es']) if v)}
        else:
            ids = destinos[valor]
        if len(ids)!=1:
            return m[0]
        return f'[{valor}](#jc-regla-{clave}-{next(iter(ids))})'
    return patron.sub(sustituir,texto)


def fuentes_chat(st, fuentes, cartas, clave, componente, galeria):
    fichas, faltan, docs, otras = agrupar(fuentes, cartas)
    antiguos = [f for f in docs if not f.get('extracto')]
    textos = []
    if antiguos:
        textos = st.session_state.get('docs_'+clave, [])
        docs = [f for f in docs if f.get('extracto')]
        pendientes = []
        for i,f in enumerate(antiguos):
            if i<len(textos) and textos[i]:
                docs.append(dict(f,extracto=textos[i]))
            else:
                pendientes.append(f)
    else:
        pendientes = []
    items = entradas(docs)
    total = len(fichas)+len(faltan)+len(items)+len(pendientes)+len(otras)
    if not total:
        return
    prefijo = '#jc-regla-'+clave+'-'
    if items:
        componente(data=dict(items=items, en=idioma.get()=='en', prefijo=prefijo), key='visor_'+clave)
    with st.expander(tr('Fuentes consultadas','Sources')+f' ({total})', icon=':material/menu_book:'):
        if fichas or faltan:
            st.markdown(tr('**Cartas**','**Cards**'))
            if fichas:
                galeria(fichas,'fuentes_'+clave,enlaces=True)
            for titulo in faltan:
                st.text(titulo)
        if items or pendientes:
            st.markdown(tr('**Reglas**','**Rules**'))
            for i,x in enumerate(items):
                label = ' · '.join(filter(None, ['§ '+x['ref'] if x['ref'] else None, x['doc'],
                                                 tr('pág. ', 'p. ')+x['pagina']]))
                st.markdown(f'[{label}]({prefijo}{i})')
            for f in pendientes:
                st.text(' · '.join(filter(None,[f['documento'],f.get('referencia'),tr('pág. ','p. ')+str(f['paginas'])])))
            if pendientes and st.button(tr('Recuperar textos del reglamento','Load rule excerpts'),key='leer_'+clave):
                st.session_state['docs_'+clave] = [recuperar(f) for f in antiguos]
                st.rerun()
            if pendientes and textos:
                st.caption(tr('Algún fragmento histórico no está disponible.', 'Some earlier excerpts are unavailable.'))
        for titulo,url in otras:
            if url.startswith(('https://','http://')):
                st.markdown(f"- [{titulo}]({url})")
            else:
                st.text(titulo)


def registrar(st):
    assets = Path(__file__).parent / 'assets'
    return st.components.v2.component('visor_reglas_jc', html='<div class="refs"></div>',
        js=(assets/'visor_jc.js').read_text('utf8'), css=(assets/'visor_jc.css').read_text('utf8'))
