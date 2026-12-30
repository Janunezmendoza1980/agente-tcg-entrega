from galeria_swu import correcciones


def test_errata_sin_texto_modificado():
    nota = dict(categoria='errata', zona='rasgos', texto='(ERRATA) Añade un rasgo.', idioma='es')
    assert correcciones(dict(notas=[nota, nota, dict(nota, categoria='aclaracion')])) == [
        ('Rasgos', 'Añade un rasgo.')]


def test_erratas_por_cara_y_nombre():
    ficha = dict(titulos={'es_corregido': ['Nombre nuevo', None]}, textos={
        'reverso': dict(texto='Updated', idioma='en', corregido=True),
        'anverso': dict(texto='Original', idioma='es', corregido=False)})
    assert correcciones(ficha) == [('Texto vigente · Reverso · EN', 'Updated'),
                                   ('Texto vigente · Nombre', 'Nombre nuevo')]


def test_sin_errata():
    assert correcciones(dict(notas=[dict(categoria='aclaracion', texto='Ejemplo')])) == []
