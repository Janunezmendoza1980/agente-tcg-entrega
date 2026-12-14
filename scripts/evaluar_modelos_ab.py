"""Comparación aislada A/B; requiere credenciales Vertex y lectura de Neon."""
import argparse, json, logging, os, re, sys, time, unicodedata, uuid, hashlib
from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description='Evaluación real con consumo de créditos; requiere corpus y credenciales.')
parser.add_argument('--trabajo', type=Path, required=True, help='Directorio privado fuera del repositorio para salidas de imágenes')
parser.add_argument('--imagenes', type=Path, default=ROOT/'entradas', help='Directorio con las dos imágenes oficiales obtenidas legalmente')
args = parser.parse_args()
BASE = args.trabajo
AUDIO = ROOT/'datos'/'evaluacion_modelos'/'audios'
if BASE.resolve().is_relative_to(ROOT.resolve()):
 parser.error('--trabajo debe estar fuera del repositorio para proteger las salidas privadas')
sys.path.insert(0, str(ROOT))
import config
os.environ['LANGFUSE_ENABLED'] = '0'
os.environ['LANGCHAIN_TRACING_V2'] = 'false'
os.environ['LANGSMITH_TRACING'] = 'false'
import psycopg2
import consumo, multimodal
from clientes import cliente_general
from servicios import servicios_reales
from grafo import construir_grafo
from langgraph.checkpoint.memory import InMemorySaver

MODELS = ['gemini-3.8-flash', 'gemini-3.5-flash-lite']
JUEGOS = ['star_wars_unlimited','magic_the_gathering','cyberpunk_tcg','disney_lorcana','one_piece_card_game','flesh_and_blood','digimon_card_game','pokemon_tcg']
ROUTER = [
 ('router_banlist','¿Está prohibida Ancient Den en Modern de Magic?','banlist','magic_the_gathering'),
 ('router_reglas','Si rescato una unidad con Emboscada en Star Wars Unlimited, ¿puedo usarla?','reglas','star_wars_unlimited'),
 ('router_web','Busca en la web las últimas noticias de torneos de Star Wars Unlimited.','investigar','star_wars_unlimited'),
 ('router_historial','¿Qué te pregunté antes?','directo',None),
 ('router_negacion','No busques en la web; quiero saber si se puede atacar con escudo en Star Wars Unlimited.','reglas','star_wars_unlimited')]
IMAGES = [('img_ficticia','carta_ficticia.png'),('img_vader','SWH_01_087_Darth_Vader.webp'),('img_outland','Outland_TIE_Vanguard.webp')]

class Reintentos(logging.Handler):
 def __init__(self):
  super().__init__(logging.WARNING); self.codigos=[]
 def emit(self, record):
  # Solo números de estado: no incorporar mensajes ni secretos al resultado.
  m=re.search(r'\b(408|429|500|502|503|504)\b',record.getMessage())
  self.codigos.append(m.group(1) if m else 'desconocido')

def norm(s):
 s=unicodedata.normalize('NFKD',s.casefold()); s=''.join(c for c in s if not unicodedata.combining(c))
 return re.sub(r'[^a-z0-9]+',' ',s).strip()

def wer(ref, hyp):
 a,b=norm(ref).split(),norm(hyp).split(); d=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  n=[i]+[0]*len(b)
  for j,y in enumerate(b,1): n[j]=min(n[j-1]+1,d[j]+1,d[j-1]+(x!=y))
  d=n
 return round(d[-1]/len(a),4)

