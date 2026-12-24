"""Compara los dos índices con las mismas preguntas, vectores y anclas de texto."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    sys.path.insert(0,str(ROOT))

def ventanas(texto):
    palabras=re.findall(r'[a-z0-9]+',texto.lower().replace('’',"'"))
    return {tuple(palabras[i:i+5]) for i in range(len(palabras)-4)}


def evaluar(ancla,filas):
    necesarias=ventanas(ancla)
    if not necesarias:
        raise ValueError('Ancla demasiado corta')
    cubiertas=set()
    out=[]
    for grupo in filas:
        for f in grupo:
            cubiertas.update(ventanas(f['contenido']))
        out.append(round(len(necesarias & cubiertas)/len(necesarias),5))
    return dict(top5=out[min(len(out),5)-1] if out else 0,top10=out[-1] if out else 0,
                rango=next((i for i,n in enumerate(out,1) if n>=.90),None))


def ejecutar(casos,destino):
    from reglas_crag import ReglasCRAG
    import rag_documental as r
    token=r.turno.set({})
    motor=ReglasCRAG()
    try:
        rev=r.fijar(motor.db,r.SWU)
        if not rev:
            raise ValueError('Configurar el modo de comparación')
        destino.mkdir(parents=True,exist_ok=True)
        for i,k in enumerate(casos):
            if not re.fullmatch('[A-Z][0-9]{3}',k['id']):
                raise ValueError('Identificador no válido')
            archivo=destino/(k['id']+'.json')
            if archivo.exists():
                continue
            t=k['pregunta']
            v=motor._embeddings([t])[0]
            salida={}
            for serie in ('AB' if i%2==0 else 'BA'):
                inicio=time.monotonic()
                filas=motor._buscar(v,juego=r.SWU) if serie=='A' else r.recuperar(motor.db,r.SWU,rev,v,t)
                segundos=round(time.monotonic()-inicio,4)
                salida[serie]=dict(evaluar(k['ancla'],[r.expandir([x]) for x in filas]),
                                   segundos=segundos,paginas=[x['pagina_inicio'] for x in filas])
                if serie=='B':
                    salida['sin_expansion']=evaluar(k['ancla'],[[x] for x in filas])
            with archivo.open('x') as out:
                json.dump(salida,out)
    finally:
        r.turno.reset(token)
        if motor._db is not None:
            motor.db.cerrar()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('casos',type=Path)
    cli.add_argument('destino',type=Path)
    cli.add_argument('--ejecutar',action='store_true',required=True)
    args=cli.parse_args()
    ejecutar(json.loads(args.casos.read_bytes()),args.destino)
