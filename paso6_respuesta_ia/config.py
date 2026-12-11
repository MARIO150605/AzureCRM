import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

# Límites de entrada de Image Analysis 4.0, aplicados desde el primer paso.
LIMITE_IMAGEN = 20_000_000
LIMITE_PETICION = LIMITE_IMAGEN + 64 * 1024


def usar_simulacion(*valores):
    return os.getenv("MODO_SIMULADO") == "1" or not all(valores)


# ===== PARTE 1.1 · Blob Storage =====
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
AZURE_STORAGE_CONTAINER = os.getenv("AZURE_STORAGE_CONTAINER", "").strip()


# ===== PARTE 1.2 · Azure AI Vision =====
VISION_ENDPOINT = os.getenv("VISION_ENDPOINT", "").strip()
VISION_KEY = os.getenv("VISION_KEY", "").strip()


# ===== PARTE 1.2 · Azure AI Translator =====
TRANSLATOR_ENDPOINT = os.getenv("TRANSLATOR_ENDPOINT", "").strip()
TRANSLATOR_KEY = os.getenv("TRANSLATOR_KEY", "").strip()
TRANSLATOR_REGION = os.getenv("TRANSLATOR_REGION", "").strip()


# ===== PARTE 2 · Azure AI Language =====
LANGUAGE_ENDPOINT = os.getenv("LANGUAGE_ENDPOINT", "").strip()
LANGUAGE_KEY = os.getenv("LANGUAGE_KEY", "").strip()


# ===== EXTRA · Microsoft Foundry / Azure OpenAI =====
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
AZURE_OPENAI_DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "").strip()
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "").strip()
