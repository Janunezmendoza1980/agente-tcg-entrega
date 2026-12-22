from datetime import date
import json

import pytest

import scripts.actualizar_swu as sync
from scripts.catalogo_swu import catalogo, espanol, notas_oficiales, plano
from cartas_swu_db import _referencia
from imagenes_swu import url_cdn

CDN = 'https://cdn.svc.asmodee.net/production-payload-swu/card_medias/'
HOY = date(2026, 12, 22)


def carta():
    return dict(id='ABC_001', setCode='ABC', cardNumber='1', variantType='Standard',
                type='Unit', name='Test', subtitle=None, cost=2, power=1, hp=2,
                type2=None, arena='Ground', traits=[], isUnique=False, doubleSided=False,
                aspects=['Command'], keywords=[], externalUid='13', frontText='Draw a card.',
                backText=None, deployBox=None, epicAction=None, additionalRulings=[],
                frontImageUrl=CDN + 'Test_EN.png', backImageUrl=None)


def oficial():
    return dict(cardNumber=1, legacyUid='13', set=dict(code='ABC', releaseDate='2026-12-22'),
                locale='es', variantType=dict(slug='standard'), cardImage=dict(url=CDN+'Mi carta_ES.png'),
                card=dict(id='a'*24, title='Ejemplo', cost=2, power=1, hp=2,
                          types=[dict(slug='unit')], aspects=[dict(slug='command')],
                          abilityText_html='<p>Roba una carta.</p>',
                          reverse=dict(abilityText_html='<p>Texto ajeno</p>')))


def test_dos_cdn_y_rechazo_de_rutas():
    assert url_cdn(CDN+'Mi%20carta_ES.png')
    for valor in ('../foto.png', 'x%2Ff.png', 'x%252Ff.png', 'a.png?x=3', 'b.svg', 'x.png#id'):
        assert not url_cdn(CDN+valor)
    assert not url_cdn(CDN.replace('.net/', '.net.ejemplo/')+'a.png')


def test_simbolos_y_parrafos():
    assert plano('<p>[<i data-icon="cost_1">cost_1</i>,<i data-icon="exhaust">exhaust</i>]'
                 '</p><p>Unidad<i data-icon="heroism">heroism</i>aliada.</p>') == (
                     '[1 recurso, Agotar]\nUnidad Heroísmo aliada.')
    with pytest.raises(ValueError):
        plano('<i data-icon="otro">otro</i>')


def test_ficha_de_una_cara_sin_reverso_residual():
    v = oficial()
    t = espanol(carta(), 'uid', {'ABC_001': v})
    assert t['nombre'] == 'Ejemplo' and t['anverso'] == 'Roba una carta.'
    assert t['reverso'] is t['despliegue'] is t['imagen_reverso_url'] is None
    assert t['imagen_anverso_url'].endswith('Mi%20carta_ES.png')


@pytest.mark.parametrize('campo,valor', [('locale', 'en'), ('legacyUid', 'otro'), ('cardNumber', 2)])
def test_no_mezclar_idiomas_o_impresiones(campo, valor):
    v = oficial()
    v[campo] = valor
    with pytest.raises(ValueError):
        espanol(carta(), 'uid', {'ABC_001': v})


def test_seleccion_fecha_y_cobertura(monkeypatch):
    monkeypatch.setattr(sync, 'ESTANDAR', {})
    api = dict(sets=[dict(code='ABC', total_cards=2)],
               cards=[carta(), dict(carta(), variantType='Hyperspace')])
    of = {'ABC_001': oficial()}
    grupos, nuevos, espera = sync.seleccionar(api, of, HOY)
    assert nuevos == ['ABC'] and not espera and len(grupos) == 1
    assert len(next(iter(grupos.values()))) == 1
    for fecha in (None, '2026-12-23'):
        of['ABC_001']['set']['releaseDate'] = fecha
        assert 'ABC' in sync.seleccionar(api, of, HOY)[2]
    api['sets'][0]['total_cards'] = 3
    assert 'ABC' in sync.seleccionar(api, {'ABC_001': oficial()}, HOY)[2]


def test_catalogo_incompleto(tmp_path):
    d = {k: dict(page=1, limit=100, totalDocs=1, docs=[]) for k in ('leaders', 'bases', 'other')}
    (tmp_path/'es-1.json').write_text(json.dumps(d))
    with pytest.raises(ValueError, match='Paginación'):
        catalogo(tmp_path)


