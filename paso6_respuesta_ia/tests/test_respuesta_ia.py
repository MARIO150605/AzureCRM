import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx2
import pytest
from openai import RateLimitError

import config
from servicios import respuesta_ia, traductor
from servicios.errores import ErrorServicio


def test_prompt_se_lee_del_fichero():
    prompt = respuesta_ia.cargar_prompt()
    assert "120 palabras" in prompt
    assert "reembolsos" in prompt
    assert "Equipo de Atención al Cliente" in prompt


def test_respuesta_simulada_en_italiano_y_traduccion():
    borrador = respuesta_ia.generar_respuesta("Come posso fare?", "it", "consulta")
    assert borrador.startswith("Grazie per la tua domanda.")
    assert borrador.endswith("Equipo de Atención al Cliente")
    assert len(borrador.split()) <= 120
    traduccion = traductor.traducir_a_espanol(borrador, "it")
    assert traduccion["texto_es"].startswith("Gracias por tu consulta.")


@pytest.fixture
def cliente_foundry(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "AZURE_OPENAI_ENDPOINT", "https://foundry.example.invalid/")
    monkeypatch.setattr(config, "AZURE_OPENAI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(config, "AZURE_OPENAI_DEPLOYMENT_NAME", "despliegue-docente")
    monkeypatch.setattr(config, "AZURE_OPENAI_API_VERSION", "v1")
    fabrica = MagicMock()
    monkeypatch.setattr(respuesta_ia, "OpenAI", fabrica)
    return fabrica, fabrica.return_value.__enter__.return_value


def test_api_real_usa_endpoint_version_despliegue_y_prompt(cliente_foundry):
    fabrica, cliente = cliente_foundry
    cliente.responses.create.return_value = SimpleNamespace(
        status="completed", output_text=" Thanks for your suggestion.\n\nEquipo de Atención al Cliente ",
    )
    borrador = respuesta_ia.generar_respuesta("A useful suggestion", "en", "sugerencia")
    assert borrador == "Thanks for your suggestion.\n\nEquipo de Atención al Cliente"
    fabrica.assert_called_once_with(
        base_url="https://foundry.example.invalid/openai/v1/",
        api_key="clave-de-prueba", timeout=30, max_retries=0,
    )
    cliente.responses.create.assert_called_once()
    argumentos = cliente.responses.create.call_args.kwargs
    assert argumentos["model"] == "despliegue-docente"
    assert argumentos["instructions"] == respuesta_ia.cargar_prompt()
    assert argumentos["store"] is False
    assert json.loads(argumentos["input"]) == {
        "idioma": "en", "tipo": "sugerencia", "nota": "A useful suggestion",
    }


def test_cuota_cero_muestra_error_sin_detalles_del_sdk(cliente_foundry):
    _, cliente = cliente_foundry
    respuesta = httpx2.Response(429, request=httpx2.Request("POST", "https://foundry.example.invalid/"))
    cliente.responses.create.side_effect = RateLimitError("detalle interno", response=respuesta, body=None)
    with pytest.raises(ErrorServicio, match="0 TPM") as capturado:
        respuesta_ia.generar_respuesta("Una nota", "es", "consulta")
    assert "detalle interno" not in str(capturado.value)


@pytest.mark.parametrize(("estado", "salida", "aviso"), [
    ("incomplete", "", "respuesta completa"),
    ("completed", "palabra " * 121, "120 palabras"),
])
def test_no_muestra_respuesta_incompleta_o_larga(cliente_foundry, estado, salida, aviso):
    _, cliente = cliente_foundry
    cliente.responses.create.return_value = SimpleNamespace(status=estado, output_text=salida)
    with pytest.raises(ErrorServicio, match=aviso):
        respuesta_ia.generar_respuesta("Una nota", "es", "consulta")
