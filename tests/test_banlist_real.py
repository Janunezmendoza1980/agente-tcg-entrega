import herramienta

def test_formato_especifico():
    r=herramienta.consultar_banlist({'juego':'magic_the_gathering','carta':'THE ONE RING','formato':'modern'})
    text=herramienta.formatear_banlist(r)
    assert 'Modern' in text and 'PROHIBIDA' in text and 'magic.wizards.com' in text

def test_otro_formato_desconocido():
    r=herramienta.consultar_banlist({'juego':'magic_the_gathering','carta':'The One Ring','formato':'Standard'})
    assert 'desconocida' in herramienta.formatear_banlist(r)

def test_sin_formato_muestra_alcance():
    r=herramienta.consultar_banlist({'juego':'digimon_card_game','carta':'BT15-003 Nyaromon'})
    assert 'torneos oficiales' in herramienta.formatear_banlist(r)

def test_carta_no_registrada():
    r=herramienta.consultar_banlist({'juego':'magic_the_gathering','carta':'Carta no registrada'})
    assert 'desconocida' in herramienta.formatear_banlist(r)


def test_triple_dark_raid_premier_distingue_rotacion():
    r = herramienta.consultar_banlist({'juego': 'star_wars_unlimited',
                                      'carta': 'Triple Dark Raid', 'formato': 'Premier'})
    texto = herramienta.formatear_banlist(r)
    assert 'ROTACIÓN' in texto and '2026-03-13' in texto
    assert 'REIMPRESIÓN' in texto and 'starwarsunlimited.com' in texto
