from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import HttpResponseError

import config
from servicios import storage
from servicios.errores import ErrorServicio


def test_blob_simulado():
    nombre = storage.guardar_imagen("../../nota.jpg", b"foto")
    assert nombre.endswith(".jpg")
    assert (storage.CARPETA / nombre).read_bytes() == b"foto"


def test_falta_variable_activa_simulacion(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONNECTION_STRING", "")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONTAINER", "notas-prueba")
    assert storage.en_simulacion()


def configurar_cliente(monkeypatch):
    monkeypatch.delenv("MODO_SIMULADO")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONNECTION_STRING", "cadena-de-prueba")
    monkeypatch.setattr(config, "AZURE_STORAGE_CONTAINER", "notas-prueba")
    fabrica = MagicMock()
    monkeypatch.setattr(storage.BlobServiceClient, "from_connection_string", fabrica)
    cliente = fabrica.return_value.__enter__.return_value
    subir = cliente.get_container_client.return_value.get_blob_client.return_value.upload_blob
    return fabrica, cliente, subir


def test_blob_real_usa_contenedor_y_subida_privada(monkeypatch):
    fabrica, cliente, subir = configurar_cliente(monkeypatch)
    nombre = storage.guardar_imagen("nota.png", b"foto")
    fabrica.assert_called_once_with(
        "cadena-de-prueba", retry_total=0, connection_timeout=5, read_timeout=25,
    )
    cliente.get_container_client.assert_called_once_with("notas-prueba")
    cliente.get_container_client.return_value.get_blob_client.assert_called_once_with(nombre)
    subir.assert_called_once_with(b"foto", overwrite=False)


def test_blob_real_traduce_error_de_credenciales(monkeypatch):
    _, _, subir = configurar_cliente(monkeypatch)
    error = HttpResponseError(message="detalle interno")
    error.status_code = 403
    subir.side_effect = error
    with pytest.raises(ErrorServicio, match="revisa la clave") as capturado:
        storage.guardar_imagen("nota.png", b"foto")
    assert "detalle interno" not in str(capturado.value)