def main():
 BASE.mkdir(parents=True,exist_ok=True)
 stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
 out=ROOT/'docs'/'evidencias'/f'comparacion-modelos-{stamp}.json'; out.parent.mkdir(parents=True,exist_ok=True)
 private=BASE/f'salidas-privadas-{stamp}.json'
 vals=[]
 for file in ('casos-validador-v2.json','casos-validador-v3.json'):
  vals.extend(json.loads((ROOT/'docs'/file).read_text(encoding='utf-8')))
 valids=['v_swu_ok','v_swu_no','v_mtg_ok','v_mtg_no','v_cyb_ok','v_cyb_no','v_lor_cita_falsa','v_cyb_parcial_no']
 vals=[next(x for x in vals if x['id']==v) for v in valids]
 audios=json.loads((AUDIO/'referencias.json').read_text(encoding='utf-8'))
 graphs=[x for x in json.loads((ROOT/'docs'/'casos-langfuse-v1.json').read_text(encoding='utf-8')) if x['id'] in ['magic_mano','lorcana_lore','onepiece_mazo']]
 servicios=servicios_reales(); cliente=cliente_general(); graph=construir_grafo(servicios,InMemorySaver())
 reintentos=Reintentos(); logging.getLogger('clientes').addHandler(reintentos)
 fragments={}
 with psycopg2.connect(config.DATABASE_URL,connect_timeout=15) as conn:
  conn.set_session(readonly=True)
  with conn.cursor() as cur:
   for c in vals:
    cur.execute('SELECT contenido,pagina_inicio,pagina_fin FROM documentos_rag WHERE juego=%s AND nombre_documento=%s AND numero_chunk=%s',(c['juego'],c['documento'],c['chunk']))
    rows=cur.fetchall()
    if len(rows)!=1: raise RuntimeError('Referencia no encontrada o no única: '+c['id'])
    t,a,b=rows[0]; fragments[c['id']]=[{'fuente':{'documento':c['documento'],'paginas':str(a) if a==b else f'{a}-{b}','chunk':c['chunk']},'contenido':t}]
 cases=[('router',x[0],x) for x in ROUTER]+[('validador',x['id'],x) for x in vals]+[('imagen',x[0],x) for x in IMAGES]+[('audio',x['id'],x) for x in audios]+[('grafo',x['id'],x) for x in graphs]
 report={'fecha_inicio_utc':datetime.now(timezone.utc).isoformat(),'metodo':'parejas secuenciales con orden alterno; dos repeticiones por componente, una por grafo','modelos':MODELS,'casos':[]}; secrets=[]; order=0
 for index,(kind,cid,c) in enumerate(cases):
  reps=1 if kind=='grafo' else 2
  for rep in range(1,reps+1):
   models=MODELS if (index+rep)%2 else MODELS[::-1]
   for model in models:
    order+=1; config.MODELO_GENERATIVO=model; config.MULTIMODAL_MODEL_ID=model; consumo.registro.nuevo_turno(); reintentos.codigos.clear(); raw=None
    row={'orden':order,'tipo':kind,'caso':cid,'repeticion':rep,'modelo':model}; start=time.perf_counter()
    try:
     if kind=='router':
      raw=servicios.decidir(c[1],[],JUEGOS); row.update(resultado=raw,esperado={'ruta':c[2],'juego':c[3]},correcto=raw.get('ruta')==c[2] and raw.get('juego')==c[3]); row['error_tecnico']=raw.get('origen')=='error_modelo'
     elif kind=='validador':
      raw=servicios.validar_respuesta(c['pregunta'],c['respuesta'],fragments[cid]); row.update(resultado=raw,esperado=c['esperada'],correcto=raw==c['esperada'],falsa_aceptacion=(raw is True and not c['esperada']),falso_rechazo=(raw is False and c['esperada']))
     elif kind=='imagen':
      p=(ROOT/'datos'/'evaluacion_modelos'/c[1]) if cid=='img_ficticia' else (args.imagenes/c[1]); raw=multimodal.describir_imagen(cliente,p); row.update(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),revision_manual='pendiente')
     elif kind=='audio':
      raw=multimodal.transcribir_audio(cliente,AUDIO/(cid+'.wav')); row.update(wer=wer(c['texto'],raw),referencia=c['texto'],transcripcion=raw,negacion_preservada=('no' in norm(raw).split()) if cid=='audio_negacion' else None)
     else:
      raw=graph.invoke({'pregunta':c['pregunta'],'rutas_imagenes':[],'ruta_audio':None,'quiere_voz':False},{'configurable':{'thread_id':'eval-'+uuid.uuid4().hex}})
      row.update(ruta=raw.get('ruta'),validacion=raw.get('validacion_respuesta'),respuesta=raw.get('respuesta'),fuentes=raw.get('fuentes',[]),advertencias=raw.get('advertencias_reglas',[]),revision_manual='pendiente')
    except Exception as e: row.update(error_tipo=type(e).__name__,error_codigo=getattr(e,'code',None),error_tecnico=True)
    row['segundos']=round(time.perf_counter()-start,3); row['uso']=[asdict(x) for x in consumo.registro.llamadas]; row['errores_transitorios']=list(reintentos.codigos); report['casos'].append(row)
    if kind=='imagen' and raw is not None: secrets.append({'orden':order,'caso':cid,'modelo':model,'salida':raw})
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8'); private.write_text(json.dumps(secrets,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{order}/86 {kind} {cid} {model} {row['segundos']}s error={row.get('error_tipo','no')}",flush=True)
 report['fecha_fin_utc']=datetime.now(timezone.utc).isoformat(); out.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf-8')

if __name__=='__main__': main()
