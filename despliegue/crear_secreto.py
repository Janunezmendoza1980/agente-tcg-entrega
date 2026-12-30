"""Prepara y sube la configuracion privada sin imprimir credenciales.

Requiere que la pila de AWS y la cuenta de demostracion ya esten creadas.
"""
import json, secrets, subprocess, sys
from pathlib import Path
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parent.parent
WORK=ROOT.parent.parent/'work'
opts=['--profile','aws-estudios','--region','eu-north-1','--no-cli-pager']
def aws(*args):
 return subprocess.check_output(['aws',*args,*opts],text=True).strip()
def recurso(logical):
 return aws('cloudformation','describe-stack-resource','--stack-name','agente-tcg-final','--logical-resource-id',logical,'--query','StackResourceDetail.PhysicalResourceId','--output','text')
user=json.loads((WORK/'acceso_demo.json').read_text(encoding='utf-8'))
wif=json.loads((WORK/'aws_vertex_wif.json').read_text(encoding='utf-8'))
settings=dotenv_values(ROOT/'.env')
pool=recurso('UserPool')
client=recurso('UserPoolClient')
dist=recurso('Distribution')
secret=recurso('RuntimeSecret')
if any(x in ('None','') for x in (pool,client,dist,secret)):
 raise SystemExit('La pila todavia no esta lista.')
neon_temporal = WORK/'credenciales_demo.json'
if neon_temporal.exists():
 private=json.loads(neon_temporal.read_text(encoding='utf-8'))
else:
 # En ejecuciones posteriores se reutilizan las URL ya guardadas en AWS.
 anterior=json.loads(aws('secretsmanager','get-secret-value','--secret-id',secret,
                         '--query','SecretString','--output','text'))
 private=anterior['env']
client_secret=aws('cognito-idp','describe-user-pool-client','--user-pool-id',pool,'--client-id',client,'--query','UserPoolClient.ClientSecret','--output','text')
host=aws('cloudfront','get-distribution','--id',dist,'--query','Distribution.DomainName','--output','text')
issuer='https://cognito-idp.eu-north-1.amazonaws.com/'+pool
allowed=['APP_OIDC_ADMIN_SUBJECT','GOOGLE_CLOUD_PROJECT','GOOGLE_CLOUD_LOCATION','USAR_VERTEX','GEMINI_API_KEY',
         'MULTIMODAL_MODEL_ID','TTS_MODEL_ID','MODELO_GENERATIVO','DEEP_RESEARCH_AGENT_ID','DEEP_RESEARCH_ENABLED','VOZ_TTS',
         'INVESTIGACION_MAX_INTENTOS','INVESTIGACION_MAX_SEGUNDOS','INVESTIGACION_INTERVALO',
         'MAX_INVESTIGACIONES_POR_HILO','LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY','LANGFUSE_BASE_URL']
env={k:settings[k] for k in allowed if settings.get(k)}
env.update({'DATABASE_URL':private['DATABASE_URL'], 'MEMORIA_DATABASE_URL':private['MEMORIA_DATABASE_URL'],
 'MEMORIA_BACKEND':'postgres','APP_AUTH_MODE':'oidc','APP_OIDC_ISSUER':issuer,
 'APP_OIDC_SUBJECT':user['subject'],'GOOGLE_APPLICATION_CREDENTIALS':'/app/wif.json',
 'LANGFUSE_ENABLED':'1','MCP_BANLIST_URL':'','APP_DEMO':'1'})
auth={'redirect_uri':'https://'+host+'/oauth2callback', 'cookie_secret':secrets.token_urlsafe(48),
      'client_id':client,'client_secret':client_secret,'server_metadata_url':issuer+'/.well-known/openid-configuration'}
payload={'env':env,'auth':auth,'wif':wif}
tmp=WORK/'secreto_aws_tmp.json'
tmp.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
try:
 subprocess.run(['aws','secretsmanager','put-secret-value','--secret-id',secret,'--secret-string','file://'+str(tmp),*opts,'--query','VersionId','--output','text'],check=True,stdout=subprocess.DEVNULL)
finally:
 tmp.unlink(missing_ok=True)
print('Configuracion privada almacenada en Secrets Manager; URL publica:', 'https://'+host)
