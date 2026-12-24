"""Extracción offline. PyMuPDF es una dependencia exclusiva de ingesta."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

from scripts.documental import validar, normalizar, huella

SWU = 'star_wars_unlimited'
# Valores verificados contra la lista de aspectos del propio documento 9.0.
ICONOS = {'\uf6d9':'Exhaust', '\uf6da':'Unique'}
for par, nombre in zip(('dc d4','de d6','db d3','dd d5','df d7','e0 d8','d1 d2'),
                       ('Vigilance','Command','Aggression','Cunning','Villainy','Heroism','Resource')):
    ICONOS['\uf6e1\uf6d0'+''.join(chr(0xf600+int(b,16)) for b in par.split())+'\uf6e1']=nombre

def limpio(texto):
    return ' '.join(texto.split())


def simbolos(texto):
    cambios=[]
    for signo, nombre in ICONOS.items():
        patron=r'\s*'.join(signo)
        for literal in set(re.findall(patron,texto)):
            cambios.append(dict(original=literal,sustitucion='['+nombre+']',motivo='Glifo de la fuente SWU 9.0'))
            texto=texto.replace(literal,'['+nombre+']')
    if re.search('[\ue000-\uf8ff\ufffd]',texto):
        raise ValueError('Símbolo desconocido')
    return limpio(texto),sorted(cambios,key=lambda c:c['original'])


def unidades(doc):
    """Perfil por sangrías. Las hojas se forman después de unir las páginas."""
    filas=[]
    for pagina in range(4,len(doc)+1):
        bloques=doc[pagina-1].get_text('blocks')
        if not bloques[0][4].startswith('CONTENTS') or 'StarWarsUnlimited.com' not in bloques[-1][4]:
            raise ValueError(f'Plantilla inesperada en página {pagina}')
        for x,_,_,_,texto,*_ in bloques[1:-1]:
            if pagina==56 and texto.startswith('©'):
                continue
            t=limpio(texto)
            if not t:
                continue
            m=re.match(r'^(\d+)\.\s+(.+)',t)
            if x<95 and m:
                nivel=1 if x<49 else 2 if x<72 else 3
                filas.append((nivel,m[1],[(pagina,texto)]))
            else:
                filas[-1][2].append((pagina,texto))
    return filas


def ventanas(partes, limite=1420):
    """Cortar por subapartado o frase, nunca por posición ciega."""
    if len(limpio(' '.join(t for _,t in partes)))<=limite:
        return [partes]
    bloques=[]
    for p,t in partes:
        if not bloques or re.match(r'^(?:[a-z]+\.\s|For example|Example:|•)',t.strip(),re.I):
            bloques.append([])
        bloques[-1].append((p,t))
    resultado=[]
    for bloque in bloques:
        largo=len(limpio(' '.join(t for _,t in bloque)))
        if largo>limite:
            texto=limpio(' '.join(t for _,t in bloque))
            if len(set(p for p,_ in bloque))!=1:
                raise ValueError('Revisar cláusula multipágina extensa')
            trozos=re.split(r'(?<=\.) (?=[A-Z“])',texto)
            if max(map(len,trozos))>limite:
                raise ValueError('Cláusula indivisible')
            resultado.extend([[(bloque[0][0],t)] for t in trozos])
        elif resultado and len(limpio(' '.join(t for _,t in resultado[-1])))+1+largo<=limite:
            resultado[-1].extend(bloque)
        else:
            resultado.append(bloque[:])
    return resultado


def paquete_swu(doc, archivo):
    if len(doc)!=56 or '9.0' not in doc[0].get_text():
        raise ValueError('Se requiere SWU 9.0')
    fichas=[]
    relaciones=[]
    ruta=[]
    titulos=[]
    ref_clave={}
    def alta(partes,ref,titulo,uso,tipo,padre=None):
        clave='f'+str(len(fichas)+1)
        item=dict(clave=clave,orden=len(fichas)+1,referencia=ref,titulo=titulo,
                  uso=uso,tipo=tipo,metodo_extraccion='texto',estado_revision='automatico',
                  localizadores=[dict(pagina=p,impresa=str(p)) for p in sorted(set(p for p,_ in partes))])
        if padre:
            item['padre']=padre
        if uso!='estructura':
            item['contenido_original']=''.join(t if t.endswith('\n') else t+'\n' for _,t in partes)
            normal,cambios=simbolos(item['contenido_original'])
            item['contenido_normalizado']=normal
            if cambios:
                item['metadatos']=dict(transformaciones=cambios)
        fichas.append(item)
        return clave

    for nivel,numero,partes in unidades(doc):
        ruta=ruta[:nivel-1]+[numero]
        if len(ruta)!=nivel:
            raise ValueError('Salto de nivel')
        ref='.'.join(ruta)
        if ref in ref_clave:
            raise ValueError('Referencia repetida '+ref)
        padre=ref_clave.get('.'.join(ruta[:-1]))
        rotulo=simbolos(partes[0][1])[0].split(' ',1)[1]
        if nivel<3:
            titulos=titulos[:nivel-1]+[rotulo]
            ref_clave[ref]=alta(partes,ref,rotulo,'estructura','seccion',padre)
            continue
        titulo=' / '.join(titulos)
        if len(rotulo)<55 and not rotulo.endswith(('.',':',';')):
            titulo+=' / '+rotulo
        lotes=ventanas(partes)
        if len(lotes)>1:
            padre=alta(partes,ref,titulo,'estructura','seccion',padre)
        for lote in lotes:
            ejemplo=limpio(lote[0][1]).lower().startswith('for example') and len(lote)==1
            id_=alta(lote,ref,titulo,'apoyo' if ejemplo else 'evidencia',
                     'ejemplo' if ejemplo else 'regla',padre)
            ref_clave.setdefault(ref,id_)
            if ejemplo:
                relaciones.append(dict(origen=id_,destino=dict(clave=ref_clave[ref]),tipo='ejemplo',
                                       origen_relacion='explicita',estado_revision='automatico'))
    faltan=set(range(4,57))-{p['pagina'] for f in fichas if f['uso']!='estructura' for p in f['localizadores']}
    if faltan or len(ruta)!=3 or ruta[0]!='12':
        raise ValueError('Cobertura incompleta')
    avisos=set()
    for f in fichas:
        t=f.get('contenido_normalizado','')
        for destino in sorted(set(re.findall(r'\b[Ss]ee (?:[Rr]ule )?(\d+(?:\.\d+){1,2})',t))):
            if destino not in ref_clave:
                avisos.add(destino)
            elif ref_clave[destino]!=f['clave']:
                # El índice del capítulo 8 en v9 no siempre coincide con sus remisiones.
                # Resolver por título como pista. Nunca modificar el texto de la fuente.
                origen='explicita'
                meta={}
                for rotulo in ('Modifiers','Indirect Damage','Unique, Unique Icon','The Force','Copy'):
                    if re.search(r'(?i)See '+re.escape(destino)+r'\.?\s+'+re.escape(rotulo)+r'\b',t):
                        candidatos=[k for k in fichas if k['uso']=='estructura' and
                                    k['titulo'].casefold().startswith(rotulo.casefold())]
                        if len(candidatos)==1 and candidatos[0]['referencia']!=destino:
                            meta={'ancla_origen':'See '+destino+' '+rotulo}
                            destino=candidatos[0]['referencia']
                            origen='inferida'
                relaciones.append(dict(origen=f['clave'],destino=dict(clave=ref_clave[destino]),
                                        tipo='referencia',origen_relacion=origen,metadatos=meta,
                                        estado_revision='automatico'))
    relaciones.append(dict(origen=ref_clave['7.5.10'],destino=dict(clave=ref_clave['7.5.11']),
                            tipo='excepcion',origen_relacion='explicita',estado_revision='automatico',
                            metadatos=dict(ancla_origen='7.5.11.c',condicion='Attacker with Saboteur')))
    datos=dict(juego=SWU,familia='reglamento_general',idioma='en',ambito='general',
               nombre=archivo.stem,version='9.0',tipo='reglamento',fuente='archivo:'+archivo.name,
               sha256_archivo=huella(archivo.read_bytes()),perfil_ingesta='swu-9-jerarquia-1',
               modelo_embedding='gemini-embedding-001',dimensiones=768,
               metadatos=dict(autoridad='oficial',paginas_pdf=len(doc),
                              evidencia_vigencia='Edición 9.0 de referencia del corpus del proyecto'))
    return dict(contrato='tcg.documento.v1',documento=datos,fragmentos=fichas,relaciones=relaciones),sorted(avisos)

def etiquetas(pix):
    """Conservar tinta negra sobre etiquetas coloreadas antes del OCR."""
    from PIL import Image,ImageChops
    from io import BytesIO
    rgb=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    r,g,b=rgb.split()
    mono=ImageChops.lighter(r,ImageChops.lighter(g,b))
    out=BytesIO()
    mono.convert('RGB').save(out,format='PNG')
    return out.getvalue()


def ocr_paginas(doc,paginas,carpeta,contraste=False):
    import base64
    import subprocess
    carpeta.mkdir(exist_ok=True,parents=True)
    comando=['powershell.exe','-NoProfile','-File',str(ROOT/'scripts/ocr_local.ps1')]
    with subprocess.Popen(comando,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        for i in paginas:
            f=carpeta/f'{i}.json'
            if f.exists():
                continue
            pix=doc[i-1].get_pixmap(dpi=210 if contraste else 180)
            proc.stdin.write(base64.b64encode(etiquetas(pix) if contraste else pix.tobytes('png'))+b'\n')
            proc.stdin.flush()
            datos=json.loads(proc.stdout.readline())
            f.write_bytes(normalizar(datos))
        proc.stdin.close()
        if proc.wait(timeout=15):
            raise RuntimeError('No se pudo completar OCR')


PERFILES={
    'MagicCompRules 20261106.pdf':('magic_the_gathering','20261106'),
    'flesh and blood manual.pdf':('flesh_and_blood','2.15.1'),
    'lorcana rules.pdf':('disney_lorcana','2.3.0'),
    'rule_comprehensive_one_piece.pdf':('one_piece_card_game','1.2.1'),
    'CBP_Comp_Rules_v1.pdf':('cyberpunk_tcg','1'),
    'digimon_manual.pdf':('digimon',None),
    'SWH_Comp_Rules_v9_0.pdf':(SWU,'9.0'),
}

REGLA=re.compile(r'^((?:\d+[.-])+\d+[a-z]?|\d{3}[a-z]?)\.?(?:\s+|$)',re.I)


def bloques_texto(paginas):
    """Estrategias comunes de numeración, encabezado, FAQ y párrafo."""
    bloques=[]
    for pagina,texto in paginas:
        for linea in texto.splitlines():
            t=limpio(linea)
            if not t or t.isdigit():
                continue
            m=REGLA.match(t)
            tipo='regla'
            if re.match(r'^(?:Q|P|Question|Pregunta)\s*[:.]',t,re.I):
                tipo='pregunta'
            elif re.match(r'^(?:A|R|Answer|Respuesta)\s*[:.]',t,re.I):
                tipo='respuesta'
            elif re.match(r'^(?:Example|Ejemplo)\b',t,re.I):
                tipo='ejemplo'
            elif not m and len(t)<100 and t.isupper():
                tipo='seccion'
            elif not m and bloques and bloques[-1][0]!='seccion' and len(bloques[-1][2][-1][1])+len(t)<1000:
                bloques[-1][2].append((pagina,t))
                continue
            bloques.append((tipo,m[1] if m else None,[(pagina,t)]))
    return bloques


def borrador(doc,archivo,juego,version,carpeta,ocr=False):
    """Perfiles de diagnóstico. Ningún texto pendiente puede pasar a producción."""
    digest=huella(archivo.read_bytes())
    imagenes=[]
    paginas=[]
    cortes={}
    for pagina in doc:
        i=pagina.number+1
        texto=pagina.get_text()
        if juego=='disney_lorcana':
            texto=re.sub(r'^.*?Shepard\.\s*\d+\s*','',texto,flags=re.S)
        if juego=='flesh_and_blood':
            etiqueta=texto.strip().split('\n')[-1].strip()
            if etiqueta.isdigit():
                cortes[i]=etiqueta
        if not texto.strip() and pagina.get_images() or (juego=='cyberpunk_tcg' and 3<=i<=50):
            imagenes.append(i)
        if texto.strip():
            paginas.append((i,texto))
    cache=carpeta/('etiquetas' if juego=='cyberpunk_tcg' else 'ocr')/digest
    if imagenes and ocr:
        ocr_paginas(doc,imagenes,cache,contraste=juego=='cyberpunk_tcg')
    fichas=[]
    enlaces=[]
    padres={}
    actual=None
    pregunta=None
    for tipo,ref,partes in bloques_texto(paginas):
        if juego=='disney_lorcana' and partes[0][0]>=54:
            tipo='historial'
        padre=actual
        if ref:
            anterior=re.sub(r'(?:[a-z]$|[.-]\d+$)','',ref,flags=re.I)
            padre=padres.get(anterior,actual)
        # Ante una cláusula aún sin analizar se mantiene el párrafo íntegro en
        # el borrador privado. No se vectoriza ni se autoriza el fragmento.
        try:
            grupos=ventanas(partes)
        except ValueError:
            grupos=[partes]
        for lote in grupos:
            texto='\n'.join(t for _,t in lote)
            paginas_f=sorted(set(n for n,_ in lote))
            local=[dict(pagina=n,**({'impresa':cortes[n]} if n in cortes else {})) for n in paginas_f]
            clave='f'+str(len(fichas)+1)
            uso={'historial':'excluido','ejemplo':'apoyo','seccion':'estructura','pregunta':'estructura'}.get(tipo,'evidencia')
            item=dict(clave=clave,orden=len(fichas)+1,tipo=tipo,uso=uso,localizadores=local,
                      titulo=limpio(texto)[:110],contenido_original=texto,contenido_normalizado=limpio(texto),
                      metodo_extraccion='texto',estado_revision='pendiente')
            if ref:
                item['referencia']=ref
                padres[ref]=clave
            if tipo=='seccion':
                actual=clave
            elif tipo=='pregunta':
                pregunta=clave
            elif tipo=='respuesta' and pregunta:
                padre=pregunta
            if padre and tipo!='seccion':
                item['padre']=padre
            if tipo=='ejemplo' and fichas and fichas[-1]['uso']=='evidencia':
                enlaces.append(dict(origen=clave,destino=dict(clave=fichas[-1]['clave']),
                                    tipo='ejemplo',origen_relacion='inferida',estado_revision='pendiente'))
            fichas.append(item)
    for n in imagenes:
        f=cache/f'{n}.json'
        if not f.exists():
            raise ValueError(f'Falta transcripción visual de la página {n}')
        datos=json.loads(f.read_bytes())
        if not datos['texto'].strip():
            raise ValueError(f'OCR vacío en página {n}')
        fichas.append(dict(clave='visual'+str(n),orden=len(fichas)+1,tipo='figura',uso='apoyo',
                           localizadores=[dict(pagina=n)],contenido_original=datos['texto'],
                           contenido_normalizado=limpio(datos['texto']),metodo_extraccion='ocr',
                           estado_revision='pendiente',metadatos=dict(requiere_revision_visual=True,
                               observaciones=['Idioma del motor OCR '+datos['idioma']])))
    meta=dict(juego=juego,familia='reglamento_general',idioma='en',ambito='general',
              nombre=archivo.stem,tipo='guia' if juego=='digimon' else 'reglamento',
              fuente='archivo:'+digest,sha256_archivo=digest,perfil_ingesta='borrador-1',
              modelo_embedding='gemini-embedding-001',dimensiones=768,
              metadatos=dict(autoridad='complementaria',paginas_pdf=len(doc)))
    if version:
        meta['version']=version
    return dict(contrato='tcg.documento.v1',documento=meta,fragmentos=fichas,relaciones=enlaces)


def extraer(archivo,carpeta,ocr=False):
    import pymupdf
    juego,version=PERFILES[archivo.name]
    with pymupdf.open(archivo) as doc:
        if juego==SWU:
            p,avisos=paquete_swu(doc,archivo)
            if avisos:
                raise ValueError('Referencias no resueltas')
        else:
            p=borrador(doc,archivo,juego,version,carpeta,ocr)
        validar(p,archivo,publicable=juego==SWU)
        return p


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archivo',type=Path)
    parser.add_argument('destino',type=Path)
    parser.add_argument('--ocr-local',action='store_true')
    args=parser.parse_args()
    if args.destino.resolve().is_relative_to(ROOT):
        parser.error('Guardar fuera del proyecto')
    paquete=extraer(args.archivo,args.destino.parent,args.ocr_local)
    with args.destino.open('xb') as f:
        f.write(normalizar(paquete))
    print('Fragmentos',len(paquete['fragmentos']),'relaciones',len(paquete['relaciones']))