def test_nota_igual_en_ingles_o_fecha_distinta_no_se_traduce(tmp_path):
    v = oficial()
    ident = v['card']['id']
    def guardar(lang, texto, dia):
        nota = dict(id='nota', cards=[ident], noteType='ruling', date=dia,
                    noteTextPlain=texto, noteText_html='<p>'+texto+'</p>')
        d = dict(locale=lang, card=dict(id=ident,cardNotes=dict(hasNextPage=False,docs=[nota])))
        (tmp_path/(lang+'-'+ident+'.json')).write_text(json.dumps(d))
    guardar('en','Ready.', '2026-01-01')
    guardar('es','Ready.', '2026-01-01')
    assert not notas_oficiales(tmp_path,v)
    guardar('es','Prepara.', '2026-01-02')
    assert not notas_oficiales(tmp_path,v)
    guardar('es','Prepara.', '2026-01-01')
    assert notas_oficiales(tmp_path,v)['ready.'][0]=='Prepara.'


def test_errata_solo_si_cubre_zona_completa_sin_pisar_otra():
    ficha = dict(anverso='Old', correcciones={})
    oficial = dict(abilityText_html='<p>New.</p>')
    assert sync.enmienda('(ERRATA) New.',ficha,oficial) == ('anverso',{'anverso':'New.'})
    assert sync.enmienda('(ERRATA) New',ficha,oficial) == (None,{})
    ficha['correcciones']['anverso'] = 'Otra.'
    assert sync.enmienda('(ERRATA) New.',ficha,oficial) == (None,{})


def test_nuevos_codigos_y_comillas():
    assert _referencia('Ejemplo (ABC-001)',0)['codigo']=='ABC-001'
    assert _referencia('C-3PO',0)['codigo'] is None
    assert sync.canon('“played.”') == sync.canon('"played."')


def test_alta_reimpresion_nota_y_repeticion(tmp_path, monkeypatch):
    base = dict(carta(), setCode='SOR',id='SOR_001')
    nueva = dict(carta(),name='Another',additionalRulings=['A note.', 'A note.'])
    copia = dict(carta(),id='ABC_002',cardNumber='2',externalUid='14')
    api = dict(sets=[dict(code='ABC',total_cards=2)],cards=[base,nueva,copia])
    of = {'ABC_001':oficial(),'ABC_002':dict(oficial(),legacyUid='14',cardNumber=2)}
    db = [dict(Set='ABC',Number='001',Name='Another',cid='13',Power='1',Cost='2',HP='2'),
          dict(Set='ABC',Number='002',Name='Test',cid='14',Power='1',Cost='2',HP='2')]
    (tmp_path/'api.json').write_text(json.dumps(api))
    (tmp_path/'ABC.json').write_text(json.dumps(dict(data=db,total_cards=2)))
    monkeypatch.setattr(sync,'ESTANDAR',{'SOR':1})
    monkeypatch.setattr(sync,'catalogo',lambda *_: of)
    monkeypatch.setattr(sync,'notas_oficiales',lambda *_:{'a note.':('Una nota.','2026-12-22','url')})
    key = next(iter(sync.agrupar([base])))
    uid = str(sync.uuid.uuid5(sync.uuid.NAMESPACE_URL,'swu:piloto:'+key))
    cartas = {key:dict(carta_id=uid,codigo_ref='SOR-001')}
    t = dict(anverso='Draw a card.',reverso=None,accion_epica=None,despliegue=None,correcciones={})
    textos = {(uid,'en'):t,(uid,'es'):t}
    lote,espera,revision = sync.preparar(tmp_path,(cartas,textos,{},{}),HOY)
    assert not espera and not revision
    assert len(lote['swu_carta'])==len(lote['swu_nota'])==1 and len(lote['swu_texto'])==2
    assert lote['swu_referencia']==[dict(codigo='ABC-002',carta_id=uid)]
    alta=lote['swu_carta'][0]
    cartas[alta['clave_juego']]=alta
    textos.update({(x['carta_id'],x['idioma']):x for x in lote['swu_texto']})
    notas={(alta['carta_id'],'a note.'):lote['swu_nota'][0]}
    otra,_,_=sync.preparar(tmp_path,(cartas,textos,notas,{'ABC-002':uid}),HOY)
    assert not any(otra.values())
