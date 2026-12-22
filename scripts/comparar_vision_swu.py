"""Comparación emparejada de dos directorios confiables del proyecto, en procesos separados."""
import argparse
from dataclasses import asdict
import hashlib
import json
import logging
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

PREGUNTAS = [
    ('LOF-015', '¿Qué pasa si mi rival prepara una unidad mientras este líder está desplegado?'),
    ('HMW-108', '¿Qué cartas pierden el rasgo que nombro al atacar y hasta cuándo?'),
    ('ASH-230', '¿Puedo vincular esta mejora a una unidad espacial?'),
    ('HMW-182', 'Si tiene 4 daños y uso su habilidad al atacar, ¿sobrevive?'),
    ('SHD-082', '¿Puedo darle la ficha de Experiencia a esta misma unidad cuando la juego?'),
    ('SOR-087', '¿Cuántas cartas miro y qué límite de coste tiene la unidad que puedo jugar gratis?'),
    ('SHD-194', '¿Qué pasa al final de la fase con el vehículo jugado con este evento?'),
    ('varias', '¿Puedo jugar gratis la unidad de la derecha con la habilidad de la izquierda?'),
    ('mesa', 'Según los daños visibles, ¿qué unidades están derrotadas? Distingue las posiciones.'),
]


def turno(raiz, entorno, imagen, pregunta, etiqueta, destino):
    from dotenv import load_dotenv
    load_dotenv(entorno)
    sys.path.insert(0, str(raiz))
    logging.disable(logging.WARNING)
    import config
    import consumo
    from langgraph.checkpoint.memory import InMemorySaver
    from langfuse import get_client
    from grafo import construir_grafo
    from servicios import servicios_reales
    from observabilidad import invocar
    assert config.USAR_VERTEX and config.MODELO_GENERATIVO == config.MULTIMODAL_MODEL_ID == 'gemini-3.5-flash'
    cli = get_client()
    cfg = {'configurable': {'thread_id': 'vision-swu-' + uuid4().hex}}
    consumo.registro.nuevo_turno()
    with cli.start_as_current_observation(name='SWU-vision-' + etiqueta) as span:
        inicio = time.monotonic()
        try:
            grafo = construir_grafo(servicios_reales(), InMemorySaver())
            r = invocar(grafo, dict(pregunta='En Star Wars Unlimited, ' + pregunta, rutas_imagenes=[str(imagen)],
                                    ruta_audio=None, quiere_voz=False), cfg)
            datos = {k:r.get(k) for k in ('respuesta','validacion_respuesta','textos_imagenes','observadas_swu','ruta')}
            datos.update(cartas=[c['codigo_ref'] for c in r.get('fichas_swu') or []],
                         interrumpido=bool(r.get('__interrupt__')))
        except Exception as e:
            datos = {'error_tipo':type(e).__name__}
        datos.update(segundos=round(time.monotonic()-inicio,3), traza=span.trace_id,
                     imagen_sha256=hashlib.sha256(imagen.read_bytes()).hexdigest(),
                     llamadas=[asdict(x) for x in consumo.registro.llamadas if not x.repetida])
        span.update(output=datos)
        with destino.open('x',encoding='utf8') as f:
            json.dump(datos,f,ensure_ascii=False)
        print(destino.name, datos['segundos'], datos.get('error_tipo'), flush=True)
    cli.flush()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for campo in ('antes','despues','lista','destino'):
        parser.add_argument(campo, type=Path)
    parser.add_argument('--ejecutar', action='store_true', required=True)
    parser.add_argument('--turno', type=int)
    args = parser.parse_args()
    archivos = json.loads(args.lista.read_bytes())
    assert len(archivos) == len(PREGUNTAS)
    args.destino.mkdir(parents=True,exist_ok=True)
    orden = [(i,v) for i in range(len(archivos)) for v in (('A','B') if i%2==0 else ('B','A'))]
    for j,(i,v) in enumerate(orden):
        if args.turno is not None and j != args.turno:
            continue
        caso,pregunta = PREGUNTAS[i]
        salida = args.destino / (v+'-'+caso+'.json')
        if salida.exists():
            continue
        if args.turno is None:
            subprocess.run([sys.executable,'-B',*sys.argv,'--turno',str(j)],check=True)
        else:
            turno(args.antes if v=='A' else args.despues,args.despues/'.env',Path(archivos[i]),
                  pregunta,v,salida)
