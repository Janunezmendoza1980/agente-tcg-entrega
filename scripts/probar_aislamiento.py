"""Prueba integrada aislada; crea y elimina exclusivamente un esquema temporal."""
import sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import config,psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.base import empty_checkpoint
from historial_web import RepositorioWebPostgres,crear_adjunto,referencia_adjunto

name='tcg_test_'+uuid.uuid4().hex
info=conninfo_to_dict(config.DATABASE_URL)
info['host']=info['host'].replace('-pooler.','.')
admin=make_conninfo(**info)
with psycopg.connect(admin,autocommit=True) as c:
 c.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(name)))
try:
 info['options']='-csearch_path='+name
 url=make_conninfo(**info)
 a='web-'+str(uuid.uuid4());b='web-'+str(uuid.uuid4())
 with psycopg.connect(url) as c:
  c.execute('''CREATE TABLE agente_web_conversaciones (thread_id text primary key,titulo text not null,mensajes jsonb not null,created_at timestamptz not null default now(),updated_at timestamptz not null default now())''')
  c.execute("INSERT INTO agente_web_conversaciones(thread_id,titulo,mensajes) VALUES(%s,'antigua','[{\"role\":\"user\",\"content\":\"prueba\"}]')",(a,))
 with ConnectionPool(url,kwargs={'autocommit':True,'prepare_threshold':None}) as pool:
  saver=PostgresSaver(pool);saver.setup()
  cfg={'configurable':{'thread_id':a,'checkpoint_ns':''}}
  saver.put(cfg,empty_checkpoint(),{'source':'input','step':0,'parents':{}},{})
  ra=RepositorioWebPostgres(url,'usuario-a','usuario-a'); rb=RepositorioWebPostgres(url,'usuario-b','usuario-a')
  try:
   assert ra.pertenece(a) and not rb.pertenece(a)
   assert len(ra.leer(a))==1 and rb.leer(a)==[]
   assert not rb.listar()
   adj=crear_adjunto('prueba.png',b'prueba','imagen');ra.guardar(a,[{'role':'user','content':'prueba'}],adjuntos=[adj])
   assert ra.leer_adjunto(a,referencia_adjunto(adj)) and not rb.leer_adjunto(a,referencia_adjunto(adj))
   try: rb.guardar(a,[{'role':'user','content':'intruso'}]);raise AssertionError('se permitió sobrescritura')
   except PermissionError: pass
   rb.eliminar_con_memoria(a); assert ra.leer(a) and saver.get_tuple(cfg)
   rb.guardar(b,[{'role':'user','content':'propio'}]); assert rb.pertenece(b) and not ra.pertenece(b)
   ra.eliminar_con_memoria(a); assert not ra.pertenece(a) and saver.get_tuple(cfg) is None
   print('Aislamiento, migración, adjuntos, escritura y borrado entre dos usuarios: OK')
  finally: ra.cerrar();rb.cerrar()
finally:
 assert name.startswith('tcg_test_') and len(name)==41
 with psycopg.connect(admin,autocommit=True) as c: c.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(name)))
