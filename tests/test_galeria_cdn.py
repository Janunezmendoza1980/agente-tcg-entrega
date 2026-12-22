"""El navegador debe admitir exactamente las mismas URL de prueba que el MCP."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from imagenes_swu import url_cdn


@pytest.mark.skipif(not shutil.which('node'), reason='Requiere Node para evaluar el filtro de la galería')
def test_filtro_del_navegador_coincide_con_el_inventario():
    carpeta = 'https://cdn.svc.asmodee.net/production-payload-swu/card_medias/'
    urls = [carpeta + f for f in ('Comandos%20imperiales_ES.png', '01_Ficha-ES.png',
                                'a.svg', 'x/otra.png', 'a.png?x=3', 'x%2Fa.png', '../x.png')]
    urls.extend(['https://cdn.starwarsunlimited.com//abc.png',
                 'https://cdn.svc.asmodee.net.example.com/production-payload-swu/card_medias/a.png'])
    fuente = (Path(__file__).resolve().parents[1] / 'assets' / 'galeria_swu.js').read_text('utf8')
    filtro = fuente[fuente.index('const valida ='):fuente.index('for (const carta of')]
    js = filtro + '\nconsole.log(JSON.stringify(' + json.dumps(urls) + '.map(valida)))'
    resultado = subprocess.check_output(['node', '-e', js], text=True)
    assert json.loads(resultado) == [bool(url_cdn(u)) for u in urls]
