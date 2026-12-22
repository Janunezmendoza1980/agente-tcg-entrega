"""Prueba de integración de solo lectura. Usa el cliente del proyecto y la BD configurada."""
import os

from cliente_mcp_banlist import buscar_cartas_swu, consultar_cartas_swu


def main():
    vader = buscar_cartas_swu('Darth Vader', limite=12)
    assert vader['estado'] == 'ambigua'
    assert all('en' in c['imagenes']['anverso'] for c in vader['candidatas'])
    assert {c['codigo_ref'] for c in vader['candidatas']} >= {'SOR-087','SOR-010','JTL-006','JTL-142'}
    print('Vader, opciones disponibles:', vader['total'])
    lote = consultar_cartas_swu(['SOR-087', 'Darth Vader — Al mando de la Primera Legion',
                                 'Outland TIE Vanguard', 'Vanguardia de TIE Forasteros',
                                 'JTL_094', 'SOR-010', 'JTL-106', 'SHD-204', 'JTL-086',
                                 'SOR-999', 'Luke Skywalker', 'SOR-T001'])
    resultados, fichas = lote['resultados'], lote['fichas']
    assert len(resultados) == 12 and len(fichas) == 8
    for a,b in [(0,1),(2,3)]:
        assert resultados[a]['carta_id'] == resultados[b]['carta_id']
    assert resultados[9]['estado'] == 'sin_coincidencia'
    assert resultados[10]['estado'] == 'ambigua'
    codigos = {f['codigo_ref']:f for f in fichas.values()}
    assert len(codigos['SOR-087']['notas']) == 6
    assert 'Maldad' in codigos['SOR-087']['textos']['anverso']['texto']
    assert 'reverso' in codigos['SOR-010']['textos']
    assert set(codigos['SOR-010']['imagenes']['reverso']) == {'es','en'}
    assert 'reverso' not in codigos['SOR-087']['imagenes']
    assert 'Pilotaje' in codigos['JTL-094']['textos']['accion_epica']['texto']
    assert 2 in codigos['JTL-106']['aspectos'].values()
    assert codigos['SHD-204']['textos']['anverso']['corregido']
    assert 'Contrabando' in codigos['SHD-204']['textos']['anverso']['texto']
    assert 'Pilotaje' in codigos['JTL-086']['textos']['accion_epica']['texto']
    assert 'SOR-T001' in codigos
    print('Lote ES/EN, dobles aspectos, fichas, erratas, reverso y pilotaje correctos.')
    uid = resultados[0]['carta_id']
    notas = consultar_cartas_swu(uid, idioma='en', detalle='notas')['fichas'][uid]
    assert len(notas['notas']) == 6 and 'textos' not in notas
    assert all(n['idioma']=='en' for n in notas['notas'])
    print('Recuperación por UUID y notas en inglés correcta.')
    if vader['total'] > 4:
        comprobar_ampliacion()


def comprobar_ampliacion():
    sets = 'TWI LOF IBH SEC LAW TS26 ASH HMW IC27'.split()
    refs = [s + '-001' for s in sets] + ['Nala Se — Clone Engineer', 'IC27-194', 'SOR-246']
    bloque = consultar_cartas_swu(refs)
    r = bloque['resultados']
    assert all(x['estado'] == 'identificada' for x in r)
    assert r[0]['carta_id'] == r[9]['carta_id']
    assert r[10]['carta_id'] == r[11]['carta_id']
    for pos, ref in enumerate(refs[:9]):
        ficha = bloque['fichas'][r[pos]['carta_id']]
        assert ficha['codigo_ref'] == ref and ficha['textos'] and ficha['imagenes']['anverso']['en']
        print(ref, ficha['nombre'], ficha['subtitulo'], ficha['idioma'])
    por_nombre = buscar_cartas_swu('Nala Se — Clone Engineer')
    assert por_nombre['estado'] == 'identificada'
    assert por_nombre['candidatas'][0]['codigo_ref'] == 'TWI-001'
    print('Nala Se encontrada por título completo y reimpresión IC27-194 verificada.')
    comprobar_catalogo_es()


def comprobar_catalogo_es():
    lote = consultar_cartas_swu([
        'Comandos imperiales', 'Omega — Cierra los ojos y concéntrate', 'HMW-088', 'HMW-263',
        'Defensa atenta', 'Debilidad', 'Bestia', 'HMW-043', 'IC27-063', 'IC27-194', 'SOR-246'])
    resultados = lote['resultados']
    assert all(r['estado'] == 'identificada' for r in resultados)
    assert resultados[-1]['carta_id'] == resultados[-2]['carta_id']
    f = {x['codigo_ref']: x for x in lote['fichas'].values()}
    assert all(x['idioma'] == 'es' for x in f.values())
    assert f['HMW-006']['fuerza'] == 2 and f['HMW-006']['notas'][0]['idioma'] == 'es'
    assert f['HMW-068']['fuerza'] == 4 and f['HMW-088']['vida'] == 4 and f['HMW-263']['coste'] == 6
    assert f['IC27-046']['aspectos'] == {'Vigilance': 2}
    assert 'es' in f['HMW-006']['imagenes']['reverso']
    assert all('reverso' not in f[k]['textos'] for k in ('HMW-043','IC27-063'))
    assert 'HMW-T002' in f and 'HMW-T003' in f
    print('Catálogo ES, aclaración, aspectos, fichas y reimpresión verificados.')


if __name__ == '__main__':
    os.environ['LANGFUSE_ENABLED'] = '0'
    import config  # carga el entorno local antes de iniciar el servidor stdio
    main()
