"""Prepara fragmentos JSON de un reglamento PDF para cargar_s19.py, sin red."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def fragmentar(texto, tamano=1500, solape=200):
    if tamano < 1 or solape < 0 or solape >= tamano:
        raise ValueError('Tamaño y solape no válidos')
    limpio = re.sub(r'\s+', ' ', texto).strip()
    inicio = 0
    while inicio < len(limpio):
        fin = min(inicio + tamano, len(limpio))
        yield limpio[inicio:fin]
        if fin == len(limpio):
            break
        inicio = fin - solape


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path, help='PDF obtenido y autorizado por el usuario')
    parser.add_argument('--juego', required=True, help='Identificador del juego usado por el agente')
    parser.add_argument('--salida', type=Path, required=True, help='Archivo JSON nuevo')
    args = parser.parse_args()
    if args.salida.exists():
        raise SystemExit('La salida ya existe; no se sobrescribe.')
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise SystemExit('Instala la dependencia opcional: python -m pip install pypdf') from exc
    digest = hashlib.sha256(args.pdf.read_bytes()).hexdigest()[:20]
    doc_id = f'{args.juego}-{digest}'
    rows = []
    for pagina, page in enumerate(PdfReader(str(args.pdf)).pages, start=1):
        for texto in fragmentar(page.extract_text() or ''):
            rows.append({'juego': args.juego, 'documento_id': doc_id,
                         'nombre_documento': args.pdf.name, 'contenido': texto,
                         'numero_chunk': len(rows), 'pagina_inicio': pagina,
                         'pagina_fin': pagina, 'metadatos': {'origen': 'pdf_usuario'}})
    if not rows:
        raise SystemExit('El PDF no contiene texto extraíble; requiere una versión accesible u OCR previo.')
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(rows)} fragmentos preparados en {args.salida}. No se ha modificado la base de datos.')


if __name__ == '__main__':
    main()
