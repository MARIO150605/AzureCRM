from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from azure.ai.vision.imageanalysis.models import VisualFeatures

import config
from servicios import vision


@pytest.mark.parametrize("transcripcion", sorted(vision.MUESTRAS.glob("*.txt")), ids=lambda p: p.stem)
def test_ocr_simulado_lee_la_transcripcion(transcripcion):
    esperado = transcripcion.read_text(encoding="utf-8").strip()
    assert vision.extraer_texto(f"{transcripcion.stem}.JPG", b"foto") == esperado


def test_ocr_simulado_generico():
    assert vision.extraer_texto("otra.jpg", b"foto") == vision.TEXTO_GENERICO


@pytest.mark.parametrize("lectura", [
    SimpleNamespace(blocks=[
        SimpleNamespace(lines=[SimpleNamespace(text="Primera"), SimpleNamespace(text="Segunda")]),
        SimpleNamespace(lines=[SimpleNamespace(text="Tercera")]),
    ]),
    None,
])
def test_ocr_real_solicita_read_y_recorre_lineas(monkeypatch, lectura):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "VISION_ENDPOINT", "https://vision.example.invalid")
    monkeypatch.setattr(config, "VISION_KEY", "clave-de-prueba")
    fabrica = MagicMock()
    cliente = fabrica.return_value.__enter__.return_value
    cliente.analyze.return_value = SimpleNamespace(read=lectura)
    monkeypatch.setattr(vision, "ImageAnalysisClient", fabrica)

    esperado = "Primera\nSegunda\nTercera" if lectura else ""
    assert vision.extraer_texto("nota.jpg", b"foto") == esperado
    assert fabrica.call_args.kwargs["endpoint"] == "https://vision.example.invalid"
    assert fabrica.call_args.kwargs["credential"].key == "clave-de-prueba"
    cliente.analyze.assert_called_once_with(image_data=b"foto", visual_features=[VisualFeatures.READ])
