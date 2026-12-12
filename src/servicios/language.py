import re

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential

import config
from servicios.errores import ErrorServicio, capturar_errores_azure

NOMBRE = "Azure AI Language"

SUGERENCIAS = ("sugiero", "sugerencia", "propongo", "sería útil", "podrían añadir")
QUEJAS = ("queja", "reclamación", "duplicado", "no funciona", "sin funcionar", "retraso")
CONSULTAS = ("cómo puedo", "quisiera saber", "me pueden indicar", "consulta")
FELICITACIONES = ("felicito", "enhorabuena", "excelente", "muy amable", "muchas gracias")
FRASES_EJEMPLO = (
    "cargo duplicado", "factura", "horario de atención", "técnico", "paciencia",
    "router", "tres visitas", "aplicación móvil", "entrega", "paquete", "tarifa",
    "suscripción", "buzón de voz", "mensaje",
)
ETIQUETAS = {
    "positive": "Positivo", "neutral": "Neutro", "negative": "Negativo", "mixed": "Mixto",
}


def en_simulacion():
    return config.usar_simulacion(config.LANGUAGE_ENDPOINT, config.LANGUAGE_KEY)


def contiene_expresion(texto, expresiones):
    normalizado = " ".join(re.findall(r"\w+", texto.casefold()))
    return any(f" {expresion} " in f" {normalizado} " for expresion in expresiones)


# ===== PARTE 2 · Clasificar la intención con reglas ordenadas =====
def clasificar_mensaje(texto, sentimiento):
    if contiene_expresion(texto, SUGERENCIAS):
        return "sugerencia"
    if contiene_expresion(texto, QUEJAS):
        return "queja"
    if "?" in texto or "¿" in texto or contiene_expresion(texto, CONSULTAS):
        return "consulta"
    if contiene_expresion(texto, FELICITACIONES) or sentimiento == "positive":
        return "felicitación"
    if sentimiento == "negative":
        return "queja"
    return "consulta"


def analizar_ejemplo(texto):
    sentimiento = "neutral"
    puntuaciones = (0.08, 0.86, 0.06)
    if contiene_expresion(texto, QUEJAS):
        sentimiento, puntuaciones = "negative", (0.02, 0.1, 0.88)
    elif contiene_expresion(texto, FELICITACIONES):
        sentimiento, puntuaciones = "positive", (0.93, 0.06, 0.01)

    frases = [frase for frase in FRASES_EJEMPLO if contiene_expresion(texto, (frase,))]
    return resultado_analisis(sentimiento, puntuaciones, frases)


def resultado_analisis(sentimiento, puntuaciones, frases):
    return {
        "sentimiento": sentimiento,
        "etiqueta": ETIQUETAS[sentimiento],
        "puntuaciones": dict(zip(("Positivo", "Neutro", "Negativo"), puntuaciones)),
        "frases": frases,
    }


# ===== PARTE 2 · Analizar el sentimiento y extraer frases clave =====
def analizar_mensaje(texto_es):
    if en_simulacion():
        return analizar_ejemplo(texto_es)

    with capturar_errores_azure(NOMBRE):
        with TextAnalyticsClient(
            endpoint=config.LANGUAGE_ENDPOINT,
            credential=AzureKeyCredential(config.LANGUAGE_KEY),
            retry_total=0, connection_timeout=5, read_timeout=25,
        ) as cliente:
            sentimiento = cliente.analyze_sentiment([texto_es], language="es")[0]
            if sentimiento.is_error:
                raise ErrorServicio(f"{NOMBRE}: no pudo analizar el sentimiento de este texto.")
            frases = cliente.extract_key_phrases([texto_es], language="es")[0]
            if frases.is_error:
                raise ErrorServicio(f"{NOMBRE}: no pudo extraer frases clave de este texto.")

    scores = sentimiento.confidence_scores
    return resultado_analisis(
        sentimiento.sentiment, (scores.positive, scores.neutral, scores.negative), frases.key_phrases,
    )
