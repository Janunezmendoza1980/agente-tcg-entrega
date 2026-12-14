#!/bin/bash
set -euo pipefail
umask 077
: "${REGION:?}" "${SECRET_ARN:?}" "${IMAGE_URI:?}"
install -d -m 0750 -o root -g 10001 /run/agente-tcg
aws secretsmanager get-secret-value --region "$REGION" --secret-id "$SECRET_ARN" --query SecretString --output text > /run/agente-tcg/private.json
python3 - <<'PY'
import json,os,pathlib
root=pathlib.Path('/run/agente-tcg')
x=json.loads((root/'private.json').read_text())
for k,v in x['env'].items():
 if not isinstance(v,str) or '\n' in v or '\r' in v: raise ValueError('Variable de entorno invalida')
(root/'runtime.env').write_text(''.join(f'{k}={v}\n' for k,v in x['env'].items()))
(root/'secrets.toml').write_text('[auth]\n'+''.join(f'{k} = {json.dumps(v)}\n' for k,v in x['auth'].items()))
(root/'wif.json').write_text(json.dumps(x['wif']))
for f in ('secrets.toml','wif.json'):
 os.chown(root/f,0,10001); os.chmod(root/f,0o440)
os.chmod(root/'runtime.env',0o400)
(root/'private.json').unlink()
PY
install -d -m 0700 /run/agente-tcg/docker-auth
aws ecr get-login-password --region "$REGION" | docker --config /run/agente-tcg/docker-auth login --username AWS --password-stdin "${IMAGE_URI%%/*}" >/dev/null
docker --config /run/agente-tcg/docker-auth pull "$IMAGE_URI"
rm -f /run/agente-tcg/docker-auth/config.json
docker rm -f agente-tcg-demo >/dev/null 2>&1 || true
docker run -d --name agente-tcg-demo --restart unless-stopped --network host \
  --env-file /run/agente-tcg/runtime.env \
  -v /run/agente-tcg/secrets.toml:/app/.streamlit/secrets.toml:ro \
  -v /run/agente-tcg/wif.json:/app/wif.json:ro \
  "$IMAGE_URI" streamlit run app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true
