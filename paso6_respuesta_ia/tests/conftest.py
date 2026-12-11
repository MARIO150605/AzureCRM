import sys
from pathlib import Path

# Permite ejecutar pytest desde dentro de cualquier paso.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import socket

import pytest

from servicios import storage


@pytest.fixture(autouse=True)
def aislar_servicios(monkeypatch, tmp_path):
    monkeypatch.setenv("MODO_SIMULADO", "1")
    monkeypatch.setattr(storage, "CARPETA", tmp_path / "uploads_simulado")

    def bloquear_red(*_args, **_kwargs):
        pytest.fail("La prueba intentó abrir una conexión de red")

    monkeypatch.setattr(socket.socket, "connect", bloquear_red)
    monkeypatch.setattr(socket.socket, "connect_ex", bloquear_red)
