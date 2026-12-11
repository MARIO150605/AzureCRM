from io import BytesIO

import pytest
from PIL import Image

from app import app
import config


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("MODO_SIMULADO", "1")
    with app.test_client() as cliente:
        yield cliente


def imagen_de_prueba(formato="PNG", tamano=(80, 80)):
    archivo = BytesIO()
    Image.new("RGB", tamano, "white").save(archivo, formato)
    archivo.seek(0)
    return archivo


def test_carga_pagina(cliente):
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    assert "Foto de la nota" in respuesta.get_data(as_text=True)


@pytest.mark.parametrize(("formato", "extension"), [
    ("JPEG", "jpg"), ("PNG", "png"), ("BMP", "bmp"), ("TIFF", "tiff"),
])
def test_sube_imagen_y_la_muestra(cliente, formato, extension):
    nombre = f"nota.{extension}"
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(formato), nombre)})
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert "data:image/jpeg;base64," in html
    assert nombre in html


@pytest.mark.parametrize(("archivo", "nombre", "mensaje"), [
    (lambda: BytesIO(b"texto"), "nota.txt", "Elige una imagen"),
    (lambda: BytesIO(b"texto"), "nota.png", "No hemos podido abrir"),
    (imagen_de_prueba, "nota.jpg", "no coincide"),
    (lambda: imagen_de_prueba(tamano=(50, 80)), "nota.png", "Cada lado"),
])
def test_rechaza_entradas_invalidas(cliente, archivo, nombre, mensaje):
    respuesta = cliente.post("/", data={"imagen": (archivo(), nombre)})
    assert respuesta.status_code == 400
    assert mensaje in respuesta.get_data(as_text=True)


def test_rechaza_tiff_multipagina(cliente):
    archivo = BytesIO()
    pagina = Image.new("RGB", (80, 80), "white")
    pagina.save(archivo, "TIFF", save_all=True, append_images=[pagina])
    archivo.seek(0)
    respuesta = cliente.post("/", data={"imagen": (archivo, "nota.tiff")})
    assert respuesta.status_code == 400
    assert "una sola página" in respuesta.text


def test_falta_imagen(cliente):
    assert cliente.post("/").status_code == 400


def test_rechaza_imagen_al_limite(cliente, monkeypatch):
    datos = imagen_de_prueba().getvalue()
    monkeypatch.setattr(config, "LIMITE_IMAGEN", len(datos))
    respuesta = cliente.post("/", data={"imagen": (BytesIO(datos), "nota.png")})
    assert respuesta.status_code == 400
    assert "menos de 20 MB" in respuesta.get_data(as_text=True)


def test_rechaza_peticion_demasiado_grande(cliente, monkeypatch):
    monkeypatch.setitem(app.config, "MAX_CONTENT_LENGTH", 100)
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 413
    assert "menos de 20 MB" in respuesta.get_data(as_text=True)


def test_muestra_aviso_blob(cliente):
    assert "Modo simulado: sin conexión a Azure Blob Storage" in cliente.get("/").text


def test_error_de_servicio_conserva_imagen(cliente, monkeypatch):
    from servicios import storage
    from servicios.errores import ErrorServicio

    def fallar(*_args):
        raise ErrorServicio("Azure Blob Storage: revisa la clave.")

    monkeypatch.setattr(storage, "guardar_imagen", fallar)
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 502
    assert "revisa la clave" in respuesta.text
    assert "data:image/jpeg;base64," in respuesta.text


def test_muestra_ocr_simulado(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "nota.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Vision" in respuesta.text
    assert "¿Cómo puedo consultar mi factura?" in respuesta.text


def test_muestra_idioma_y_traduccion(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "complaint_en.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Translator" in respuesta.text
    assert "My router still does not work." in respuesta.text
    assert "Mi router sigue sin funcionar" in respuesta.text
    assert '<span class="etiqueta">en</span>' in respuesta.text


def test_muestra_analisis_y_tipo(cliente):
    respuesta = cliente.post("/", data={"imagen": (imagen_de_prueba(), "queja_es.png")})
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Azure AI Language" in respuesta.text
    assert "<meter " in respuesta.text
    assert "Negativo" in respuesta.text
    assert '<li class="etiqueta">cargo duplicado</li>' in respuesta.text
    assert 'class="tipo tipo-queja"' in respuesta.text


@pytest.mark.parametrize(("muestra", "tipo", "original", "traduccion"), [
    ("queja_es", "queja", "Lamentamos las molestias.", "Lamentamos las molestias."),
    ("sugerencia_es", "sugerencia", "Gracias por compartir", "Gracias por compartir"),
    ("felicitacion_es", "felicitación", "Muchas gracias por tu reconocimiento", "Muchas gracias por tu reconocimiento"),
    ("complaint_en", "queja", "We are sorry for the inconvenience.", "Lamentamos las molestias."),
    ("suggestion_fr", "sugerencia", "Merci d’avoir partagé", "Gracias por compartir"),
    ("beschwerde_de", "queja", "Es tut uns leid", "Lamentamos las molestias."),
    ("consulta_it", "consulta", "Grazie per la tua domanda.", "Gracias por tu consulta."),
    ("dificil_es", "queja", "Lamentamos las molestias.", "Lamentamos las molestias."),
])
def test_flujo_completo_simulado(cliente, muestra, tipo, original, traduccion):
    from servicios.vision import MUESTRAS

    # En un despliegue aislado también puede ejecutarse con una imagen de prueba.
    ruta = MUESTRAS.parent.parent / "muestras" / f"{muestra}.jpg"
    foto = BytesIO(ruta.read_bytes()) if ruta.is_file() else imagen_de_prueba()
    respuesta = cliente.post("/", data={"imagen": (foto, ruta.name)})
    html = respuesta.text
    assert respuesta.status_code == 200
    assert "Modo simulado: sin conexión a Microsoft Foundry / Azure OpenAI" in html
    assert f'class="tipo tipo-{tipo}"' in html
    assert "Borrador de respuesta al cliente" in html
    assert original in html
    assert traduccion in html
