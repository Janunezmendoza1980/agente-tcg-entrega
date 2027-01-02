
"""
El grafo de LangGraph: aquí está la "inteligencia de control" del asistente.

Flujo de cada turno:

  preparar -> leer_audio -> leer_imagen -> aclarar_mesa -> decidir ─┬─ directo
                                                    ├─ buscar_swu -> elegir_swu
                                                    ├─ reglas (tu CRAG) ──────┤
                                                    ├─ banlist (herramienta) ─┤
                                                    ├─ confirmar -> iniciar   │
                                                    │      -> consultar_inv ──┤
                                                    └─ /estado -> consultar_inv
                                                                              ▼
                                                                   voz -> cerrar -> FIN

Memoria: el estado se guarda en un checkpointer bajo un `thread_id`.
Otro thread_id es otra conversación con su propio estado: no se mezclan.

Regla de oro del estado: solo texto y REFERENCIAS a archivos (rutas), nunca
bytes ni base64.
"""

import operator
import re
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

import config as ajustes
import seleccion_swu
from visor_jc import documentar
import contexto_swu
import vision_swu
import eventos_swu
import control_tcg
from router_mixto import pide_estrategia, decidir_por_reglas
from cliente_mcp_banlist import ErrorMCP
from langchain_core.runnables import RunnableConfig
from herramienta import formatear_banlist
from modelos import ESTADOS_FINALES
from multimodal import ErrorEntrada, limitar_frases
from servicios import RUTAS, Servicios
from seguridad_prompt import MENSAJE_BLOQUEO, MARCA_HISTORIAL, intento_inyeccion
from contexto_cartas import cartas_anteriores, cartas_actuales
from latencia import progreso
from router_mixto import normalizar, mecanica_swu
from idioma_jc import tr

AFIRMATIVOS = {"s", "si", "sí", "y", "yes", "ok", "vale"}
INVESTIGACION_NO_DISPONIBLE = (
    'La investigación web está desactivada o no está configurada para controlar los costes. '
    'Puedo ayudarte con los reglamentos y la banlist disponibles.'
)


class Estado(TypedDict, total=False):
    # ---- memoria de la conversación (persiste entre turnos) ----
    mensajes: Annotated[list, operator.add]
    juego_actual: str | None
    interaction_id: str | None
    investigacion_estado: str | None
    investigaciones_lanzadas: int
    quiere_voz: bool

    # ---- entradas del turno ----
    pregunta: str
    rutas_imagenes: list[str] | None
    ruta_audio: str | None

    # ---- datos del turno ----
    textos_imagenes: list[str]
    texto_audio: str | None
    consulta: str
    ruta: str | None
    origen_router: str | None
    args_herramienta: dict | None
    confirmado: bool
    respuesta: str
    fuentes: list
    fragmentos_validacion: list
    requiere_validacion: bool
    validacion_respuesta: str | None
    advertencias_reglas: list[str]
    ruta_resultado: str | None
    resumen_voz: str | None
    ruta_audio_salida: str | None
    error: str | None
    bloqueado_seguridad: bool
    contexto_cartas: list[dict]
    consulta_resuelta: str
    referencias_swu: list[str]
    lote_swu: dict
    fichas_swu: list[dict]
    galeria_swu: list[dict]
    solo_ficha: bool
    control_swu: dict | None
    observadas_swu: list[dict]
    origenes_swu: list[dict]
    copias_swu: list[dict]
    mesa_swu: bool
    aclaracion_mesa: str
    ambito_evento: str


def _en_curso(estado):
    return bool(estado.get("interaction_id")) and (
        estado.get("investigacion_estado") not in ESTADOS_FINALES
    )


