
"""
El grafo de LangGraph: aquí está la "inteligencia de control" del asistente.

Flujo de cada turno:

  preparar -> leer_imagen -> leer_audio -> decidir ─┬─ directo ───────────────┐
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
from cliente_mcp_banlist import ErrorMCP
from langchain_core.runnables import RunnableConfig
from herramienta import formatear_banlist
from modelos import ESTADOS_FINALES
from multimodal import ErrorEntrada, limitar_frases
from servicios import RUTAS, Servicios
from seguridad_prompt import MENSAJE_BLOQUEO, MARCA_HISTORIAL, intento_inyeccion
from contexto_cartas import cartas_anteriores, cartas_actuales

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


def _en_curso(estado):
    return bool(estado.get("interaction_id")) and (
        estado.get("investigacion_estado") not in ESTADOS_FINALES
    )


def construir_grafo(s: Servicios, checkpointer=None):

    def investigacion_disponible():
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
        }

    def leer_imagen(estado):
        """Procesa todas las imágenes adjuntadas en el mensaje."""

        if intento_inyeccion(estado.get('pregunta', '')):
            return {'bloqueado_seguridad': True, 'error': MENSAJE_BLOQUEO,
                    'respuesta': MENSAJE_BLOQUEO}

        rutas = estado.get("rutas_imagenes") or []

        if not rutas:
            return {"textos_imagenes": []}

        textos = []

        try:
            for i, ruta_imagen in enumerate(rutas, start=1):

                texto = s.leer_imagen(ruta_imagen)

                textos.append(
                    f"IMAGEN {i}:\n{texto}"
                )

            return {
                "textos_imagenes": textos
            }

        except ErrorEntrada as e:
            return {
                "error": str(e),
                "respuesta": str(e)
            }

    def leer_audio(estado):
        """Procesa el audio adjuntado, si existe."""

        if estado.get("error") or not estado.get("ruta_audio"):
            return {}

        try:
            return {
                "texto_audio": s.leer_audio(estado["ruta_audio"])
            }

        except ErrorEntrada as e:
            return {
                "error": str(e),
                "respuesta": str(e)
            }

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

        juegos = s.juegos()

        decision = s.decidir(
            consulta,
            estado.get("mensajes", [])[-6:],
            juegos,
        )

        ruta = decision.get("ruta")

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

        if ruta == "banlist":
            cambios["args_herramienta"] = {
                "juego": juego or estado.get("juego_actual"),
                "carta": decision.get("carta") or None,
                "formato": decision.get("formato") or None,
            }

        return cambios

    def directo(estado):
        return {
            "respuesta": s.responder(
                estado["consulta"],
                estado.get("mensajes", [])[-6:],
            )
        }

    def aclarar(estado):
        return {"respuesta": "No he podido determinar cómo atender tu consulta. ¿Puedes reformularla e indicar el juego?"}

    def reglas(estado):
        actuales = cartas_actuales(estado.get('textos_imagenes'))
        anteriores = cartas_anteriores(estado.get('mensajes'))
        pregunta = (estado.get('pregunta') or '').strip()
        if estado.get('texto_audio'):
            pregunta = (pregunta + '\n' + estado['texto_audio']).strip()
        seleccion = []
        busqueda = pregunta or estado['consulta']
        if anteriores and s.contextualizar is not None:
            try:
                decision = s.contextualizar(pregunta, actuales, anteriores)
                if decision['aclaracion']:
                    return {'respuesta': 'No tengo claro a qué carta o versión te refieres. ¿Puedes indicar su nombre o volver a adjuntar la imagen?',
                            'contexto_cartas': [], 'consulta_resuelta': ''}
                por_id = {c['id']:c for c in anteriores}
                ids = decision['ids']
                if any(i not in por_id for i in ids) or len(ids) != len(set(ids)):
                    raise ValueError('Referencias de cartas no válidas.')
                seleccion = [por_id[i] for i in ids]
                busqueda = decision['consulta_busqueda']
            except Exception:
                return {'respuesta': 'No he podido determinar con seguridad qué cartas anteriores necesitas. Indica sus nombres o vuelve a adjuntar las imágenes.',
                        'contexto_cartas': [], 'consulta_resuelta': ''}
        referencia = re.search(r'\b(?:ese|esa|esos|esas)\s+\w+|\b(?:carta|unidad|piloto|nave)\s+(?:anterior|de antes)\b', pregunta, re.I)
        if referencia and not actuales and not seleccion:
            return {'respuesta': 'No tengo claro a qué carta o versión te refieres. ¿Puedes indicar su nombre o volver a adjuntar la imagen?',
                    'contexto_cartas': [], 'consulta_resuelta': ''}
        cartas = actuales + seleccion
        if cartas:
            # La reformulación orienta la búsqueda; las imágenes originales son
            # la evidencia para sus atributos, no el texto generado por el router.
            if not seleccion:
                # Mantener el comportamiento previo para imágenes del turno actual.
                busqueda = estado['consulta']
            res = s.reglas(pregunta, estado.get('juego_actual'), busqueda, cartas)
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
            if investigacion_disponible():
                respuesta += (
                    " Si quieres, pídeme que lo investigue en la web: es una "
                    "investigación real, tarda varios minutos y consume presupuesto."
                )
            else:
                respuesta += " La investigación web está desactivada para controlar los costes."

        return {
            "respuesta": respuesta,
            "fuentes": res.fuentes,
            "fragmentos_validacion": res.fragmentos,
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
        try:
            fragmentos = estado.get("fragmentos_validacion") or []
            evidencias_imagen = [{'fuente': {'tipo': 'imagen_usuario', 'id': c['id'], 'origen': c['origen']},
                                   'contenido': c['contenido']} for c in estado.get('contexto_cartas', [])]
            respaldada = bool(fragmentos) and s.validar_respuesta(
                estado["consulta"], estado.get("respuesta", ""), fragmentos + evidencias_imagen
            ) is True
            estado_validacion = "respaldada" if respaldada else "no_respaldada"
        except Exception:
            respaldada = False
            estado_validacion = "error"
        if respaldada:
            advertencias = estado.get('advertencias_reglas') or []
            return {"validacion_respuesta": estado_validacion, "fragmentos_validacion": [],
                    "respuesta": estado.get('respuesta', '') + ('\n\n' + ' '.join(advertencias) if advertencias else '')}
        mensaje = ("No he podido completar la validación por un problema técnico. "
                   "Espera unos segundos y vuelve a intentarlo."
                   if estado_validacion == "error" else
                   "No he podido verificar la respuesta con los fragmentos del reglamento. "
                   "Reformula la pregunta o consulta la fuente original.")
        return {
            "respuesta": mensaje,
            "fuentes": [],
            "validacion_respuesta": estado_validacion,
            "fragmentos_validacion": [],
        }

    def banlist(estado):
        try:
            return {
                "respuesta": formatear_banlist(
                    s.banlist(estado["args_herramienta"])
                )
            }

        except ValueError:
            return {
                "respuesta": (
                    "Para consultar la banlist necesito el juego (por ejemplo "
                    "magic_the_gathering, pokemon_tcg o disney_lorcana) y el nombre "
                    "de la carta. ¿Me los indicas?"
                )
            }
        except ErrorMCP:
            return {"respuesta": "Ahora no puedo consultar la banlist. Inténtalo de nuevo más tarde."}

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
                    "Esto lanza una investigación real con Gemini Deep Research: "
                    "puede tardar varios minutos y consume presupuesto. "
                    "¿Continuar? (s/n)"
                ),
            }
        )

        if str(decision).strip().lower() in AFIRMATIVOS:
            return {"confirmado": True}

        return {
            "confirmado": False,
            "respuesta": "De acuerdo, no lanzo la investigación.",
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
            not estado.get("quiere_voz")
            or not estado.get("respuesta")
            or estado.get("error")
        ):
            return {}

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
        if imagenes and not estado.get('bloqueado_seguridad'):
            usuario_mensaje['imagenes_descritas'] = imagenes
        return {
            "mensajes": [
                usuario_mensaje,
                {
                    "role": "assistant",
                    "content": estado.get("respuesta", ""),
                },
            ]
        }

    # ------------------------------------------------------------------
    # ARISTAS CONDICIONALES
    # ------------------------------------------------------------------

    def tras_entradas(estado):
        return "cerrar" if estado.get("error") else "decidir"

    def segun_ruta(estado):
        return {
            "seguridad": "cerrar",
            "directo": "directo",
            "aclarar": "aclarar",
            "reglas": "reglas",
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
        ("decidir", decidir),
        ("directo", directo),
        ("aclarar", aclarar),
        ("reglas", reglas),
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
    g.add_edge("preparar", "leer_imagen")
    g.add_edge("leer_imagen", "leer_audio")

    g.add_conditional_edges(
        "leer_audio",
        tras_entradas,
        ["decidir", "cerrar"],
    )

    g.add_conditional_edges(
        "decidir",
        segun_ruta,
        [
            "directo",
            "aclarar",
            "reglas",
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

    g.add_edge("reglas", "validar_respuesta")
    g.add_edge("validar_respuesta", "voz")

    g.add_edge("voz", "cerrar")
    g.add_edge("cerrar", END)

    return g.compile(checkpointer=checkpointer)
