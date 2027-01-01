from visor_jc import entradas, enlazar, tabla

DOC = 'SWH_Comp_Rules_v9_0'


def regla(ref,pag,n,texto):
    return dict(documento=DOC,referencia=ref,paginas=pag,chunk=n,extracto=texto,version='9.0')


def test_sion_krennic():
    fuentes = [regla('8.11.1','41',463,'Last known information'),
               regla('7.6.14','36',404,'When defeated a. One b. Two c. Three d. Four'),
               regla('6.3.5','27',327,'e. After dealing all combat damage'),
               regla('6.3.5','26-27',326,'End attack a. One b. Two c. Three d. Four')]
    items=entradas(fuentes)
    assert len(items)==12
    assert items[-1]['ref']=='6.3.5.e' and 'End attack' in items[-1]['contexto']
    html=tabla(items,'#jc-regla-t-')
    assert html.count('jc-fila')==3 and html.count('jc-doc')==1
    assert html.count('<a ')==12 and '26-27' in html
    for paginas in ('págs. 41, 36','pp. 41, 36'):
        assert enlazar(f'{DOC}, {paginas}',fuentes,'t')=='[§ 8.11.1](#jc-regla-t-0) · [§ 7.6.14](#jc-regla-t-1)'
    for paginas in ('pág. 26-27','pp. 26–27','p. 27'):
        assert enlazar(f'{DOC}, {paginas}',fuentes,'t')=='[§ 6.3.5](#jc-regla-t-6)'
    assert enlazar('§ 6.3.5.e',fuentes,'t')=='[§ 6.3.5.e](#jc-regla-t-11)'


def test_pagina_ambigua_y_cita_exacta():
    fuentes=[regla('1.1','4',1,'Example'),regla('1.2','4',2,'Next')]
    assert enlazar(f'{DOC}, pág. 4',fuentes,'k')=='[pág. 4](#jc-regla-k-0,1)'
    assert enlazar(f'{DOC}, pág. 4 · § 1.2',fuentes,'k')=='[§ 1.2](#jc-regla-k-1)'
    assert '#jc-' not in enlazar(f'{DOC}, pág. 42',fuentes,'k')


def test_no_mezclar_ediciones_ni_fragmentos_ausentes():
    a=regla('1.2','4',2,'First')
    assert len(entradas([a,dict(a,chunk=3,revision_id='otra')]))==2
    assert len(entradas([a,dict(a,chunk=5)]))==2
    assert '<script>' not in tabla(entradas([dict(a,documento='<script>')]),'#jc-')


def test_orden_natural_conserva_destinos():
    fuentes=[regla('10.2','51',4,'Ten'),regla('6.10','33',3,'Second'),regla('6.3','31',2,'First')]
    html=tabla(entradas(fuentes),'#jc-')
    assert html.index('§ 6.3') < html.index('§ 6.10') < html.index('§ 10.2')
    assert 'href="#jc-2">§ 6.3' in html