def construir_grafo(s: Servicios, checkpointer=None):

    def investigacion_disponible():
        if control_tcg.web():  # Deep Research no ofrece una cota por llamada.
            return False
        try:
            return callable(s.investigacion_disponible) and s.investigacion_disponible() is True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # NODOS
    # ------------------------------------------------------------------

    def preparar(estado):
        """Reinicia los datos del turno sin modificar la memoria."""

        return {
            "textos_imagenes": [],
            "texto_audio": None,
            "consulta": "",
            "ruta": None,
            "origen_router": None,
            "args_herramienta": None,
            "confirmado": False,
            "respuesta": "",
            "fuentes": [],
            "fragmentos_validacion": [],
            "requiere_validacion": False,
            "validacion_respuesta": None,
            "advertencias_reglas": [],
            "ruta_resultado": None,
            "resumen_voz": None,
            "ruta_audio_salida": None,
            "error": None,
            "bloqueado_seguridad": False,
            "contexto_cartas": [],
            "consulta_resuelta": "",
            "ambito_evento": "",
            "control_swu": None,
            "referencias_swu": [], "lote_swu": {}, "fichas_swu": [], "galeria_swu": [], "solo_ficha": False,
            "observadas_swu": [], "origenes_swu": [], "copias_swu": [],
            "mesa_swu": False, "aclaracion_mesa": "",
        }

    def leer_imagen(estado):
        """Procesa todas las imágenes adjuntadas en el mensaje."""

        if estado.get('error'):
            return {}
        pregunta = ((estado.get('pregunta') or '')+' '+(estado.get('texto_audio') or '')).strip()
        if intento_inyeccion(pregunta):
            return {'bloqueado_seguridad': True, 'error': MENSAJE_BLOQUEO,
                    'respuesta': MENSAJE_BLOQUEO}

        if pide_estrategia(pregunta):
            return {'ruta':'alcance', 'respuesta':contexto_swu.ALCANCE}
        rutas = estado.get("rutas_imagenes") or []

        if not rutas:
            return {"textos_imagenes": []}

        textos, observadas, dudas = [], [], []
        progreso('Identificando las imágenes')
        mesa = False

        try:
            for i, ruta_imagen in enumerate(rutas, start=1):

                escena = s.leer_swu(ruta_imagen, pregunta) if s.leer_swu and s.cartas_swu else None
                if escena and escena.get('bloqueada'):
                    return {'bloqueado_seguridad':True,'error':MENSAJE_BLOQUEO,'respuesta':MENSAJE_BLOQUEO}
                if escena:
                    mesa |= escena['escena']=='mesa'
                    observadas.extend(dict(c, imagen=i, copia=j, alta=escena.get('alta', True))
                                      for j,c in enumerate(escena['cartas'],1))
                    if escena.get('aclaracion'):
                        dudas.append(escena['aclaracion'])
                    texto = vision_swu.describir(escena)
                else:
                    texto = s.leer_imagen(ruta_imagen)
                if intento_inyeccion(texto):
                    return {'bloqueado_seguridad':True,'error':MENSAJE_BLOQUEO,'respuesta':MENSAJE_BLOQUEO}

                textos.append(
                    f"IMAGEN {i}:\n{texto}"
                )

            if mesa and not pregunta:
                dudas = ['¿Qué regla o interacción quieres comprobar en esta mesa?']
            return {"textos_imagenes": textos, 'observadas_swu':observadas,
                    'mesa_swu':mesa, 'aclaracion_mesa':' '.join(dudas)}

        except ErrorEntrada as e:
            return {
                "error": str(e),
                "respuesta": str(e)
            }

    def leer_audio(estado):
        """Procesa el audio adjuntado, si existe."""

        if intento_inyeccion(estado.get('pregunta')) or not estado.get("ruta_audio"):
            return {}

        if not control_tcg.voz_permitida():
            raise control_tcg.Limite("Audio reservado al administrador.")
        progreso('Transcribiendo el audio')
        try:
            return {
                "texto_audio": s.leer_audio(estado["ruta_audio"])
            }

        except ErrorEntrada as e:
            return {
                "error": str(e),
                "respuesta": str(e)
            }

    def aclarar_mesa(estado):
        if not estado.get('aclaracion_mesa'):
            return {}
        dato = interrupt({'tipo':'aclarar_mesa','mensaje':estado['aclaracion_mesa']})
        if not isinstance(dato,str) or not dato.strip() or len(dato)>350 or dato=='cancelar':
            return {'respuesta':tr('Consulta cancelada.', 'Question canceled.')}
        if intento_inyeccion(dato):
            return {'bloqueado_seguridad':True,'error':MENSAJE_BLOQUEO,'respuesta':MENSAJE_BLOQUEO}
        if pide_estrategia(dato):
            return {'ruta':'alcance','respuesta':contexto_swu.ALCANCE}
        aclaracion = estado['aclaracion_mesa']+' '+dato.strip()
        return {'pregunta':((estado.get('pregunta') or '')+'\n'+aclaracion).strip(),
                'aclaracion_mesa':aclaracion}

    def decidir(estado):
        """
        Une pregunta + transcripción + descripciones de TODAS las imágenes
        y elige la ruta de procesamiento.
        """

        pregunta = (estado.get("pregunta") or "").strip()

        partes = [pregunta] if pregunta else []

        if estado.get("texto_audio"):
            partes.append(
                f"[Nota de voz transcrita]\n{estado['texto_audio']}"
            )

        textos_imagenes = estado.get("textos_imagenes") or []

        if textos_imagenes:
            partes.append(
                "[DESCRIPCIÓN DE LAS IMÁGENES ADJUNTAS]\n"
                + "\n\n".join(textos_imagenes)
            )

        consulta = "\n\n".join(partes)

        if intento_inyeccion(consulta):
            return {'consulta': MARCA_HISTORIAL, 'bloqueado_seguridad': True,
                    'ruta': 'seguridad', 'respuesta': MENSAJE_BLOQUEO}

        if not consulta:
            msg = "No he recibido ninguna pregunta, imagen ni audio."

            return {
                "consulta": "",
                "ruta": "error",
                "error": msg,
                "respuesta": msg,
            }

        # Comando de código, sin gastar una llamada al modelo.
        if pregunta.lower() == "/estado":
            return {
                "consulta": consulta,
                "ruta": "estado",
            }

        progreso('Identificando la consulta')
        juegos = s.juegos()

        # Solo utilizar la pregunta del usuario, nunca una etiqueta leída de una imagen.
        texto = (pregunta+' '+(estado.get('texto_audio') or '')).strip()
        recientes = estado.get('mensajes', [])[-2:]
        previa = recientes[0].get('consulta_evento','') if recientes and recientes[0].get('role')=='user' else ''

        def organizado(modelo=False):
            if not texto or eventos_swu.SWU not in juegos:
                return None
            plan = eventos_swu.plan(texto, estado.get('juego_actual'), previa, modelo)
            if not plan:
                return None
            salida = dict(consulta=consulta, ruta='eventos_swu',
                          origen_router='modelo' if modelo else 'reglas')
            if plan == 'preguntar':
                return dict(salida,ambito_evento='preguntar',consulta_resuelta=texto)
            ambito, completa = plan
            return dict(salida,ambito_evento=ambito,consulta_resuelta=completa,
                        juego_actual=eventos_swu.SWU)

        evento = organizado()
        if evento:
            return evento

        previas = contexto_swu.anteriores(estado.get('mensajes')) if s.cartas_swu else []
        if estado.get('mesa_swu'):
            previas = []
        if seleccion_swu.JUEGO in juegos and not textos_imagenes and not estado.get('mesa_swu'):
            from glosario_swu import equivalencia
            termino = equivalencia(consulta, hilo_swu=estado.get('juego_actual') == seleccion_swu.JUEGO)
            if termino:
                return dict(consulta=consulta, ruta='glosario', origen_router='reglas',
                            respuesta=termino, juego_actual=seleccion_swu.JUEGO)
        local = decidir_por_reglas(consulta, juegos)
        if not local and estado.get('juego_actual') == seleccion_swu.JUEGO and not textos_imagenes:
            # Reutilizar el reconocimiento del router cuando el hilo ya identifica el juego.
            if re.search(r'(?i)\b(?:en|in) Twin Suns[? ]*$', consulta):
                contextual = decidir_por_reglas('SWU, ' + consulta, juegos)
                if contextual and contextual.get('ruta') == 'banlist':
                    local = contextual
        if local and (local.get('solo_ficha') or local.get('ruta') == 'banlist'):
            decision = local
        elif (not estado.get('mensajes') and not previas and not textos_imagenes
              and not estado.get('texto_audio') and eventos_swu.SWU in juegos
              and mecanica_swu(consulta)):
            decision = dict(ruta='reglas',juego=eventos_swu.SWU,origen='mecanica')
        elif len(previas)==1 and normalizar(consulta) in (
                'cuantos puntos de vida tiene esa carta', 'que aspectos tiene esa carta',
                'cuanta vida tiene esa unidad', 'que hace esa carta', 'cuanto cuesta esa carta'):
            decision = dict(ruta='reglas',juego=seleccion_swu.JUEGO,indices_swu=[1],
                            origen='reglas',solo_ficha=True)
        elif estado.get('observadas_swu') and not pregunta and not estado.get('texto_audio'):
            decision = dict(ruta='reglas',juego=seleccion_swu.JUEGO,solo_ficha=True)
        else:
            decision = s.decidir(consulta + contexto_swu.para_router(previas),
                                 estado.get("mensajes", [])[-6:], juegos)

        ruta = decision.get("ruta")
        if ruta == 'eventos_swu':
            return organizado(True) or dict(consulta=consulta,ruta='aclarar',origen_router='modelo')
        if ruta == 'alcance':
            return {'ruta':'alcance','consulta':consulta,'respuesta':contexto_swu.ALCANCE}
        if (estado.get('observadas_swu') or (previas and decision.get('indices_swu'))) and ruta in ('reglas','directo','banlist') and decision.get('juego') in (None, seleccion_swu.JUEGO):
            if ruta != 'banlist':
                ruta = 'reglas'
            decision['juego'] = seleccion_swu.JUEGO

        if ruta not in (*RUTAS, "aclarar"):
            ruta = "directo"

        # Una investigación ya en marcha se reutiliza.
        if ruta == "investigar" and _en_curso(estado):
            ruta = "estado"

        cambios = {
            "consulta": consulta,
            "ruta": ruta,
            "origen_router": decision.get("origen"),
        }

        juego = decision.get("juego")

        if juego in juegos:
            cambios["juego_actual"] = juego

        if (ruta in ('reglas','banlist') and s.cartas_swu and
                (juego or estado.get('juego_actual')) == seleccion_swu.JUEGO):
            es_coleccion = False
            if ruta == 'banlist':
                decision = dict(decision, solo_ficha=False)
                from colecciones_swu import coleccion
                try:
                    codigo_set = coleccion(decision.get('carta'))
                    es_coleccion = all(coleccion(ref) == codigo_set for ref in decision.get('cartas_swu') or [])
                except ValueError:
                    pass
            if not es_coleccion:
                cambios.update(contexto_swu.resolver(estado,decision,previas))

        if ruta == "banlist":
            cambios["args_herramienta"] = {
                "juego": juego or estado.get("juego_actual"),
                "carta": decision.get("carta") or None,
                "formato": decision.get("formato") or None,
            }

        return cambios

    def directo(estado):
        progreso('Preparando la respuesta')
        return {
            "respuesta": s.responder(
                estado["consulta"],
                estado.get("mensajes", [])[-6:],
            )
        }

    def aclarar(estado):
        if estado.get('origen_router') == 'error_tecnico':
            return {'respuesta':tr('El servicio de clasificación no responde. Vuelve a intentarlo en unos segundos.', 'The routing service is unavailable. Try again shortly.')}
        return {"respuesta": tr('No he podido determinar cómo atender tu consulta. ¿Puedes reformularla e indicar el juego?', 'Please rephrase your question and specify the game.')}

    def reglas(estado):
        from clientes import error_transitorio
        import psycopg2
        try:
            return resolver_reglas(estado)
        except Exception as error:
            if not (error_transitorio(error) or isinstance(error, (psycopg2.OperationalError, psycopg2.InterfaceError))):
                raise
            mensaje = tr('No se ha podido completar la consulta por un problema técnico. Vuelve a intentarlo.', 'A technical issue prevented an answer. Please try again.')
            return {'respuesta':mensaje, 'error':mensaje}

    def juego_organizado(estado):
        if estado['ambito_evento'] == 'preguntar':
            return dict(respuesta=tr('¿De qué juego es el evento? Para Star Wars Unlimited puedes responder «SWU».', 'Which game is the event for? For Star Wars Unlimited, enter “SWU”.'))
        if not s.eventos_swu:
            return dict(respuesta=tr('No tengo disponibles las normas de juego organizado de SWU.', 'SWU organized play rules are unavailable.'))
        try:
            res = s.eventos_swu(estado['consulta_resuelta'], estado['ambito_evento'])
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning('Juego organizado no disponible (%s)', type(exc).__name__)
            return dict(respuesta=tr('No he podido consultar las normas de juego organizado de SWU. Vuelve a intentarlo o consulta al juez del evento.', 'Unable to check SWU organized play rules. Please try again.'), error='consulta_eventos')
        return dict(respuesta=res.respuesta,fuentes=documentar(res),fragmentos_validacion=res.fragmentos,
                    requiere_validacion=res.estado=='suficiente')

    def resolver_reglas(estado):
        actuales = cartas_actuales(estado.get('textos_imagenes'))
        fichas = estado.get('fichas_swu') or []
        catalogo = [{'id': c['codigo_ref'], 'origen': 'catalogo_swu', 'contenido': c}
                    for c in fichas]
        anteriores = [] if catalogo or estado.get('mesa_swu') else cartas_anteriores(estado.get('mensajes'))
        for i, copia in enumerate(estado.get('copias_swu', []),1):
            if copia.get('situacion'):
                actuales.append({'id':f'copia-{i}', 'origen':'observacion_swu',
                                 'contenido':f"{copia['codigo']} · {copia['situacion']}"})
        pregunta = (estado.get('pregunta') or '').strip()
        if estado.get('texto_audio'):
            pregunta = (pregunta + '\n' + estado['texto_audio']).strip()
        seleccion = []
        busqueda = pregunta or estado['consulta']
        if anteriores and s.contextualizar is not None:
            try:
                decision = s.contextualizar(pregunta, actuales, anteriores)
                if decision['aclaracion']:
                    return {'respuesta': tr('No tengo claro a qué carta o versión te refieres. ¿Puedes indicar su nombre o volver a adjuntar la imagen?', 'Which card or version do you mean? Provide its name or attach the image again.'),
                            'contexto_cartas': [], 'consulta_resuelta': ''}
                por_id = {c['id']:c for c in anteriores}
                ids = decision['ids']
                if any(i not in por_id for i in ids) or len(ids) != len(set(ids)):
                    raise ValueError('Referencias de cartas no válidas.')
                seleccion = [por_id[i] for i in ids]
                busqueda = decision['consulta_busqueda']
            except Exception:
                return {'respuesta': tr('No he podido determinar con seguridad qué cartas anteriores necesitas. Indica sus nombres o vuelve a adjuntar las imágenes.', 'Please name the previous cards or attach the images again.'),
                        'contexto_cartas': [], 'consulta_resuelta': ''}
        referencia = re.search(r'\b(?:ese|esa|esos|esas)\s+\w+|\b(?:carta|unidad|piloto|nave)\s+(?:anterior|de antes)\b', pregunta, re.I)
        if referencia and not actuales and not seleccion and not catalogo:
            return {'respuesta': tr('No tengo claro a qué carta o versión te refieres. ¿Puedes indicar su nombre o volver a adjuntar la imagen?', 'Which card or version do you mean? Provide its name or attach the image again.'),
                    'contexto_cartas': [], 'consulta_resuelta': ''}
        cartas = actuales + seleccion + catalogo
        if cartas:
            # La reformulación orienta la búsqueda; las imágenes originales son
            # la evidencia para sus atributos, no el texto generado por el router.
            if not seleccion:
                # Mantener el comportamiento previo para imágenes del turno actual.
                busqueda = estado['consulta']
            if catalogo:
                habilidades = [z['texto'] for c in fichas for z in c['textos'].values()]
                busqueda += '\n' + '\n'.join(habilidades)[:2500]
            res = s.reglas(pregunta or estado['consulta'], estado.get('juego_actual'), busqueda, cartas)
        else:
            res = s.reglas(estado['consulta'], estado.get('juego_actual'))

        if res.estado == "ambiguo":
            opciones = ", ".join(res.candidatos) or "(sin candidatos)"

            return {
                "respuesta": (
                    "No tengo claro de qué juego hablas. ¿Es uno de estos? "
                    f"{opciones}. Dímelo y repito la consulta."
                )
            }

        respuesta = res.respuesta

        if res.estado == "insuficiente":
            respuesta = tr(respuesta, "The available rules do not provide enough evidence for an answer.")
            if investigacion_disponible():
                respuesta += tr(
                    " Si quieres, pídeme que lo investigue en la web: es una "
                    "investigación real, tarda varios minutos y consume presupuesto.", " You can request web research. It takes several minutes and consumes budget."
                )
            else:
                respuesta += tr(" La investigación web está desactivada para controlar los costes.", " Web research is disabled for cost control.")

        return {
            "respuesta": respuesta,
            "fuentes": documentar(res) + seleccion_swu.fuentes(fichas),
            "fragmentos_validacion": res.fragmentos,
            "control_swu": res.control_swu,
            "requiere_validacion": res.estado in ("suficiente", "parcial"),
            "advertencias_reglas": res.advertencias,
            "juego_actual": res.juego or estado.get("juego_actual"),
            "contexto_cartas": cartas,
            "consulta_resuelta": busqueda,
        }

    def validar_respuesta(estado):
        """No muestra afirmaciones cuya comprobación falle o no sea concluyente."""
        if not estado.get("requiere_validacion"):
            advertencias = estado.get('advertencias_reglas') or []
            return {"validacion_respuesta": "omitida", "fragmentos_validacion": [],
                    "respuesta": estado.get('respuesta', '') + ('\n\n' + ' '.join(advertencias) if advertencias else '')}
        progreso('Verificando la respuesta')
        try:
            fragmentos = estado.get("fragmentos_validacion") or []
            if estado.get('control_swu') is not None and s.validar_swu:
                texto, verificacion = s.validar_swu(
                    estado['consulta'], estado['respuesta'], fragmentos,
                    estado.get('contexto_cartas', []), estado['control_swu'])
                if texto and verificacion in ('respaldada','corregida'):
                    avisos = estado.get('advertencias_reglas') or []
                    return {'respuesta':texto + ('\n\n'+' '.join(avisos) if avisos else ''),
                            'validacion_respuesta':verificacion, 'fragmentos_validacion':[], 'control_swu':None}
                return {'respuesta':tr('No he podido verificar la conclusión con las fuentes disponibles. ¿Puedes precisar la interacción o el estado de la partida?', 'I could not verify the conclusion against the available sources. Can you clarify the interaction or board state?'),
                        'validacion_respuesta':'no_respaldada', 'fuentes':[], 'fragmentos_validacion':[],
                        'control_swu':None}
            evidencias_cartas = [{'fuente': {'tipo': 'catalogo_swu' if c['origen'] == 'catalogo_swu' else 'imagen_usuario',
                                             'id': c['id'], 'origen': c['origen']},
                                   'contenido': c['contenido']} for c in estado.get('contexto_cartas', [])]
            respaldada = bool(fragmentos) and s.validar_respuesta(
                estado["consulta_resuelta"] if estado.get('ambito_evento') else estado["consulta"],
                estado.get("respuesta", ""), fragmentos + evidencias_cartas
            ) is True
            estado_validacion = "respaldada" if respaldada else "no_respaldada"
        except Exception:
            respaldada = False
            estado_validacion = "error"
        if respaldada:
            advertencias = estado.get('advertencias_reglas') or []
            return {"validacion_respuesta": estado_validacion, "fragmentos_validacion": [],
                    'respuesta': estado.get('respuesta', '') + ('\n\n' + ' '.join(advertencias) if advertencias else '')}
        mensaje = (tr('No he podido completar la validación por un problema técnico. Espera unos segundos y vuelve a intentarlo.', 'A technical error interrupted verification. Please try again shortly.')
                   if estado_validacion == 'error' else
                   tr('No he podido verificar la respuesta con los fragmentos del reglamento. Reformula la pregunta o consulta la fuente original.', 'I could not verify the answer against the rules. Rephrase your question or consult the original source.'))
        return {
            "respuesta": mensaje,
            "fuentes": [],
            "validacion_respuesta": estado_validacion,
            "fragmentos_validacion": [],
        }

    def banlist(estado):
        if estado['args_herramienta'].get('juego') == 'star_wars_unlimited' and re.search(
                r'\b(?:20\d\d|pr[oó]xima|siguiente|despu[eé]s|antes|next|after|before|future|futura|rotar[aá]|tras la rotaci[oó]n)\b',
                estado.get('consulta',''), re.I):
            from legalidad_swu import FECHA, URL
            return {'respuesta': tr('Solo puedo confirmar la situación de la fecha de consulta. No puedo extrapolarla a otra fecha.',
                                    'I can only confirm the snapshot date. I cannot infer legality on another date.') + f' [FFG · {FECHA}]({URL})'}
        progreso('Consultando la lista de restricciones')
        try:
            args = estado["args_herramienta"]
            fichas = estado.get("fichas_swu") or []
            if args["juego"] == seleccion_swu.JUEGO and fichas:
                respuestas = []
                fechas = {}
                for ficha in fichas:
                    resultado = s.banlist(dict(args, carta=ficha["codigo_ref"]))
                    fechas.update(resultado.get('fechas_swu', {}))
                    respuestas.append(seleccion_swu.titulo(ficha) + " · " + formatear_banlist(resultado))
                fuentes = seleccion_swu.fuentes(fichas)
                from legalidad_swu import FECHA_GUIA, TWIN
                if fechas.get(TWIN) == FECHA_GUIA:
                    fuentes.extend(eventos_swu.fuente_twin_suns())
                return dict(respuesta="\n\n".join(respuestas), fuentes=fuentes)
            resultado = s.banlist(args)
            salida = {"respuesta": formatear_banlist(resultado)}
            if args["juego"] == seleccion_swu.JUEGO:
                from legalidad_swu import FECHA_GUIA, TWIN
                if resultado.get('fechas_swu', {}).get(TWIN) == FECHA_GUIA:
                    salida['fuentes'] = eventos_swu.fuente_twin_suns()
                grupos = resultado.get('suspendidas_swu', {})
                if grupos:
                    galeria = seleccion_swu.galeria_suspensiones(grupos, s.cartas_swu)
                    salida['galeria_swu'] = galeria
                    if len(galeria) < sum(map(len, grupos.values())):
                        salida['respuesta'] += tr('\n\nFaltan imágenes del catálogo.', '\n\nSome catalog images are unavailable.')
            return salida

        except ValueError:
            return {
                "respuesta": (
                    "Para consultar la banlist necesito el juego (por ejemplo "
                    "magic_the_gathering, pokemon_tcg o disney_lorcana) y el nombre "
                    "de la carta. ¿Me los indicas?"
                )
            }
        except ErrorMCP:
            return {"respuesta": tr('Ahora no puedo consultar la banlist. Inténtalo de nuevo más tarde.', 'Card restrictions are unavailable. Try again later.')}

    def confirmar(estado):
        """Pausa el grafo y pide permiso humano antes de gastar."""

        if not investigacion_disponible():
            return {'confirmado': False, 'respuesta': INVESTIGACION_NO_DISPONIBLE}

        lanzadas = estado.get("investigaciones_lanzadas", 0)

        if lanzadas >= ajustes.MAX_INVESTIGACIONES_POR_HILO:
            return {
                "confirmado": False,
                "respuesta": (
                    "En esta conversación ya se lanzó el máximo de investigaciones "
                    f"({ajustes.MAX_INVESTIGACIONES_POR_HILO}). "
                    f"Id: {estado.get('interaction_id')}. "
                    "Escribe /estado para ver su resultado."
                ),
            }

        decision = interrupt(
            {
                "tipo": "confirmar_investigacion",
                "mensaje": (
                    tr("Esto lanza una investigación real con Gemini Deep Research: "
                    "puede tardar varios minutos y consume presupuesto. "
                    "¿Continuar? (s/n)", "Gemini Deep Research may take several minutes and consumes budget. Continue?")
                ),
            }
        )

        if str(decision).strip().lower() in AFIRMATIVOS:
            return {"confirmado": True}

        return {
            "confirmado": False,
            "respuesta": tr('De acuerdo, no lanzo la investigación.', 'Research canceled.'),
        }

    def iniciar_investigacion(estado):
        if _en_curso(estado):
            return {}

        if not investigacion_disponible():
            return {'error': INVESTIGACION_NO_DISPONIBLE, 'respuesta': INVESTIGACION_NO_DISPONIBLE}

        try:
            id_interaccion = s.investigacion_iniciar(
                estado["consulta"],
                estado.get("juego_actual"),
            )

        except Exception as error:
            msg = (
                "No he podido lanzar la investigación y NO se ha creado ninguna "
                f"({str(error)[:500]}). Puedes volver a pedirla más tarde."
            )

            return {
                "error": msg,
                "respuesta": msg,
            }

        return {
            "interaction_id": id_interaccion,
            "investigacion_estado": "in_progress",
            "investigaciones_lanzadas": (
                estado.get("investigaciones_lanzadas", 0) + 1
            ),
        }

    def consultar_investigacion(estado):
        id_interaccion = estado.get("interaction_id")

        if not id_interaccion:
            return {
                "respuesta": (
                    "No hay ninguna investigación lanzada en esta conversación."
                )
            }

        if not investigacion_disponible():
            return {'respuesta': INVESTIGACION_NO_DISPONIBLE}

        est = s.investigacion_esperar(id_interaccion)

        if est.estado == "completed":
            return {
                "investigacion_estado": "completed",
                "respuesta": est.texto or "La investigación terminó sin texto.",
                "fuentes": est.fuentes,
                "ruta_resultado": est.ruta_resultado,
            }

        if est.estado == "timeout":
            return {
                "investigacion_estado": "in_progress",
                "respuesta": (
                    f"La investigación {id_interaccion} sigue en curso. "
                    "He dejado de consultar por ahora (eso no la cancela). "
                    "Escribe /estado para seguir consultando LA MISMA."
                ),
            }

        detalle = "; ".join(est.errores) or est.estado

        return {
            "investigacion_estado": est.estado,
            "respuesta": (
                f"La investigación {id_interaccion} terminó con estado "
                f"«{est.estado}»: {detalle}"
            ),
        }

    def voz(estado, config: RunnableConfig):
        """Resume en ≤3 frases y las convierte en audio si está activado."""

        if (
            not control_tcg.voz_permitida()
            or not estado.get("quiere_voz")
            or not estado.get("respuesta")
            or estado.get("error")
        ):
            return {}

        progreso('Preparando el audio')
        try:
            resumen = limitar_frases(
                s.resumir(estado["respuesta"])
            )

            hilo = config["configurable"]["thread_id"]
            turno = len(estado.get("mensajes", [])) // 2 + 1

            destino = (
                ajustes.DIR_SALIDAS / f"{hilo}_turno{turno}.wav"
            )

            ruta = s.voz(resumen, Path(destino))

            return {
                "resumen_voz": resumen,
                "ruta_audio_salida": str(ruta),
            }

        except Exception as e:
            return {
                "resumen_voz": None,
                "respuesta": (
                    estado["respuesta"]
                    + f"\n(No he podido generar el audio: {e})"
                ),
            }

    def cerrar(estado):
        """Guarda el turno en la memoria de la conversación."""

        usuario = MARCA_HISTORIAL if estado.get('bloqueado_seguridad') else (
            estado.get("consulta")
            or estado.get("pregunta")
            or ""
        )

        imagenes = estado.get('textos_imagenes') or []
        usuario_mensaje = {"role": "user", "content": usuario}
        if estado.get('ambito_evento') and not estado.get('bloqueado_seguridad'):
            usuario_mensaje['consulta_evento'] = estado['consulta_resuelta'][:800]
        if estado.get('juego_actual'):
            usuario_mensaje['juego_carta']=estado['juego_actual']
        if estado.get('copias_swu'):
            usuario_mensaje['copias_swu']=estado['copias_swu']
            usuario_mensaje['imagenes_descritas'] = []
        if estado.get('mesa_swu'):
            usuario_mensaje['mesa_swu']=True
        if imagenes and not estado.get('bloqueado_seguridad'):
            usuario_mensaje['imagenes_descritas'] = imagenes
        respuesta = estado.get('respuesta', '')
        if respuesta == MENSAJE_BLOQUEO:
            respuesta = tr(respuesta, 'I can help with card rules, but cannot reveal or change internal instructions.')
        elif respuesta == contexto_swu.ALCANCE:
            respuesta = tr(respuesta, 'I can clarify legal actions, effect timing and damage. I do not recommend plays.')
        elif respuesta == INVESTIGACION_NO_DISPONIBLE:
            respuesta = tr(respuesta, 'Web research is disabled for cost control. I can check the available rules and restrictions.')
        return {
            'respuesta': respuesta,
            "mensajes": [
                usuario_mensaje,
                {
                    "role": "assistant",
                    "content": respuesta,
                },
            ]
        }

    # ------------------------------------------------------------------
    # ARISTAS CONDICIONALES
    # ------------------------------------------------------------------

    def tras_entradas(estado):
        return "cerrar" if estado.get("error") or estado.get("respuesta") else "decidir"

    def segun_ruta(estado):
        if estado.get('referencias_swu'):
            return 'buscar_swu'
        return {
            "seguridad": "cerrar",
            "directo": "directo",
            "aclarar": "aclarar",
            "reglas": "reglas",
            "eventos_swu": "eventos_swu",
            "banlist": "banlist",
            "investigar": "confirmar",
            "estado": "consultar_investigacion",
        }.get(estado.get("ruta"), "cerrar")

    def tras_confirmar(estado):
        return (
            "iniciar_investigacion"
            if estado.get("confirmado")
            else "voz"
        )

    def tras_iniciar(estado):
        return (
            "voz"
            if estado.get("error")
            else "consultar_investigacion"
        )

    # ------------------------------------------------------------------
    # MONTAJE
    # ------------------------------------------------------------------

    g = StateGraph(Estado)

    for nombre, nodo in [
        ("preparar", preparar),
        ("leer_imagen", leer_imagen),
        ("leer_audio", leer_audio),
        ("aclarar_mesa", aclarar_mesa),
        ("decidir", decidir),
        ("directo", directo),
        ("aclarar", aclarar),
        ("buscar_swu", lambda estado: seleccion_swu.buscar(estado, s.cartas_swu, s.releer_swu)),
        ("elegir_swu", lambda estado: seleccion_swu.elegir(estado, s.cartas_swu)),
        ("reglas", reglas),
        ("eventos_swu", juego_organizado),
        ("validar_respuesta", validar_respuesta),
        ("banlist", banlist),
        ("confirmar", confirmar),
        ("iniciar_investigacion", iniciar_investigacion),
        ("consultar_investigacion", consultar_investigacion),
        ("voz", voz),
        ("cerrar", cerrar),
    ]:
        g.add_node(nombre, nodo)

    g.add_edge(START, "preparar")
    g.add_edge("preparar", "leer_audio")
    g.add_edge("leer_audio", "leer_imagen")
    g.add_edge("leer_imagen", "aclarar_mesa")

    g.add_conditional_edges(
        "aclarar_mesa",
        tras_entradas,
        ["decidir", "cerrar"],
    )

    g.add_conditional_edges(
        "decidir",
        segun_ruta,
        [
            "directo",
            "aclarar",
            "buscar_swu",
            "reglas",
            "eventos_swu",
            "banlist",
            "confirmar",
            "consultar_investigacion",
            "cerrar",
        ],
    )

    g.add_conditional_edges(
        "confirmar",
        tras_confirmar,
        ["iniciar_investigacion", "voz"],
    )

    g.add_conditional_edges(
        "iniciar_investigacion",
        tras_iniciar,
        ["voz", "consultar_investigacion"],
    )

    for destino in (
        "directo",
        "aclarar",
        "banlist",
        "consultar_investigacion",
    ):
        g.add_edge(destino, "voz")

    g.add_conditional_edges("buscar_swu", lambda e: "voz" if e["respuesta"] else "elegir_swu",
                            ["voz", "elegir_swu"])
    g.add_conditional_edges("elegir_swu", lambda e: "voz" if e["respuesta"] else e["ruta"],
                            ["voz", "reglas", "banlist"])
    g.add_edge("reglas", "validar_respuesta")
    g.add_edge("eventos_swu", "validar_respuesta")
    g.add_edge("validar_respuesta", "voz")

    g.add_edge("voz", "cerrar")
    g.add_edge("cerrar", END)

    return g.compile(checkpointer=checkpointer)
