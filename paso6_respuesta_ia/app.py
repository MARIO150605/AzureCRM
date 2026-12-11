from base64 import b64encode
from io import BytesIO

from flask import Flask, render_template, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

import config
from servicios import language, respuesta_ia, storage, traductor, vision
from servicios.errores import ErrorServicio

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.LIMITE_PETICION

FORMATOS = {
    "JPEG": {"jpg", "jpeg"},
    "PNG": {"png"},
    "BMP": {"bmp"},
    "TIFF": {"tif", "tiff"},
}


# ===== PASO 0 · Validar y previsualizar la imagen =====
def validar_imagen(archivo):
    if not archivo or not archivo.filename:
        raise ValueError("Selecciona una imagen para continuar.")

    nombre = archivo.filename
    extension = nombre.rsplit(".", 1)[-1].lower()
    if "." not in nombre or not any(extension in grupo for grupo in FORMATOS.values()):
        raise ValueError("Elige una imagen JPG, PNG, BMP o TIFF.")

    datos = archivo.read(config.LIMITE_IMAGEN)
    if len(datos) >= config.LIMITE_IMAGEN:
        raise ValueError("La imagen debe ocupar menos de 20 MB.")

    try:
        with Image.open(BytesIO(datos)) as imagen:
            if extension not in FORMATOS.get(imagen.format, set()):
                raise ValueError("La extensión no coincide con el formato de la imagen.")
            if not all(50 < lado < 16_000 for lado in imagen.size):
                raise ValueError("Cada lado de la imagen debe medir entre 51 y 15.999 píxeles.")
            if getattr(imagen, "n_frames", 1) > 1:
                raise ValueError("Sube una imagen de una sola página o fotograma.")
            imagen.load()
            vista = ImageOps.exif_transpose(imagen).convert("RGB")
            vista.thumbnail((1200, 1200))
            salida = BytesIO()
            vista.save(salida, "JPEG", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise ValueError("No hemos podido abrir la imagen. Prueba con otra foto.") from None

    previa = b64encode(salida.getvalue()).decode("ascii")
    return nombre, datos, previa


def mostrar(resultado=None, error=None, estado=200):
    servicios = [storage, vision, traductor, language, respuesta_ia]
    avisos = [servicio.NOMBRE for servicio in servicios if servicio.en_simulacion()]
    return render_template("index.html", resultado=resultado, error=error, avisos=avisos), estado


@app.route("/", methods=["GET", "POST"])
def inicio():
    if request.method == "GET":
        return mostrar()
    try:
        nombre, datos, previa = validar_imagen(request.files.get("imagen"))
    except ValueError as error:
        return mostrar(error=str(error), estado=400)

    resultado = {"nombre": nombre, "previa": previa}
    try:
        procesar_nota(nombre, datos, resultado)
    except ErrorServicio as error:
        return mostrar(resultado, error=str(error), estado=502)
    return mostrar(resultado)


def procesar_nota(nombre, datos, resultado):
    # ===== PARTE 1.1 · Guardar la imagen en Blob Storage =====
    resultado["blob"] = storage.guardar_imagen(nombre, datos)

    # ===== PARTE 1.2 · Leer el texto manuscrito =====
    resultado["ocr"] = vision.extraer_texto(nombre, datos)
    if not resultado["ocr"].strip():
        return

    # ===== PARTE 1.2 · Detectar el idioma y traducir =====
    resultado["traduccion"] = traductor.traducir_a_espanol(resultado["ocr"])
    texto_es = resultado["traduccion"]["texto_es"]
    if not texto_es.strip():
        return

    # ===== PARTE 2 · Analizar y clasificar el mensaje =====
    analisis = language.analizar_mensaje(texto_es)
    resultado["analisis"] = analisis
    resultado["tipo"] = language.clasificar_mensaje(texto_es, analisis["sentimiento"])

    # ===== EXTRA · Redactar en el idioma del cliente y traducir el borrador =====
    idioma = resultado["traduccion"]["idioma"]
    if not idioma:
        raise ErrorServicio("No se identificó el idioma del cliente para redactar una respuesta.")
    resultado["respuesta"] = respuesta_ia.generar_respuesta(resultado["ocr"], idioma, resultado["tipo"])
    if idioma.lower().split("-")[0] == "es":
        resultado["respuesta_es"] = resultado["respuesta"]
    else:
        traduccion = traductor.traducir_a_espanol(resultado["respuesta"], idioma)
        resultado["respuesta_es"] = traduccion["texto_es"]


@app.errorhandler(RequestEntityTooLarge)
def peticion_demasiado_grande(_error):
    return mostrar(error="La imagen debe ocupar menos de 20 MB.", estado=413)
