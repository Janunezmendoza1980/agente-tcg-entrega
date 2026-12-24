"""Ingesta reanudable de un paquete validado. No publica ni cambia el índice anterior."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import threading
import time
import numpy as np
from psycopg2.extras import Json,execute_values
from psycopg2 import connect

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    sys.path.insert(0,str(ROOT))

from scripts.documental import huella,validar,normalizar

def buscable(f):
    alias=[t for a in f.get('metadatos',{}).get('alias',[]) for t in a['terminos']]
    return ' '.join(filter(None,[f.get('titulo'),f.get('referencia'),*alias,f.get('contenido_normalizado')]))


def vectorizar(p,cache):
    from google import genai
    from google.genai import types
    import config
    if not config.USAR_VERTEX or p['documento']['modelo_embedding']!=config.MODELO_EMBEDDINGS:
        raise ValueError('Perfil de embeddings incompatible')
    cache.mkdir(parents=True,exist_ok=True)
    local=threading.local()
    def calcular(f):
        texto=buscable(f)
        path=cache/(huella(normalizar([config.MODELO_EMBEDDINGS,768,texto]))+'.json')
        if not path.exists():
            if not hasattr(local,'cliente'):
                local.cliente=genai.Client(vertexai=True,project=os.environ['GOOGLE_CLOUD_PROJECT'],
                    location='europe-west4',http_options=types.HttpOptions(timeout=30000,retry_options=types.HttpRetryOptions(attempts=1)))
            for intento in range(2):
                try:
                    r=local.cliente.models.embed_content(model=config.MODELO_EMBEDDINGS,contents=[texto],
                         config=types.EmbedContentConfig(task_type='RETRIEVAL_DOCUMENT',output_dimensionality=768))
                    break
                except Exception as e:
                    if intento or getattr(e,'code',None) in (400,401,403,404):
                        raise RuntimeError(type(e).__name__) from None
                    time.sleep(2)
            v=np.asarray(r.embeddings[0].values,dtype=np.float32)
            if v.shape!=(768,) or not np.isfinite(v).all() or np.linalg.norm(v)<=0:
                raise ValueError('Vector no válido')
            v=v/np.linalg.norm(v)
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(vector=v.tolist(),tokens=getattr(r.embeddings[0].statistics,'token_count',None),
                                            sha=huella(texto.encode()))),encoding='utf8')
            tmp.replace(path)
        datos=json.loads(path.read_bytes())
        v=np.asarray(datos['vector'])
        if datos['sha']!=huella(texto.encode()) or v.shape!=(768,) or not np.isclose(np.linalg.norm(v),1):
            raise ValueError('Caché incompatible')
        return texto,datos
    textos={buscable(f):f for f in p['fragmentos'] if f['uso'] in ('evidencia','apoyo')}
    salida={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i,(texto,v) in enumerate(pool.map(calcular,textos.values()),1):
            salida[texto]=v
            if i%50==0:
                print(i,'/',len(textos),flush=True)
    print('Vectores',len(salida),'tokens informados',sum(x['tokens'] or 0 for x in salida.values()),flush=True)
    return salida


def insertar(c,p,firmas,vectores):
    d=dict(p['documento'],sha256_contenido=firmas[0],sha256_paquete=firmas[1])
    c.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',('rag_v2:'+d['juego'],))
    c.execute('SELECT id,estado FROM rag_v2.documentos WHERE sha256_paquete=%s',(firmas[1],))
    fila=c.fetchone()
    if fila:
        return fila
    cols=('juego','familia','idioma','ambito','tipo','nombre','version','fuente','sha256_archivo',
          'perfil_ingesta','sha256_contenido','sha256_paquete','modelo_embedding','dimensiones',
          'vigente_desde','vigente_hasta','metadatos')
    d['metadatos']=Json(d['metadatos'])
    c.execute('INSERT INTO rag_v2.documentos ('+','.join(cols)+') VALUES ('+','.join(['%s']*len(cols))+') RETURNING id',
              [d.get(k) for k in cols])
    doc=c.fetchone()[0]
    from uuid import uuid4
    ids={f['clave']:str(uuid4()) for f in p['fragmentos']}
    filas=[]
    for f in sorted(p['fragmentos'],key=lambda x:x['orden']):
        pags=[i['pagina'] for i in f['localizadores'] if 'pagina' in i]
        texto=buscable(f)
        v=json.dumps(vectores[texto]['vector']) if f['uso'] in ('evidencia','apoyo') else None
        filas.append((ids[f['clave']],doc,f['clave'],f['orden'],ids.get(f.get('padre')),f['tipo'],f.get('titulo'),
            f.get('referencia'),f['uso'],f.get('contenido_original'),f.get('contenido_normalizado'),
            min(pags,default=None),max(pags,default=None),Json(f['localizadores']),f['metodo_extraccion'],
            f['estado_revision'],v,texto if v else None,Json(f.get('metadatos',{}))))
    execute_values(c,"""INSERT INTO rag_v2.fragmentos(id,documento_id,clave,orden,padre_id,tipo,titulo,referencia,uso,
        contenido_original,contenido_normalizado,pagina_inicio,pagina_fin,localizadores,metodo_extraccion,
        estado_revision,embedding,lexico,metadatos) VALUES %s""",filas,
        template='('+('%s,'*17)+"to_tsvector('simple',%s),%s)",page_size=100)
    enlaces=[]
    for r in p['relaciones']:
        fin=r['destino']
        if 'juego' in fin:
            c.execute("""SELECT f.id FROM rag_v2.fragmentos f JOIN rag_v2.documentos d ON d.id=f.documento_id
            WHERE (d.juego,d.familia,d.idioma,d.ambito,d.sha256_contenido,f.clave)=(%s,%s,%s,%s,%s,%s)
            AND d.estado IN ('verificado','publicado')""",
            [fin[k] for k in ('juego','familia','idioma','ambito','sha256_contenido','clave')])
            [(destino,)]=c.fetchall()
        else:
            destino=ids[fin['clave']]
        enlaces.append((ids[r['origen']],destino,r['tipo'],r['origen_relacion'],r['estado_revision'],Json(r.get('metadatos',{}))))
    if enlaces:
        execute_values(c,'INSERT INTO rag_v2.relaciones(origen_id,destino_id,tipo,origen_relacion,estado_revision,metadatos) VALUES %s',enlaces)
    c.execute("UPDATE rag_v2.documentos SET estado='verificado' WHERE id=%s",(doc,))
    return doc,'verificado'


def main():
    import config
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paquete',type=Path)
    parser.add_argument('archivo',type=Path)
    parser.add_argument('--ejecutar',action='store_true',required=True)
    args=parser.parse_args()
    p=json.loads(args.paquete.read_bytes())
    firmas=validar(p,args.archivo,True)
    with connect(config.DATABASE_URL) as db,db.cursor() as c:
        c.execute('SELECT estado FROM rag_v2.documentos WHERE sha256_paquete=%s',(firmas[1],))
        existente=c.fetchone()
        if existente:
            print('Ya existe',existente[0],firmas[1])
            return
    vec=vectorizar(p,args.paquete.parent/'vectores')
    with connect(config.DATABASE_URL) as db,db.cursor() as c:
        print(insertar(c,p,firmas,vec)[1],firmas[1])

if __name__=='__main__':
    main()
