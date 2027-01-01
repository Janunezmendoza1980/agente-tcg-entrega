"""Selección explícita de cartas antes de resolver una duda de SWU."""
from idioma_jc import tr
from langgraph.types import interrupt

from cartas_swu_db import TIPOS
from cliente_mcp_banlist import ErrorMCP

from contexto_swu import JUEGO, guardar
from caras_swu import ASPECTOS, coincide
from latencia import progreso
ERROR = 'No he podido consultar el inventario de Star Wars Unlimited. Vuelve a intentarlo en unos segundos.'


def titulo(c):
    return ' — '.join(v for v in (c['nombre'], c.get('subtitulo')) if v)


def etiqueta(c):
    partes = [titulo(c), tr(TIPOS.get(c['tipo'], c['tipo']), c['tipo'])]
    if c.get('coste') is not None:
        partes.append(tr("coste ", "cost ") + str(c['coste']))
    return ' · '.join(partes + [c['codigo_ref']])


def visual(c):
    return {'codigo': c['codigo_ref'], 'etiqueta': etiqueta(c), 'nombre': c['nombre'],
            'subtitulo': c.get('subtitulo'), 'tipo': tr(TIPOS.get(c['tipo'], c['tipo']), c['tipo']),
            'coste': c.get('coste'), 'imagenes': c.get('imagenes') or {},
            'corregida': any(z.get('corregido') for z in c.get('textos', {}).values())}


def _cotejar(copia, resultado, lote, servicio):
    if not copia or copia.get('previa'):
        return resultado
    if resultado['estado'] == 'sin_coincidencia' and not copia.get('codigo') and copia.get('subtitulo'):
        # El título solo recupera candidatos. El subtítulo se comprueba después.
        extra = servicio([copia['nombre']])
        resultado = extra['resultados'][0]
        lote['fichas'].update(extra['fichas'])
    if resultado['estado'] == 'identificada':
        if not coincide(copia, lote['fichas'][resultado['carta_id']], TIPOS):
            return {'estado':'conflicto'}
    elif resultado['estado'] in ('ambigua','parcial'):
        opciones = resultado['candidatas']
        if opciones and len(opciones) == resultado['total']:
            fichas = servicio([o['carta_id'] for o in opciones])['fichas']
            validas = [o for o in opciones if o['carta_id'] in fichas
                       and coincide(copia, fichas[o['carta_id']], TIPOS)]
            if not validas:
                return {'estado':'conflicto'}
            if len(validas) == 1 and validas[0].get('exacta'):
                uid = validas[0]['carta_id']
                lote['fichas'][uid] = fichas[uid]
                return {'estado':'identificada', 'carta_id':uid}
            return dict(resultado, candidatas=validas, total=len(validas))
    return resultado


def buscar(estado, servicio, releer=None):
    from vision_swu import referencia, describir, ErrorEntrada
    from seguridad_prompt import MENSAJE_BLOQUEO
    refs = estado['referencias_swu']
    progreso('Consultando el inventario de cartas')
    try:
        lote = servicio(refs)
        for pos, (ref, r) in enumerate(zip(refs, lote['resultados'], strict=True)):
            copia = estado['origenes_swu'][pos]
            r = _cotejar(copia, r, lote, servicio)
            lote['resultados'][pos] = r
            if (r['estado'] != 'identificada' and releer and copia.get('alta') is False
                    and len(refs)==1 and len(estado.get('rutas_imagenes', []))==1 and not estado.get('mesa_swu')):
                try:
                    escena = releer(estado['rutas_imagenes'][0], estado.get('pregunta',''))
                except ErrorEntrada:
                    escena = None
                if escena and escena.get('bloqueada'):
                    return {'respuesta':MENSAJE_BLOQUEO, 'bloqueado_seguridad':True}
                if escena and escena['escena']=='carta' and len(escena['cartas'])==1:
                    nueva = dict(escena['cartas'][0], alta=True, imagen=1, copia=1)
                    texto = 'IMAGEN 1:\n' + describir(escena)
                    cambios = dict(referencias_swu=[referencia(nueva)], origenes_swu=[nueva],
                                   observadas_swu=[nueva], textos_imagenes=[texto],
                                   consulta=estado['consulta'].replace(estado['textos_imagenes'][0], texto))
                    return {**cambios, **buscar({**estado, **cambios}, servicio)}
            if r['estado'] == 'incompatible':
                return {'respuesta': tr(f'El nombre y el código de «{ref}» no coinciden en el catálogo. '
                                     '¿Puedes confirmar el título, el subtítulo o el código correcto?', f'The name and code for “{ref}” do not match. Please confirm the title, subtitle or code.')}
            if r['estado'] == 'conflicto':
                return {'respuesta':'Los datos que leo en la foto y la ficha recuperada no coinciden. '
                                    '¿Puedes confirmar el código, la cara y el subtítulo de la carta?'}
            if r['estado'] == 'sin_coincidencia':
                if estado.get('textos_imagenes') and not estado.get('observadas_swu'):
                    continue
                return {'respuesta': tr(f'No he encontrado «{ref}» en el catálogo. '
                                     'Indica el nombre y subtítulo o solicita transcribir el texto impreso.', f'No match for “{ref}”. Specify the name and subtitle or ask to transcribe the printed text.')}
    except ErrorMCP:
        return {'respuesta': tr(ERROR, 'The Star Wars Unlimited inventory is unavailable. Try again shortly.')}
    return {'lote_swu': lote}


