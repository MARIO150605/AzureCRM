from pathlib import Path
from uuid import uuid4

from azure.storage.blob import BlobServiceClient

import config
from servicios.errores import ErrorServicio, capturar_errores_azure

NOMBRE = "Azure Blob Storage"
CARPETA = config.BASE / "uploads_simulado"


def en_simulacion():
    return config.usar_simulacion(config.AZURE_STORAGE_CONNECTION_STRING, config.AZURE_STORAGE_CONTAINER)


# ===== PARTE 1.1 · Guardar la imagen en Blob Storage =====
def guardar_imagen(nombre, datos):
    nombre_blob = f"{uuid4().hex}{Path(nombre).suffix.lower()}"
    if en_simulacion():
        try:
            CARPETA.mkdir(exist_ok=True)
            (CARPETA / nombre_blob).write_bytes(datos)
        except OSError:
            raise ErrorServicio(f"{NOMBRE}: no se pudo guardar la copia local.") from None
        return nombre_blob

    with capturar_errores_azure(NOMBRE):
        with BlobServiceClient.from_connection_string(
            config.AZURE_STORAGE_CONNECTION_STRING, retry_total=0,
            connection_timeout=5, read_timeout=25,
        ) as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            contenedor.get_blob_client(nombre_blob).upload_blob(datos, overwrite=False)
    return nombre_blob
