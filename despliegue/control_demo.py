"""Detiene o arranca únicamente la instancia EC2 de la pila de la demo."""
import argparse,json,subprocess
p=argparse.ArgumentParser();p.add_argument('accion',choices=['estado','detener','arrancar']);p.add_argument('--profile',default='aws-estudios');p.add_argument('--region',default='eu-north-1');p.add_argument('--stack',default='agente-tcg-final');args=p.parse_args()
opts=['--profile',args.profile,'--region',args.region,'--no-cli-pager','--output','json']
def aws(*parts): return json.loads(subprocess.check_output(['aws',*parts,*opts],text=True))
instance=aws('cloudformation','describe-stack-resource','--stack-name',args.stack,'--logical-resource-id','Host')['StackResourceDetail']['PhysicalResourceId']
info=aws('ec2','describe-instances','--instance-ids',instance)['Reservations'][0]['Instances'][0]
if not any(t['Key']=='Proyecto' and t['Value']=='agente-tcg-final' for t in info.get('Tags',[])):
 raise SystemExit('La instancia no tiene la etiqueta esperada; no se ha cambiado nada.')
print('Instancia de la pila:',instance,'estado:',info['State']['Name'])
if args.accion=='detener':
 aws('ec2','stop-instances','--instance-ids',instance);print('Detención solicitada. Almacenamiento y otros recursos pueden seguir generando cargos.')
elif args.accion=='arrancar':
 aws('ec2','start-instances','--instance-ids',instance);print('Arranque solicitado. La aplicación puede tardar varios minutos en estar disponible.')