def elegir(estado, servicio):
    """El reintento de LangGraph reproduce solo las decisiones, sin releer adjuntos."""
    lote = estado['lote_swu']
    ids = []
    for pos, r in enumerate(lote['resultados']):
        if r['estado'] == 'identificada':
            ids.append(r['carta_id'])
            continue
        if not r['candidatas']:
            continue
        opciones = r['candidatas']
        ref = estado['referencias_swu'][pos]
        mensaje = tr(f'¿A qué carta te refieres con «{ref}»?', f'Which card do you mean by “{ref}”?')
        if len(opciones) < r['total']:
            mensaje += f" Se muestran {len(opciones)} de {r['total']}. Si falta, precisa el nombre."
        while True:
            respuesta = interrupt({'tipo': 'elegir_swu', 'mensaje': mensaje, 'pos': pos,
                                    'opciones': [visual(c) for c in opciones]})
            if respuesta in ('0', 'cancelar'):
                return {'respuesta': tr('Consulta cancelada. Puedes indicar el nombre completo o el código de la carta.', 'Question canceled. Enter the full name or card code.'),
                        'lote_swu': {}}
            elegida = next((c for i, c in enumerate(opciones, 1)
                            if respuesta in (str(i), c['codigo_ref'])), None)
            if elegida:
                ids.append(elegida['carta_id'])
                break
    fichas = dict(lote['fichas'])
    faltan = list(dict.fromkeys(uid for uid in ids if uid not in fichas))
    if faltan:
        progreso('Recuperando las fichas seleccionadas')
        try:
            fichas.update(servicio(faltan)['fichas'])
        except ErrorMCP:
            return {'respuesta': tr(ERROR, 'The Star Wars Unlimited inventory is unavailable. Try again shortly.'), 'lote_swu': {}}
    if any(uid not in fichas for uid in ids):
        return {'respuesta': tr(ERROR, 'The Star Wars Unlimited inventory is unavailable. Try again shortly.'), 'lote_swu': {}}
    elegidas = [fichas[uid] for uid in dict.fromkeys(ids)]
    # Mantener las rutas de imágenes fuera de las evidencias del modelo y del validador.
    cambios = {'copias_swu':guardar(estado, ids, fichas),
               'fichas_swu': [{k: v for k, v in c.items() if k != 'imagenes'} for c in elegidas],
               'galeria_swu': [visual(c) for c in elegidas], 'lote_swu': {}}
    if elegidas:
        seleccion = '; '.join(f"{c['titulo']} ({c['codigo']}) {c['situacion']}" for c in cambios['copias_swu'])
        cambios['consulta'] = estado['consulta'] + '\nCartas identificadas en SWU: ' + seleccion
        if estado.get('solo_ficha'):
            cambios.update(respuesta='\n\n'.join(formatear(c) for c in elegidas),
                           fuentes=fuentes(elegidas))
    return cambios


def fuentes(cartas):
    return [{'titulo': titulo(c) + ' · ' + c['codigo_ref'], 'tipo': 'catalogo_swu'} for c in cartas]


def formatear(c):
    partes = ['**' + etiqueta(c) + '**']
    valores = [f"{tr(nombre, {'fuerza':'Power','vida':'HP','fuerza_mejora':'Upgrade power','vida_mejora':'Upgrade HP'}[k])} {c[k]}" for k, nombre in
               [('fuerza','Fuerza'), ('vida','Vida'), ('fuerza_mejora','Fuerza de mejora'),
                ('vida_mejora','Vida de mejora')] if c.get(k) is not None]
    if not c.get('caras'):
        valores += [f'{tr(ASPECTOS.get(nombre, nombre), nombre)} ×{cantidad}' for nombre, cantidad in c['aspectos'].items()]
    if valores:
        partes.append(' · '.join(valores))
    for lado, cara in c.get('caras', {}).items():
        iconos = cara['aspectos']
        texto = (tr('aspectos sin verificar','unverified aspects') if iconos is None else
                 ' + '.join(tr(ASPECTOS.get(a,a),a) for a in iconos) or tr('sin aspectos','no aspects'))
        partes.append(f"{tr(lado.capitalize(), 'Front' if lado=='anverso' else 'Back')} · {cara['nombre']} · {texto}")
    for k, zona in c['textos'].items():
        nombre = {'anverso':'Anverso', 'reverso':'Reverso', 'despliegue':'Despliegue',
                  'accion_epica':'Acción épica o pilotaje'}[k]
        nombre = tr(nombre, {'anverso':'Front','reverso':'Back','despliegue':'Deploy','accion_epica':'Epic action or piloting'}[k])
        aviso = tr(' · corregido',' · corrected') if zona['corregido'] else ''
        partes.append(f"**{nombre}{aviso}**  \n{zona['texto']}")
    for nota in c['notas']:
        if nota.get('zona') == 'terminologia':
            partes.append('**Actualización terminológica**  \n' + nota['texto'])
    return '\n\n'.join(partes)


def galeria_suspensiones(grupos, servicio):
    """Los códigos oficiales ya son inequívocos. No interrumpir ni cambiar la carta activa."""
    codigos = list(dict.fromkeys(c for refs in grupos.values() for c in refs))
    if not codigos or not servicio:
        return []
    fichas = {}
    from cartas_swu_db import MAX_CARTAS
    for inicio in range(0, len(codigos), MAX_CARTAS):
        try:
            lote = servicio(codigos[inicio:inicio+MAX_CARTAS])
        except (ErrorMCP, ValueError):
            continue
        for c in lote['fichas'].values():
            fichas[c['codigo_ref']] = visual(c)
    return [dict(fichas[c], formato_swu=formato)
            for formato, refs in grupos.items() for c in refs if c in fichas]
