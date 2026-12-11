from azure.ai.translation.text import TextTranslationClient
from azure.core.credentials import AzureKeyCredential

import config
from servicios.errores import ErrorServicio, capturar_errores_azure
from servicios.respuestas_ejemplo import FIRMA, RESPUESTAS
from servicios.vision import MUESTRAS, TEXTO_GENERICO

NOMBRE = "Azure AI Translator"
EJEMPLOS = {
    "queja_es": ("es", None),
    "sugerencia_es": ("es", None),
    "felicitacion_es": ("es", None),
    "dificil_es": ("es", None),
    "complaint_en": (
        "en", "Mi router sigue sin funcionar. Tres visitas no resolvieron el problema. "
        "Por favor, ayúdenme a solucionarlo.",
    ),
    "suggestion_fr": (
        "fr", "Les sugiero crear una aplicación móvil. Permitiría consultar las facturas. "
        "Sería práctico durante los desplazamientos.",
    ),
    "beschwerde_de": (
        "de", "Mi entrega lleva retraso. Llevo una semana esperando el paquete. "
        "Por favor, revisen qué ha pasado.",
    ),
    "consulta_it": (
        "it", "Me gustaría cambiar la tarifa de mi suscripción. "
        "¿Cómo puedo solicitar el cambio? ¿Puedo hacerlo por internet?",
    ),
}


def en_simulacion():
    return config.usar_simulacion(
        config.TRANSLATOR_ENDPOINT, config.TRANSLATOR_KEY, config.TRANSLATOR_REGION,
    )


def traducir_ejemplo(texto, idioma_origen):
    if idioma_origen:
        idioma = idioma_origen.lower().split("-")[0]
        for tipo, ejemplo in RESPUESTAS.get(idioma, {}).items():
            if texto == ejemplo + FIRMA:
                return {"idioma": idioma, "confianza": None, "texto_es": RESPUESTAS["es"][tipo] + FIRMA}
        return {"idioma": idioma_origen, "confianza": None, "texto_es": ""}

    if texto == TEXTO_GENERICO:
        return {"idioma": "es", "confianza": None, "texto_es": texto}
    for nombre, (idioma, traduccion) in EJEMPLOS.items():
        original = (MUESTRAS / f"{nombre}.txt").read_text(encoding="utf-8")
        if texto.split() == original.split():
            return {"idioma": idioma, "confianza": None, "texto_es": traduccion or texto}
    return {"idioma": None, "confianza": None, "texto_es": ""}


# ===== PARTE 1.2 · Detectar el idioma y traducir al español =====
def traducir_a_espanol(texto, idioma_origen=None):
    if en_simulacion():
        return traducir_ejemplo(texto, idioma_origen)

    with capturar_errores_azure(NOMBRE):
        with TextTranslationClient(
            endpoint=config.TRANSLATOR_ENDPOINT,
            credential=AzureKeyCredential(config.TRANSLATOR_KEY),
            region=config.TRANSLATOR_REGION,
            retry_total=0, connection_timeout=5, read_timeout=25,
        ) as cliente:
            traducciones = cliente.translate([texto], to_language=["es"], from_language=idioma_origen)

    if not traducciones or not traducciones[0].translations:
        raise ErrorServicio(f"{NOMBRE}: no devolvió una traducción.")

    resultado = traducciones[0]
    deteccion = resultado.detected_language
    return {
        "idioma": deteccion.language if deteccion else idioma_origen,
        "confianza": deteccion.score if deteccion else None,
        "texto_es": resultado.translations[0].text,
    }
