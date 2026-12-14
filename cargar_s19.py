"""Carga los fragmentos preparados en documentos_rag sin borrar documentos existentes."""
import json, os, sys
from pathlib import Path
import numpy as np
import psycopg2
from psycopg2.extras import Json
from pgvector.psycopg2 import register_vector
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / '.env', override=True)
if len(sys.argv)!=2:
    raise SystemExit('Uso: python cargar_s19.py RUTA_CHUNKS_JSON')
rows=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if not rows: raise ValueError('Sin fragmentos')
conn=psycopg2.connect(os.environ['DATABASE_URL'])
register_vector(conn)
try:
    with conn.cursor() as cur:
        cur.execute('SELECT DISTINCT documento_id FROM documentos_rag WHERE documento_id = ANY(%s)', ([r['documento_id'] for r in rows],))
        existentes={x[0] for x in cur.fetchall()}
    rows=[r for r in rows if r['documento_id'] not in existentes]
    if not rows:
        print('Ya están incorporados los documentos seleccionados.'); sys.exit(0)
    project=os.getenv('GOOGLE_CLOUD_PROJECT')
    if project and os.getenv('USAR_VERTEX','1')=='1':
        client=genai.Client(vertexai=True,project=project,location='europe-west4')
        batch_size=1
    else:
        client=genai.Client(api_key=os.environ['GEMINI_API_KEY']); batch_size=32
    vectors=[]
    for i in range(0,len(rows),batch_size):
        lote=rows[i:i+batch_size]
        res=client.models.embed_content(model='gemini-embedding-001',contents=[r['contenido'] for r in lote],config=types.EmbedContentConfig(task_type='RETRIEVAL_DOCUMENT',output_dimensionality=768))
        if len(res.embeddings)!=len(lote): raise ValueError('Número de embeddings inesperado')
        for emb in res.embeddings:
            v=np.asarray(emb.values,dtype=np.float32)
            if v.shape!=(768,) or not np.isfinite(v).all() or np.linalg.norm(v)==0: raise ValueError('Vector inválido')
            vectors.append(v/np.linalg.norm(v))
        if (i//batch_size)%20==0: print(f'Vectores: {min(i+batch_size,len(rows))}/{len(rows)}',flush=True)
    with conn.cursor() as cur:
        for r,v in zip(rows,vectors):
            cur.execute('INSERT INTO documentos_rag (juego,documento_id,nombre_documento,contenido,numero_chunk,pagina_inicio,pagina_fin,seccion,numero_regla,metadatos,embedding) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(r['juego'],r['documento_id'],r['nombre_documento'],r['contenido'],r['numero_chunk'],r['pagina_inicio'],r['pagina_fin'],None,None,Json(r['metadatos']),v))
    conn.commit(); print(f'Insertados {len(rows)} fragmentos.')
except BaseException:
    conn.rollback(); raise
finally:
    conn.close()
