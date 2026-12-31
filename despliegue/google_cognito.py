"""Habilita el proveedor en el cliente existente. El JSON de Google queda fuera del repo."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("json_google",type=Path)
    parser.add_argument("--perfil",required=True)
    parser.add_argument("--pila",required=True)
    parser.add_argument("--region",required=True)
    args = parser.parse_args()
    cred = json.loads(args.json_google.read_text(encoding="utf-8-sig"))["web"]

    def aws(*cmd):
        salida = subprocess.run(["aws",*cmd,"--profile",args.perfil,"--region",args.region,
                                  "--no-cli-pager","--output","json"],capture_output=True)
        if salida.returncode:
            raise SystemExit(f"Operación fallida en {cmd[0]} {cmd[1]}. Revisa la sesión y la configuración.")
        return json.loads(salida.stdout or b'{}')

    def recurso(nombre):
        return aws("cloudformation","describe-stack-resource","--stack-name",args.pila,
                   "--logical-resource-id",nombre)["StackResourceDetail"]["PhysicalResourceId"]

    def escribir(op,payload):
        with TemporaryDirectory() as directorio:
            tmp=Path(directorio)/"params.json"
            tmp.write_text(json.dumps(payload),encoding="ascii")
            aws("cognito-idp",op,"--cli-input-json","file://"+str(tmp))

    pool,client = recurso("UserPool"),recurso("UserPoolClient")
    base=["--user-pool-id",pool]
    grupo=aws("cognito-idp","describe-user-pool",*base)["UserPool"]
    anterior=f"https://{grupo['Domain']}.auth.{args.region}.amazoncognito.com/oauth2/idpresponse"
    uri = f"https://{grupo['CustomDomain']}/oauth2/idpresponse" if grupo.get('CustomDomain') else anterior
    destinos = set(cred.get("redirect_uris") or [])
    if uri not in destinos or destinos - {uri, anterior} or not cred.get("client_secret"):
        raise SystemExit("Se necesita un cliente web exclusivo con retorno a "+uri)
    def leer():
        return aws("cognito-idp","describe-user-pool-client",*base,"--client-id",client)["UserPoolClient"]
    previo=leer()
    omitidos={"ClientSecret","LastModifiedDate","CreationDate","ClientType"}
    parametros={k:v for k,v in previo.items() if k not in omitidos}
    if "COGNITO" not in parametros["SupportedIdentityProviders"]:
        raise SystemExit("Se esperaba acceso local habilitado.")
    proveedores=aws("cognito-idp","list-identity-providers",*base)["Providers"]
    if any(p["ProviderName"]=="Google" for p in proveedores):
        actual=aws("cognito-idp","describe-identity-provider",*base,"--provider-name","Google")
        if actual["IdentityProvider"]["ProviderDetails"]["client_id"] != cred["client_id"]:
            raise SystemExit("Ya existe otro cliente de Google.")
    else:
        escribir("create-identity-provider",dict(UserPoolId=pool,ProviderName="Google",
                 ProviderType="Google",ProviderDetails=dict(client_id=cred["client_id"],
                 client_secret=cred["client_secret"],authorize_scopes="openid email profile"),
                 AttributeMapping={"email":"email","email_verified":"email_verified"}))
    if "Google" not in parametros["SupportedIdentityProviders"]:
        parametros["SupportedIdentityProviders"] = [*parametros["SupportedIdentityProviders"],"Google"]
        escribir("update-user-pool-client",parametros)
    final=leer()
    for k,v in parametros.items():
        if final.get(k)!=v and not (isinstance(v,list) and sorted(final[k])==sorted(v)):
            raise SystemExit("Revisar atributo "+k)
    print("Cognito verificado. Acceso local y Google habilitados.")


if __name__=="__main__":
    main()
