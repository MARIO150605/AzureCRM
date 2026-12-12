from pathlib import Path
import os
import re
import sys
import time
import unicodedata

from openai import APIError, APIStatusError, OpenAI
import pymssql

RAIZ = Path(__file__).resolve().parent
PASO6_DIR = RAIZ / "paso6_respuesta_ia"

if str(PASO6_DIR) not in sys.path:
    sys.path.insert(0, str(PASO6_DIR))

import config  # noqa: E402
from servicios import language, respuesta_ia, storage, traductor, vision  # noqa: E402
from servicios.errores import ErrorServicio  # noqa: E402

# Bandera para comparar con Azure OpenAI; si responde un tipo válido, se usa ese tipo ('IA')
COMPARAR_CON_IA = os.getenv("COMPARAR_CON_IA", "false").strip().lower() in {"1", "true", "si", "sí"}

MAX_REINTENTOS_429 = 4
ESPERA_BASE_429 = 2.0

MAPA_SENTIMIENTO = {
    "positive": "positivo",
    "neutral": "neutro",
    "negative": "negativo",
}

# Coincidencia aproximada por categoría de negocio:
# - "frases": expresiones exactas/aproximadas (peso 3)
# - "palabras": palabras completas normalizadas sin tilde (peso 2)
# - "raices": prefijos/raíces aproximadas para variantes de género/número/tiempo (peso 1)
REGLAS_APROXIMADAS = {
    "facturación": {
        "frases": (
            "direccion de facturacion",
            "datos de facturacion",
            "informe de gastos",
            "cargo duplicado",
            "cobro indebido",
            "error en factura",
        ),
        "palabras": (
            "factura", "facturas", "facturacion", "cobro", "cobros",
            "cargo", "cargos", "sobrecargo", "pago", "pagos",
            "reembolso", "devolucion", "devoluciones", "precio", "precios",
            "tarifa", "tarifas", "gasto", "gastos", "contabilidad", "importe",
        ),
        "raices": (
            "factur", "cobr", "carg", "pag", "reembols", "devolu", "tarif", "gast",
        ),
    },
    "producto defectuoso": {
        "frases": (
            "pantalla parpadea",
            "no enciende",
            "mal estado",
            "pieza rota",
            "defecto de fabrica",
            "defectos de fabrica",
        ),
        "palabras": (
            "defectuoso", "defectuosa", "defectuosos", "defectuosas",
            "roto", "rota", "rotos", "rotas",
            "danado", "danada", "danados", "danadas",
            "averiado", "averiada", "averiados", "averiadas",
            "parpadea", "parpadeo", "material", "hardware", "dispositivo",
        ),
        "raices": (
            "defect", "rot", "danad", "averi", "parpade", "fisur",
        ),
    },
    "problema técnico": {
        "frases": (
            "problema tecnico",
            "problemas tecnicos",
            "fallo del sistema",
            "no carga",
            "se cuelga",
            "se congela",
            "derechos de acceso",
            "dificultades de acceso",
            "sin conexion",
        ),
        "palabras": (
            "tecnico", "tecnica", "tecnicos", "tecnicas",
            "error", "errores", "fallo", "fallos",
            "bug", "bugs", "cuelga", "congela", "bloquea",
            "interrupciones", "inestable", "inestables",
            "conexion", "conexiones", "acceso",
            "aplicacion", "aplicaciones", "app",
            "software", "sistema", "actualizacion", "actualizaciones",
        ),
        "raices": (
            "tecnic", "fall", "conex", "actualiz", "carg", "colga", "congel", "bloque", "instal",
        ),
    },
    "atencion recibida": {
        "frases": (
            "atencion recibida",
            "servicio al cliente",
            "mala educacion",
            "horario de atencion",
        ),
        "palabras": (
            "atencion", "trato", "personal", "empleado", "empleada",
            "soporte", "respuesta", "amable", "amabilidad",
            "grosero", "grosera", "groseria", "educacion", "paciencia",
        ),
        "raices": (
            "atenc", "trat", "emplead", "soport", "amabl", "groser", "educac",
        ),
    },
    "otros": {
        "frases": (),
        "palabras": ("consulta", "duda", "dudas", "informacion", "sugerencia", "propuesta"),
        "raices": ("consult", "inform", "suger"),
    },
}

