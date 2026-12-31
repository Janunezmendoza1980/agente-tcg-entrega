"""Referencias del hilo y observaciones de una fotografía, separadas por copia."""
from router_mixto import normalizar
from vision_swu import referencia
JUEGO = 'star_wars_unlimited'

ALCANCE = ('Puedo aclarar la legalidad de una acción, el orden de los efectos o cómo se aplica el daño. '
           '¿Qué interacción concreta quieres comprobar?')


def anteriores(mensajes):
    grupos = []
    for m in reversed((mensajes or [])[-20:]):
        if m.get('role') != 'user':
            continue
        if m.get('juego_carta') not in (None, JUEGO):
            break
        if m.get('copias_swu'):
            grupos.insert(0, [c for c in m['copias_swu'] if not c.get('reutilizada')])
        if m.get('mesa_swu'):
            break
    return [c for grupo in grupos for c in grupo][-12:]


def para_router(previas):
    if not previas:
        return ''
    return '\nReferencias previas SWU (solo para indices_swu):\n' + '\n'.join(
        f"{i}. {c['titulo']} ({c['codigo']}) {c.get('situacion','')}"
        for i,c in enumerate(previas,1))


def resolver(estado, decision, previas):
    observadas = estado.get('observadas_swu', [])
    refs = [referencia(c) for c in observadas]
    copias = [dict(c) for c in observadas]
    indices = [] if estado.get('mesa_swu') or (observadas and not previas) else (decision.get('indices_swu') or [])
    if any(i < 1 or i > len(previas) for i in indices):
        return {'ruta':'error','respuesta':'¿Puedes precisar a qué cartas anteriores te refieres?'}
    for i in indices:
        c = previas[i-1]
        refs.append(c['uid'])
        copias.append({'previa':c})
    explicitas = decision.get('cartas_swu') or []
    if not refs and not explicitas and decision.get('carta'):
        explicitas = [decision['carta']]
    pregunta = normalizar((estado.get('pregunta') or '')+' '+(estado.get('texto_audio') or ''))
    from colecciones_swu import recuperar_filtro
    for nombre in explicitas:
        clave = normalizar(nombre)
        if not clave or clave in [normalizar(r) for r in refs]:
            continue
        if refs and (clave not in pregunta or any(clave in normalizar(
                c.get('nombre','')+' '+c.get('subtitulo','')+' '+c.get('previa',{}).get('titulo',''))
                for c in copias)):
            continue
        refs.append(recuperar_filtro(nombre, estado.get('pregunta') or estado.get('texto_audio') or ''))
        copias.append({})
    if len(refs)>12:
        return {'ruta':'error','respuesta':'Acota la duda a un máximo de doce cartas por consulta.'}
    solo = decision.get('solo_ficha') is True and not estado.get('mesa_swu')
    return {'referencias_swu':refs, 'origenes_swu':copias, 'solo_ficha':solo}


def guardar(estado, ids, fichas):
    salida = []
    for i, uid in enumerate(ids):
        c = fichas[uid]
        datos = estado['origenes_swu'][i]
        if 'previa' in datos:
            salida.append(dict(datos['previa'], reutilizada=True))
            continue
        situacion = ', '.join(f'{k}={v}' for k,v in datos.items()
                             if k not in ('nombre','subtitulo','codigo','tipo','alta','rasgos',
                                          'aspectos','coste','fuerza','vida'))
        if datos and estado.get('aclaracion_mesa'):
            situacion += ' · Aclaración de la escena: ' + estado['aclaracion_mesa']
        salida.append(dict(uid=uid, codigo=c['codigo_ref'], titulo=' '.join(
            v for v in (c['nombre'],c.get('subtitulo')) if v), situacion=situacion))
    return salida
