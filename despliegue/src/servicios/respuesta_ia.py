import json
from urllib.parse import urlsplit

from openai import APIError, APIStatusError, OpenAI

import config
from servicios.errores import ErrorServicio, mensaje_http
from servicios.respuestas_ejemplo import FIRMA, RESPUESTAS

NOMBRE = "Microsoft Foundry / Azure OpenAI"


def en_simulacion():
    return config.usar_simulacion(
        config.AZURE_OPENAI_ENDPOINT, config.AZURE_OPENAI_API_KEY,
        config.AZURE_OPENAI_DEPLOYMENT_NAME, config.AZURE_OPENAI_API_VERSION,
    )


def cargar_prompt():
    return (config.BASE / "prompt_respuesta.txt").read_text(encoding="utf-8").strip()


def url_api():
    endpoint = config.AZURE_OPENAI_ENDPOINT.rstrip("/")
    version = config.AZURE_OPENAI_API_VERSION
    url = urlsplit(endpoint)
    if url.scheme != "https" or not url.netloc or url.path or url.query or url.fragment:
        raise ErrorServicio(f"{NOMBRE}: usa el endpoint base HTTPS del recurso.")
    if not (version.startswith("v") and version[1:].isdigit()):
        raise ErrorServicio(f"{NOMBRE}: indica la versión de la API de Foundry, por ejemplo v1.")
    return f"{endpoint}/openai/{version}/"


# ===== EXTRA · Redactar el borrador en el idioma del cliente =====
def generar_respuesta(nota, idioma, tipo):
    if en_simulacion():
        idioma_base = idioma.lower().split("-")[0]
        if idioma_base not in RESPUESTAS:
            raise ErrorServicio(f"{NOMBRE}: no hay respuesta de ejemplo para el idioma {idioma}.")
        return RESPUESTAS[idioma_base][tipo] + FIRMA

    entrada = json.dumps({"idioma": idioma, "tipo": tipo, "nota": nota}, ensure_ascii=False)
    try:
        with OpenAI(
            base_url=url_api(), api_key=config.AZURE_OPENAI_API_KEY, timeout=30, max_retries=0,
        ) as cliente:
            resultado = cliente.responses.create(
                model=config.AZURE_OPENAI_DEPLOYMENT_NAME,
                instructions=cargar_prompt(), input=entrada, max_output_tokens=600, store=False,
            )
    except APIStatusError as error:
        if error.status_code == 429:
            raise ErrorServicio(
                f"{NOMBRE}: límite de peticiones o cuota agotada. "
                "Si la cuota es 0 TPM, usa un despliegue con cuota en la suscripción docente."
            ) from None
        if error.code in {"content_filter", "ResponsibleAIPolicyViolation"}:
            raise ErrorServicio(f"{NOMBRE}: el filtro de contenido impidió generar la respuesta.") from None
        raise ErrorServicio(mensaje_http(NOMBRE, error.status_code)) from None
    except APIError:
        raise ErrorServicio(mensaje_http(NOMBRE, None)) from None

    respuesta = (resultado.output_text or "").strip()
    if resultado.status != "completed" or not respuesta:
        raise ErrorServicio(f"{NOMBRE}: no se obtuvo una respuesta completa. Inténtalo de nuevo.")
    if len(respuesta.split()) > 120:
        raise ErrorServicio(f"{NOMBRE}: la respuesta supera las 120 palabras. Inténtalo de nuevo.")
    return respuesta
