from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import config
from servicios import traductor, vision


@pytest.mark.parametrize(("muestra", "idioma", "fragmento"), [
    ("queja_es", "es", "cargo duplicado"),
    ("complaint_en", "en", "Tres visitas"),
    ("suggestion_fr", "fr", "aplicación móvil"),
    ("beschwerde_de", "de", "entrega lleva retraso"),
    ("consulta_it", "it", "cambiar la tarifa"),
])
def test_traduccion_simulada(muestra, idioma, fragmento):
    original = vision.extraer_texto(f"{muestra}.jpg", b"")
    resultado = traductor.traducir_a_espanol(original)
    assert resultado["idioma"] == idioma
    assert resultado["confianza"] is None
    assert fragmento in resultado["texto_es"]


@pytest.mark.parametrize("origen", [None, "en"])
def test_traduccion_real_solicita_es_y_lee_el_resultado(monkeypatch, origen):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "TRANSLATOR_ENDPOINT", "https://traductor.example.invalid")
    monkeypatch.setattr(config, "TRANSLATOR_KEY", "clave-de-prueba")
    monkeypatch.setattr(config, "TRANSLATOR_REGION", "westeurope")
    fabrica = MagicMock()
    cliente = fabrica.return_value.__enter__.return_value
    cliente.translate.return_value = [
        SimpleNamespace(
            detected_language=None if origen else SimpleNamespace(language="en", score=0.98),
            translations=[SimpleNamespace(text="Gracias", language="es")],
        )
    ]
    monkeypatch.setattr(traductor, "TextTranslationClient", fabrica)

    assert traductor.traducir_a_espanol("Thank you", origen) == {
        "idioma": "en", "confianza": None if origen else 0.98, "texto_es": "Gracias",
    }
    assert fabrica.call_args.kwargs["endpoint"] == "https://traductor.example.invalid"
    assert fabrica.call_args.kwargs["credential"].key == "clave-de-prueba"
    assert fabrica.call_args.kwargs["region"] == "westeurope"
    cliente.translate.assert_called_once_with(["Thank you"], to_language=["es"], from_language=origen)
