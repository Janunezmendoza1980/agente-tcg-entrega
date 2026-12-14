"""Autoriza el origen administrado de CloudFront tras crear la pila."""
import argparse,json,subprocess
p=argparse.ArgumentParser();p.add_argument('--profile',default='aws-estudios');p.add_argument('--region',default='eu-north-1');p.add_argument('--stack',default='agente-tcg-final');args=p.parse_args()
opts=['--profile',args.profile,'--region',args.region,'--no-cli-pager','--output','json']
def aws(*parts): return json.loads(subprocess.check_output(['aws',*parts,*opts],text=True))
target=aws('cloudformation','describe-stack-resource','--stack-name',args.stack,'--logical-resource-id','HostSecurityGroup')['StackResourceDetail']['PhysicalResourceId']
group=aws('ec2','describe-security-groups','--group-ids',target)['SecurityGroups'][0]
managed=aws('ec2','describe-security-groups','--filters',f'Name=vpc-id,Values={group["VpcId"]}','Name=group-name,Values=CloudFront-VPCOrigins-Service-SG')['SecurityGroups']
if len(managed)!=1: raise SystemExit('No hay un unico grupo administrado de CloudFront; no se ha cambiado nada.')
source=managed[0]['GroupId']
for rule in group['IpPermissions']:
 if rule.get('IpProtocol')=='tcp' and rule.get('FromPort')==8501 and rule.get('ToPort')==8501 and any(x.get('GroupId')==source for x in rule.get('UserIdGroupPairs',[])):
  print('La regla privada ya existe.');break
else:
 aws('ec2','authorize-security-group-ingress','--group-id',target,'--protocol','tcp','--port','8501','--source-group',source)
 print('Regla privada creada para el grupo administrado de CloudFront.')
