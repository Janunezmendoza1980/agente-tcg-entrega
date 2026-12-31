"""Añade el acceso directo al mismo cliente de Cognito sin modificar el montaje."""
import json
import os
from pathlib import Path
import sys
import tempfile
import tomllib


def configurar(texto):
    auth = tomllib.loads(texto)['auth']
    campos = ('client_id', 'client_secret', 'server_metadata_url')
    return (texto + '\n[auth.google]\n'
            + ''.join(f'{k} = {json.dumps(auth[k])}\n' for k in campos)
            + '[auth.google.authorize_params]\nidentity_provider = "Google"\n')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:2] == ['streamlit', 'run'] and os.getenv('APP_AUTH_MODE') == 'oidc':
        if args[2:3] == ['app.py']:
            args[2] = 'web_jc.py'
        datos = configurar(Path('.streamlit/secrets.toml').read_text(encoding='utf8'))
        # tmpfs privado del contenedor, creado con permisos 0600.
        with tempfile.NamedTemporaryFile(mode='w', dir='/dev/shm', suffix='.toml',
                                         encoding='utf8', delete=False) as fichero:
            fichero.write(datos)
        args.extend(['--secrets.files', fichero.name])
    os.execvp(args[0], args)