SINONIMOS_TIPO = {
    "facturación": ("facturación", "facturacion", "factura", "cobros", "pagos"),
    "producto defectuoso": ("producto defectuoso", "defectuoso", "roto", "dañado", "danado", "hardware"),
    "problema técnico": ("problema técnico", "problema tecnico", "tecnico", "técnico", "software", "error"),
    "atencion recibida": ("atencion recibida", "atención recibida", "atencion", "atención", "trato", "soporte"),
    "otros": ("otros", "otro", "consulta", "sugerencia", "felicitación", "felicitacion"),
}


def reintentar_429(func, *args, **kwargs):
    for intento in range(MAX_REINTENTOS_429 + 1):
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            msg = str(exc).lower()
            es_429 = (
                "429" in msg
                or "límite de peticiones" in msg
                or "rate limit" in msg
                or "too many requests" in msg
            )
            if not es_429 or intento == MAX_REINTENTOS_429:
                raise
            espera = ESPERA_BASE_429 * (2 ** intento)
            print(f"  [429] Límite de peticiones. Reintentando en {espera:.1f}s...")
            time.sleep(espera)


def conectar_sql():
    return pymssql.connect(
        server=config.AZURE_SQL_SERVER,
        user=config.AZURE_SQL_USER,
        password=config.AZURE_SQL_PASSWORD,
        database=config.AZURE_SQL_DATABASE,
        port=1433,
        timeout=30,
        login_timeout=30,
    )


def cargar_catalogo_tipos(cursor) -> dict[str, int]:
    cursor.execute("SELECT id, nombre FROM tipos;")
    return {
        str(fila["nombre"]).strip().lower(): int(fila["id"])
        for fila in cursor.fetchall()
        if fila.get("nombre")
    }


def obtener_pendientes(cursor, limite: int | None = None) -> list[dict]:
    top_sql = f"TOP ({int(limite)})" if limite else ""
    cursor.execute(
        f"""
        SELECT {top_sql} id, formato, texto_original, url_blob
        FROM QUEJAS
        WHERE procesada = 0
        ORDER BY id ASC;
        """
    )
    return cursor.fetchall()


def leer_bytes_foto(url_blob: str) -> bytes:
    ruta_local = Path(url_blob)
    if ruta_local.is_file():
        return ruta_local.read_bytes()

    if storage.en_simulacion():
        candidata = storage.CARPETA / ruta_local.name
        if candidata.is_file():
            return candidata.read_bytes()
        raise ErrorServicio(f"No existe la imagen simulada '{candidata}'.")

    from azure.storage.blob import BlobServiceClient

    nombre_blob = ruta_local.name
    with BlobServiceClient.from_connection_string(
        config.AZURE_STORAGE_CONNECTION_STRING,
        retry_total=0,
        connection_timeout=5,
        read_timeout=25,
    ) as cliente_blob:
        contenedor = cliente_blob.get_container_client(config.AZURE_STORAGE_CONTAINER)
        return contenedor.get_blob_client(nombre_blob).download_blob().readall()


def obtener_texto_segun_formato(fila: dict) -> str:
    formato = (fila.get("formato") or "").strip().lower()
    if formato == "texto":
        return (fila.get("texto_original") or "").strip()
    if formato == "foto":
        url_blob = fila.get("url_blob") or ""
        datos_img = reintentar_429(leer_bytes_foto, url_blob)
        nombre_ref = Path(url_blob or f"nota_{fila['id']}.jpg").name
        return (reintentar_429(vision.extraer_texto, nombre_ref, datos_img) or "").strip()
    raise ErrorServicio(f"Formato no soportado: '{formato}'.")


