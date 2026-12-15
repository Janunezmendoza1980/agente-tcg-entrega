import config


def test_flash35_usa_nivel_compatible():
    ajuste = config.configuracion_razonamiento("gemini-3.5-flash")
    assert ajuste.thinking_level == "MINIMAL"
    assert ajuste.thinking_budget is None


def test_modelo_anterior_conserva_su_configuracion():
    ajuste = config.configuracion_razonamiento("gemini-3.8-flash")
    assert ajuste.thinking_budget == 0
    assert ajuste.thinking_level is None
