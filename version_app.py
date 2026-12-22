"""Identificador reproducible de los archivos públicos que ejecuta la aplicación."""
from functools import lru_cache
import hashlib
from pathlib import Path


@lru_cache(maxsize=1)
def version():
    base = Path(__file__).resolve().parent
    archivos = set(base.glob('*.py'))
    for carpeta in ('assets', 'datos'):
        archivos.update(f for f in (base / carpeta).rglob('*') if f.is_file() and '__pycache__' not in f.parts)
    archivos.update((base / 'tarifas.json', base / '.streamlit' / 'config.toml'))
    h = hashlib.sha256()
    for f in sorted(archivos, key=lambda x:x.relative_to(base).as_posix()):
        datos = f.read_bytes()
        if f.suffix in {'.py','.json','.css','.js','.toml','.md','.txt'}:
            datos = datos.replace(b'\r\n', b'\n')
        h.update(f.relative_to(base).as_posix().encode() + b'\0' + hashlib.sha256(datos).digest())
    return h.hexdigest()[:16]


if __name__ == '__main__':
    print(version())
