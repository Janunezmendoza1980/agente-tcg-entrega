"""Construye y publica una etiqueta inmutable de ECR sin imprimir el token."""
import argparse,base64,json,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('version'); p.add_argument('--profile',default='aws-estudios'); p.add_argument('--region',default='eu-north-1'); p.add_argument('--account',default='549908675257'); args=p.parse_args()
root=Path(__file__).resolve().parent.parent
registry=f'{args.account}.dkr.ecr.{args.region}.amazonaws.com'
image=f'{registry}/agente-tcg-final:{args.version}'
subprocess.run(['docker','build','-t',image,str(root)],check=True)
token=subprocess.check_output(['aws','ecr','get-login-password','--profile',args.profile,'--region',args.region],text=True).strip()
with tempfile.TemporaryDirectory(prefix='tcg-ecr-') as d:
 auth=base64.b64encode(('AWS:'+token).encode()).decode()
 (Path(d)/'config.json').write_text(json.dumps({'auths':{registry:{'auth':auth}}}),encoding='utf-8')
 subprocess.run(['docker','--config',d,'push',image],check=True)
