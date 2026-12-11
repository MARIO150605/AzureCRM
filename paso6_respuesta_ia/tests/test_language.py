from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import config
from servicios import language
from servicios.errores import ErrorServicio


@pytest.mark.parametrize(("texto", "sentimiento", "tipo"), [
    ("Me han hecho un cargo DUPLICADO.", "neutral", "queja"),
    ("Les sugiero abrir los sábados.", "negative", "sugerencia"),
    ("Excelente trabajo. Muchas gracias.", "neutral", "felicitación"),
    ("¿Cómo puedo cambiar la tarifa? Gracias por su tiempo.", "positive", "consulta"),
    ("Esta atención ha sido decepcionante.", "negative", "queja"),
    ("Ha sido una gran experiencia.", "positive", "felicitación"),
    ("Solicito información de mi cuenta.", "neutral", "consulta"),
])
def test_regla_de_tipo(texto, sentimiento, tipo):
    assert language.clasificar_mensaje(texto, sentimiento) == tipo


def test_analisis_simulado():
    resultado = language.analizar_mensaje("Tengo un cargo duplicado en la factura.")
    assert resultado["sentimiento"] == "negative"
    assert sum(resultado["puntuaciones"].values()) == pytest.approx(1)
    assert "cargo duplicado" in resultado["frases"]


@pytest.fixture
def cliente_language(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "LANGUAGE_ENDPOINT", "https://language.example.invalid")
    monkeypatch.setattr(config, "LANGUAGE_KEY", "clave-de-prueba")
    fabrica = MagicMock()
    monkeypatch.setattr(language, "TextAnalyticsClient", fabrica)
    return fabrica, fabrica.return_value.__enter__.return_value


def test_analisis_real_usa_espanol_y_lee_ambas_respuestas(cliente_language):
    fabrica, cliente = cliente_language
    cliente.analyze_sentiment.return_value = [
        SimpleNamespace(is_error=False, sentiment="mixed", confidence_scores=SimpleNamespace(
            positive=0.42, neutral=0.06, negative=0.52,
        ))
    ]
    cliente.extract_key_phrases.return_value = [
        SimpleNamespace(is_error=False, key_phrases=["servicio", "entrega"])
    ]

    assert language.analizar_mensaje("Una nota") == {
        "sentimiento": "mixed", "etiqueta": "Mixto", "frases": ["servicio", "entrega"],
        "puntuaciones": {"Positivo": 0.42, "Neutro": 0.06, "Negativo": 0.52},
    }
    assert fabrica.call_args.kwargs["endpoint"] == "https://language.example.invalid"
    assert fabrica.call_args.kwargs["credential"].key == "clave-de-prueba"
    cliente.analyze_sentiment.assert_called_once_with(["Una nota"], language="es")
    cliente.extract_key_phrases.assert_called_once_with(["Una nota"], language="es")


def test_analisis_real_controla_error_por_documento(cliente_language):
    _, cliente = cliente_language
    cliente.analyze_sentiment.return_value = [SimpleNamespace(is_error=True)]
    with pytest.raises(ErrorServicio, match="no pudo analizar"):
        language.analizar_mensaje("Una nota")
    cliente.extract_key_phrases.assert_not_called()
