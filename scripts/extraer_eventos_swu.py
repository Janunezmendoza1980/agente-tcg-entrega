"""Perfiles cerrados para los dos PDF oficiales de juego organizado. Sin red."""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
from scripts.documental import huella, normalizar, validar

CDN = 'https://cdn.svc.asmodee.net/production-payload-swu/media/'
PERFILES = {
    'eventos': ('157df7625bf9a4e91b8b5e0971b1ebb7db35ba0cae4afdf44ad4d1ca76f0be3f',
                'IC27%20Comprehensive%20Event%20Guide%20v1.6_FINAL.pdf',
                'Comprehensive Event Guide v1.6', 9, 103),
    'conducta': ('7cc6f8181c8e47711c02f00decd6c70714fb38c9cca7f658d26e2728dd999b62',
                 'Fantasy_Flight_Games_Code_of_Conduct_EN.pdf',
                 'FFG Code of Conduct', 2, 6),
}


def cabecera(n, tam, texto, codigo):
    if codigo:
        m = re.match(r'^(\d+(?:\.\d+)*)\.?\s+', texto)
        return 'CoC ' + m[1] if m else None
    if n >= 101:
        if tam >= 13:
            return 'RPG ' + ('Introduction' if n == 101 and tam == 20 else texto.title())
        return None
    if tam < 12 or re.match(r'^\d+-\d+', texto):
        return None
    prefijo = 'TR ' if n < 64 else 'CPG '
    m = re.match(r'^(?:Appendix )?([A-E]|\d+)((?:\.\d+)*)(?:\s*[-–]|\s+[A-Za-z])', texto)
    if m:
        return prefijo + m[1] + m[2]
    return None


def secciones(doc, inicio, codigo):
    actual = None
    for n in range(inicio, len(doc) + 1):
        for bloque in doc[n-1].get_text('dict', flags=0)['blocks']:
            for linea in bloque.get('lines', []):
                t = ''.join(s['text'] for s in linea['spans']).strip()
                tam = round(linea['spans'][0]['size'])
                if not t or (not codigo and (linea['bbox'][1] < 55 or linea['bbox'][1] > 735
                                            or t == 'APPENDICES' or set(t) == {'_'})):
                    continue
                ref = cabecera(n, tam, t, codigo)
                if ref:
                    if actual:
                        yield actual
                    # El PDF concatena el título y la primera frase en esta sección.
                    titulo = '4. Disciplinary Action' if ref == 'CoC 4' else t
                    actual = (ref, titulo, [])
                if not actual:
                    raise ValueError(f'Texto sin sección en la página {n}')
                actual[2].append((n, t))
    if actual:
        yield actual


def extraer(archivo, familia):
    digest, nombre, titulo, inicio, total = PERFILES[familia]
    if huella(archivo.read_bytes()) != digest:
        raise ValueError('Edición sin revisar, comprueba los localizadores antes de actualizar.')
    import pymupdf
    codigo = familia == 'conducta'
    datos = dict(juego='star_wars_unlimited', idioma='en', ambito='organizado',
                 familia=familia, nombre=titulo, tipo='guia' if codigo else 'torneo',
                 fuente=CDN+nombre, sha256_archivo=digest, perfil_ingesta='swu-eventos-1',
                 modelo_embedding='gemini-embedding-001', dimensiones=768,
                 metadatos=dict(autoridad='oficial', paginas_pdf=total,
                                evidencia_vigencia='Game & Tournament Rules de Star Wars Unlimited'))
    if not codigo:
        datos['version'] = '1.6'
    nodos = []
    claves = {}
    cobertura = set()
    with pymupdf.open(archivo) as doc:
        if len(doc) != total:
            raise ValueError('Paginación distinta')
        for ref, rotulo, lineas in secciones(doc, inicio, codigo):
            if ref in claves:
                raise ValueError('Referencia repetida '+ref)
            paginas = sorted({n for n, _ in lineas})
            cobertura.update(paginas)
            original = '\n'.join(t for _, t in lineas)
            # Mantener filas y columnas legibles y no separar una sanción de sus excepciones.
            texto = re.sub(r'[ \t]+', ' ', original)
            clave = 's'+str(len(nodos)+1)
            padre = claves.get(ref.rpartition('.')[0])
            claves[ref] = clave
            f = dict(clave=clave, orden=len(nodos)+1, tipo='regla', uso='evidencia',
                     titulo=rotulo, referencia=ref, metodo_extraccion='texto',
                     estado_revision='automatico',
                     localizadores=[dict(pagina=n, impresa=str(n)) for n in paginas])
            if padre:
                f['padre'] = padre
            if len(lineas) == 1:
                f.update(tipo='seccion', uso='estructura')
            else:
                f.update(contenido_original=original, contenido_normalizado=texto)
            nodos.append(f)
    if cobertura != set(range(inicio, total+1)):
        raise ValueError('Faltan páginas')
    paquete = dict(contrato='tcg.documento.v1', documento=datos, fragmentos=nodos, relaciones=[])
    validar(paquete, archivo, publicable=True)
    return paquete


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('familia', choices=PERFILES)
    cli.add_argument('archivo', type=Path)
    cli.add_argument('salida', type=Path)
    args = cli.parse_args()
    if args.salida.resolve().is_relative_to(ROOT):
        cli.error('Guarda el paquete fuera del repositorio')
    p = extraer(args.archivo, args.familia)
    with args.salida.open('xb') as f:
        f.write(normalizar(p))
    print(len(p['fragmentos']), 'secciones')
