from pathlib import Path

from azure.ai.vision.imageanalysis import ImageAnalysisClient
from azure.ai.vision.imageanalysis.models import VisualFeatures
from azure.core.credentials import AzureKeyCredential

import config
from servicios.errores import capturar_errores_azure

NOMBRE = "Azure AI Vision"
MUESTRAS = config.BASE / "muestras_ocr"
TEXTO_GENERICO = "¿Cómo puedo consultar mi factura? Gracias por la ayuda."


def en_simulacion():
    return config.usar_simulacion(config.VISION_ENDPOINT, config.VISION_KEY)


# ===== PARTE 1.2 · Leer el texto manuscrito con Image Analysis 4.0 =====
def extraer_texto(nombre, imagen):
    if en_simulacion():
        transcripcion = MUESTRAS / f"{Path(nombre).stem.lower()}.txt"
        if transcripcion.is_file():
            return transcripcion.read_text(encoding="utf-8").strip()
        return TEXTO_GENERICO

    with capturar_errores_azure(NOMBRE):
        with ImageAnalysisClient(
            endpoint=config.VISION_ENDPOINT,
            credential=AzureKeyCredential(config.VISION_KEY),
            retry_total=0, connection_timeout=5, read_timeout=25,
        ) as cliente:
            resultado = cliente.analyze(image_data=imagen, visual_features=[VisualFeatures.READ])

    if resultado.read is None:
        return ""
    return "\n".join(linea.text for bloque in resultado.read.blocks for linea in bloque.lines)