def traducir_a_espanol(texto: str) -> tuple[str | None, str]:
    res = reintentar_429(traductor.traducir_a_espanol, texto)
    idioma = (res.get("idioma") or "")[:20] or None
    texto_es = (res.get("texto_es") or "").strip()
    return idioma, texto_es


def normalizar_sentimiento(sentimiento_raw: str | None, puntuaciones: dict) -> str | None:
    if not sentimiento_raw:
        return None
    clave = sentimiento_raw.strip().lower()
    if clave in MAPA_SENTIMIENTO:
        return MAPA_SENTIMIENTO[clave]
    scores = {
        "positivo": float(puntuaciones.get("Positivo") or 0.0),
        "neutro": float(puntuaciones.get("Neutro") or 0.0),
        "negativo": float(puntuaciones.get("Negativo") or 0.0),
    }
    return max(scores, key=scores.get)


def analizar_con_language(texto_es: str) -> dict:
    res = reintentar_429(language.analizar_mensaje, texto_es)
    puntuaciones = res.get("puntuaciones") or {}
    frases_texto = ", ".join(res.get("frases") or [])
    return {
        "sentimiento_azure": res.get("sentimiento") or "",
        "sentimiento": normalizar_sentimiento(res.get("sentimiento"), puntuaciones),
        "score_positivo": puntuaciones.get("Positivo"),
        "score_neutro": puntuaciones.get("Neutro"),
        "score_negativo": puntuaciones.get("Negativo"),
        "frases_clave": frases_texto,
    }


