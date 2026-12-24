"""Contrato e invariantes del índice multijuego. Sin conexiones al importar."""
import hashlib
import json
from pathlib import Path
import unicodedata
from jsonschema import Draft202012Validator, FormatChecker
from seguridad_prompt import intento_inyeccion

ROOT=Path(__file__).resolve().parents[1]
def huella(b):
    return hashlib.sha256(b).hexdigest()


def normalizar(obj):
    return unicodedata.normalize('NFC',json.dumps(obj,ensure_ascii=False,sort_keys=True,
                                                   separators=(',',':'),allow_nan=False)).encode()


def firmas(p):
    orden=sorted(p['fragmentos'],key=lambda x:x['orden'])
    enlaces=sorted(p['relaciones'],key=lambda x:(x['origen'],x['tipo'],normalizar(x['destino'])))
    base=dict(p,fragmentos=orden,relaciones=enlaces)
    contenido=dict(documento={k:v for k,v in p['documento'].items() if k not in
                              ('perfil_ingesta','modelo_embedding','dimensiones')},
                   fragmentos=[{k:v for k,v in x.items() if k!='estado_revision'} for x in orden])
    return huella(normalizar(contenido)),huella(normalizar(base))


def validar(p,archivo=None,publicable=False,revisados=()):
    schema=json.loads((ROOT/'docs/modelo-documental/paquete-v1.schema.json').read_bytes())
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(p)
    d=p['documento']
    if archivo and huella(Path(archivo).read_bytes())!=d['sha256_archivo']:
        raise ValueError('Archivo diferente')
    if publicable and (not archivo or d['sha256_archivo']=='0'*64):
        raise ValueError('Falta original verificado')
    if d.get('vigente_desde','0001-01-01')>=d.get('vigente_hasta','9999-12-31'):
        raise ValueError('Intervalo vacío')
    nodos={}
    ordenes=set()
    for f in sorted(p['fragmentos'],key=lambda x:x['orden']):
        if f['clave'] in nodos or f['orden'] in ordenes or ('padre' in f and f['padre'] not in nodos):
            raise ValueError('Orden, clave o padre inválido')
        nodos[f['clave']]=f
        ordenes.add(f['orden'])
        locales=f['localizadores']
        pags=[l['pagina'] for l in locales if 'pagina' in l]
        if pags and (len(pags)!=len(locales) or pags!=sorted(pags) or max(pags)>d['metadatos'].get('paginas_pdf',0)):
            raise ValueError('Paginación inválida')
        for l in locales:
            if 'region' in l:
                a,b,c,e=l['region']
                if a>=c or b>=e:
                    raise ValueError('Región invertida')
        if publicable and f['uso']!='excluido':
            if f['estado_revision'] in ('pendiente','rechazado'):
                raise ValueError('Revisión pendiente')
            if f['estado_revision']=='humano' and huella(normalizar(f)) not in revisados:
                raise ValueError('Falta constancia humana')
            if (f['metodo_extraccion']!='texto' or f.get('metadatos',{}).get('requiere_revision_visual')) and f['estado_revision']!='humano':
                raise ValueError('Requiere revisión visual')
            if intento_inyeccion(normalizar(f).decode()):
                raise ValueError('Bloque sospechoso '+f['clave'])
    vistos=set()
    for r in p['relaciones']:
        fin=r['destino']
        id_=(r['origen'],normalizar(fin),r['tipo'])
        if r['origen'] not in nodos or id_ in vistos or fin.get('juego',d['juego'])!=d['juego']:
            raise ValueError('Relación inválida')
        if 'juego' not in fin and (fin['clave'] not in nodos or fin['clave']==r['origen']):
            raise ValueError('Destino inválido')
        if publicable and r['estado_revision'] not in ('automatico','humano'):
            raise ValueError('Enlace pendiente')
        if publicable and r['estado_revision']=='humano' and huella(normalizar(r)) not in revisados:
            raise ValueError('Falta constancia humana')
        vistos.add(id_)
    return firmas(p)
