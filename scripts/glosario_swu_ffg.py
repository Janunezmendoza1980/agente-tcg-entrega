"""Genera el catálogo desde las exportaciones locales oficiales de FFG, sin red."""
import json
from pathlib import Path
import re
import sys


def generar(base):
    pares = {}
    archivos = sorted(base.glob('es-*.json'))
    for f in archivos:
        data = json.loads(f.read_text('utf8'))
        for section in ([data] if 'docs' in data else data.values()):
            if not isinstance(section, dict):
                continue
            for doc in section.get('docs', []):
                x = doc['card']
                for k in x['keywords']:
                    en, es = k['slug'], k['name']
                    if not all(re.search(r'\b'+re.escape(nombre)+r'\b', x['_search-'+lang], re.I)
                               for lang, nombre in [('en', en), ('es', es)]):
                        continue
                    entrada = dict(id=k['importId'], es=es, en=en.title(), carta=x['id'])
                    previo = pares.setdefault(en, entrada)
                    if any(previo[c] != entrada[c] for c in ('es', 'id')):
                        raise ValueError('Conflicto de fuentes: '+en)
    orden = ('ambush grit overwhelm raid restore saboteur sentinel shielded bounty smuggle '
             'coordinate exploit piloting hidden plot support fortify').split()
    if set(pares) != set(orden):
        raise ValueError('Revisar cobertura frente al reglamento 9.0 § 7.5')
    return dict(juego='star_wars_unlimited', version='9.0', conceptos=[
        dict(pares[n], regla=f'7.5.{i}') for i,n in enumerate(orden,5)])


if __name__ == '__main__':
    print(json.dumps(generar(Path(sys.argv[1])), ensure_ascii=False, indent=2))