def _quitar_tildes(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _normalizar_aproximado(texto: str) -> str:
    limpio = _quitar_tildes(texto).casefold()
    return " ".join(re.findall(r"\w+", limpio))


def clasificar_con_reglas(texto_es: str, sentimiento_azure: str) -> str:
    texto_norm = _normalizar_aproximado(texto_es)
    tokens = texto_norm.split()
    envoltorio = f" {texto_norm} "

    puntuacion = {categoria: 0 for categoria in REGLAS_APROXIMADAS}

    for categoria, reglas in REGLAS_APROXIMADAS.items():
        for frase in reglas.get("frases", ()):
            frase_norm = _normalizar_aproximado(frase)
            if frase_norm and f" {frase_norm} " in envoltorio:
                puntuacion[categoria] += 3

        for palabra in reglas.get("palabras", ()):
            pal_norm = _normalizar_aproximado(palabra)
            if pal_norm and f" {pal_norm} " in envoltorio:
                puntuacion[categoria] += 2

        for raiz in reglas.get("raices", ()):
            raiz_norm = _normalizar_aproximado(raiz)
            if raiz_norm and any(tok.startswith(raiz_norm) for tok in tokens):
                puntuacion[categoria] += 1

    # Excluimos "otros" al buscar coincidencia específica; solo entra si nada más puntúa
    especificas = {k: v for k, v in puntuacion.items() if k != "otros"}
    mejor_cat, max_pts = max(especificas.items(), key=lambda item: item[1])

    if max_pts > 0:
        empates = [cat for cat, pts in especificas.items() if pts == max_pts]
        if len(empates) > 1:
            if sentimiento_azure == "negative":
                for preferida in ("problema técnico", "producto defectuoso", "facturación", "atencion recibida"):
                    if preferida in empates:
                        return preferida
            if sentimiento_azure == "positive" and "atencion recibida" in empates:
                return "atencion recibida"
        return mejor_cat

    if puntuacion.get("otros", 0) > 0:
        return "otros"

    if sentimiento_azure == "negative":
        return "problema técnico"

    return "otros"


def resolver_id_tipo(etiqueta: str, catalogo_tipos: dict[str, int]) -> int | None:
    if not catalogo_tipos:
        return None

    clave = _quitar_tildes(etiqueta or "").strip().lower()
    catalogo_sin_tilde = {_quitar_tildes(k).strip().lower(): v for k, v in catalogo_tipos.items()}

    if clave in catalogo_sin_tilde:
        return catalogo_sin_tilde[clave]

    for canonica, variantes in SINONIMOS_TIPO.items():
        variantes_limpias = {_quitar_tildes(v).strip().lower() for v in (canonica, *variantes)}
        if clave in variantes_limpias:
            for candidato in (_quitar_tildes(canonica).strip().lower(), *variantes_limpias):
                if candidato in catalogo_sin_tilde:
                    return catalogo_sin_tilde[candidato]

    # Coincidencia parcial aproximada contra los nombres reales de la tabla `tipos`
    for nombre_cat, id_cat in catalogo_sin_tilde.items():
        if clave and (clave in nombre_cat or nombre_cat in clave):
            return id_cat

    # Fallback seguro a "otros" si existe en el catálogo; si no, None
    for nombre_cat, id_cat in catalogo_sin_tilde.items():
        if "otro" in nombre_cat:
            return id_cat

    return None


def clasificar_mensaje_con_bandera(
    queja_id: int,
    texto_es: str,
    sentimiento_azure: str,
    catalogo_tipos: dict[str, int],
) -> tuple[int | None, str | None]:
    tipo_reglas = clasificar_con_reglas(texto_es, sentimiento_azure)
    id_tipo_reglas = resolver_id_tipo(tipo_reglas, catalogo_tipos)
    metodo = "reglas" if id_tipo_reglas is not None else None

    if not COMPARAR_CON_IA or respuesta_ia.en_simulacion() or not catalogo_tipos:
        return id_tipo_reglas, metodo

    tipos_catalogo = list(catalogo_tipos.keys())
    instrucciones = (
        f"Clasifica el mensaje en uno de estos tipos: [{', '.join(tipos_catalogo)}]. "
        "Responde solo con el nombre del tipo."
    )
    try:
        with OpenAI(
            base_url=respuesta_ia.url_api(),
            api_key=config.AZURE_OPENAI_API_KEY,
            timeout=20,
            max_retries=0,
        ) as cliente:
            resp = reintentar_429(
                cliente.responses.create,
                model=config.AZURE_OPENAI_DEPLOYMENT_NAME,
                instructions=instrucciones,
                input=texto_es,
                max_output_tokens=30,
                store=False,
            )
        respuesta_limpia = (resp.output_text or "").strip().lower()
        tipo_ia = next((t for t in tipos_catalogo if t.lower() in respuesta_limpia), None)
        if tipo_ia:
            coincide = _quitar_tildes(tipo_ia).lower() == _quitar_tildes(tipo_reglas).lower()
            print(
                f"  [IA] Queja #{queja_id}: reglas='{tipo_reglas}' | "
                f"ia='{tipo_ia}' | coincide={coincide} -> usando IA"
            )
            return catalogo_tipos[tipo_ia], "IA"
    except (APIStatusError, APIError, ErrorServicio):
        pass

    return id_tipo_reglas, metodo


def guardar_analisis(cursor, queja_id: int, datos: dict, error_msg: str | None = None) -> None:
    cursor.execute("SELECT id_analisis FROM ANALISIS WHERE id_queja = %s;", (queja_id,))
    existe = cursor.fetchone()

    valores = (
        datos.get("texto_extraido"),
        datos.get("idioma"),
        datos.get("texto_es"),
        datos.get("sentimiento"),
        datos.get("score_positivo"),
        datos.get("score_neutro"),
        datos.get("score_negativo"),
        datos.get("frases_clave"),
        datos.get("id_tipo"),
        datos.get("metodo_clasif"),
        error_msg,
    )

    if existe:
        cursor.execute(
            """
            UPDATE ANALISIS
            SET texto_extraido = %s,
                idioma = %s,
                texto_es = %s,
                sentimiento = %s,
                score_positivo = %s,
                score_neutro = %s,
                score_negativo = %s,
                frases_clave = %s,
                id_tipo = %s,
                metodo_clasif = %s,
                fecha_analisis = SYSUTCDATETIME(),
                error = %s
            WHERE id_queja = %s;
            """,
            (*valores, queja_id),
        )
    else:
        cursor.execute(
            """
            INSERT INTO ANALISIS (
                id_queja, texto_extraido, idioma, texto_es, sentimiento,
                score_positivo, score_neutro, score_negativo, frases_clave,
                id_tipo, metodo_clasif, error
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (queja_id, *valores),
        )


def marcar_procesada(cursor, queja_id: int) -> None:
    cursor.execute("UPDATE QUEJAS SET procesada = 1 WHERE id = %s;", (queja_id,))


def procesar_queja(fila: dict, catalogo_tipos: dict[str, int]) -> dict:
    texto_extraido = obtener_texto_segun_formato(fila)
    if not texto_extraido:
        return {
            "texto_extraido": "",
            "idioma": None,
            "texto_es": "",
            "sentimiento": None,
            "score_positivo": None,
            "score_neutro": None,
            "score_negativo": None,
            "frases_clave": "",
            "id_tipo": None,
            "metodo_clasif": None,
        }

    idioma, texto_es = traducir_a_espanol(texto_extraido)
    if not texto_es:
        return {
            "texto_extraido": texto_extraido,
            "idioma": idioma,
            "texto_es": "",
            "sentimiento": None,
            "score_positivo": None,
            "score_neutro": None,
            "score_negativo": None,
            "frases_clave": "",
            "id_tipo": None,
            "metodo_clasif": None,
        }

    analisis = analizar_con_language(texto_es)
    id_tipo, metodo_clasif = clasificar_mensaje_con_bandera(
        fila["id"],
        texto_es,
        analisis["sentimiento_azure"],
        catalogo_tipos,
    )

    return {
        "texto_extraido": texto_extraido,
        "idioma": idioma,
        "texto_es": texto_es,
        "sentimiento": analisis["sentimiento"],
        "score_positivo": analisis["score_positivo"],
        "score_neutro": analisis["score_neutro"],
        "score_negativo": analisis["score_negativo"],
        "frases_clave": analisis["frases_clave"],
        "id_tipo": id_tipo,
        "metodo_clasif": metodo_clasif,
    }


def ejecutar_lote(limite: int | None = None) -> dict:
    conn = conectar_sql()
    read_cursor = conn.cursor(as_dict=True)
    write_cursor = conn.cursor()

    catalogo_tipos = cargar_catalogo_tipos(read_cursor)
    pendientes = obtener_pendientes(read_cursor, limite=limite)

    procesadas = 0
    errores = 0

    for fila in pendientes:
        queja_id = fila["id"]
        try:
            datos = procesar_queja(fila, catalogo_tipos)
            guardar_analisis(write_cursor, queja_id, datos, error_msg=None)
            marcar_procesada(write_cursor, queja_id)
            conn.commit()
            procesadas += 1
        except Exception as exc:
            conn.rollback()
            errores += 1
            msg = str(exc)
            print(f"  [ERROR] Queja #{queja_id}: {msg}")
            try:
                guardar_analisis(write_cursor, queja_id, {}, error_msg=msg)
                conn.commit()
            except Exception as exc_sql:
                conn.rollback()
                print(f"  [AVISO] No se pudo guardar el error de #{queja_id}: {exc_sql}")

    write_cursor.close()
    read_cursor.close()
    conn.close()

    return {"pendientes": len(pendientes), "procesadas": procesadas, "errores": errores}


if __name__ == "__main__":
    resumen = ejecutar_lote(10)
    print(f"Resumen lote: {resumen}")