from base64 import b64encode
from collections import Counter
import math
import mimetypes
from pathlib import Path
import sys
from time import monotonic
from uuid import uuid4

from azure.storage.blob import BlobServiceClient
from flask import Flask, abort, make_response, render_template, request, url_for
import pymssql

RAIZ = Path(__file__).resolve().parent.parent
SRC_DIR = RAIZ / "src"

if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import config  # noqa: E402
import procesar  # noqa: E402
from servicios.errores import ErrorServicio, capturar_errores_azure  # noqa: E402

BASE_WEB = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder=str(BASE_WEB / "templates"),
    static_folder=str(BASE_WEB / "static"),
    static_url_path="/static",
)

_CACHE_TTL_SEG = 30.0
_TAM_PAGINA = 25
_CACHE_INICIO: dict[tuple[str, str, str, str, int], tuple[float, dict]] = {}
_CACHE_BLOB_FOTOS: dict[str, bytes] = {}


def _invalidar_cache_inicio() -> None:
    _CACHE_INICIO.clear()


def obtener_avisos_simulacion() -> list[str]:
    avisos: list[str] = []
    if getattr(config, "MODO_SIMULACION", False):
        avisos.append("Azure AI / OpenAI")
    return avisos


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


def subir_foto_blob(nombre_original: str, datos: bytes) -> str:
    ext = Path(nombre_original).suffix.lower() or ".jpg"
    nombre_blob = f"{uuid4().hex}{ext}"
    with capturar_errores_azure("Azure Blob Storage"):
        with BlobServiceClient.from_connection_string(
            config.AZURE_STORAGE_CONNECTION_STRING,
            retry_total=0,
            connection_timeout=5,
            read_timeout=25,
        ) as servicio:
            contenedor = servicio.get_container_client(config.AZURE_STORAGE_CONTAINER)
            contenedor.get_blob_client(nombre_blob).upload_blob(datos, overwrite=False)
    return nombre_blob


def descargar_foto_bytes(url_blob: str | None) -> bytes | None:
    if not url_blob:
        return None
    if url_blob in _CACHE_BLOB_FOTOS:
        return _CACHE_BLOB_FOTOS[url_blob]
    try:
        ruta = Path(url_blob)
        if ruta.is_file():
            datos = ruta.read_bytes()
        else:
            with BlobServiceClient.from_connection_string(
                config.AZURE_STORAGE_CONNECTION_STRING,
                retry_total=0,
                connection_timeout=5,
                read_timeout=20,
            ) as cliente:
                contenedor = cliente.get_container_client(config.AZURE_STORAGE_CONTAINER)
                datos = contenedor.get_blob_client(ruta.name).download_blob().readall()
        _CACHE_BLOB_FOTOS[url_blob] = datos
        return datos
    except Exception:
        return None


@app.route("/foto/<int:queja_id>", methods=["GET"])
def foto(queja_id: int):
    conn = None
    try:
        conn = conectar_sql()
        cursor = conn.cursor(as_dict=True)
        cursor.execute(
            """
            SELECT url_blob
            FROM QUEJAS
            WHERE id = %s AND LOWER(LTRIM(RTRIM(formato))) = 'foto';
            """,
            (queja_id,),
        )
        fila = cursor.fetchone()
        cursor.close()
        conn.close()
    except Exception:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        abort(500)

    if not fila or not fila.get("url_blob"):
        abort(404)

    url_blob = fila["url_blob"]
    datos = descargar_foto_bytes(url_blob)
    if not datos:
        abort(404)

    mime, _ = mimetypes.guess_type(url_blob)
    if not mime or mime == "image/tiff":
        mime = "image/jpeg"

    resp = make_response(datos)
    resp.headers["Content-Type"] = mime
    resp.headers["Cache-Control"] = "private, max-age=86400"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def obtener_resumen(cursor) -> dict:
    cursor.execute("SELECT COUNT(*) AS total FROM ANALISIS;")
    total_quejas = int(cursor.fetchone()["total"])

    cursor.execute(
        """
        SELECT COUNT(DISTINCT LTRIM(RTRIM(idioma))) AS num_idiomas
        FROM ANALISIS
        WHERE idioma IS NOT NULL AND LTRIM(RTRIM(idioma)) <> '';
        """
    )
    num_idiomas = int(cursor.fetchone()["num_idiomas"])

    cursor.execute(
        """
        SELECT LOWER(LTRIM(RTRIM(q.formato))) AS formato, COUNT(*) AS cantidad
        FROM ANALISIS a
        INNER JOIN QUEJAS q ON a.id_queja = q.id
        GROUP BY LOWER(LTRIM(RTRIM(q.formato)));
        """
    )
    formatos = {
        (fila["formato"] or "sin_formato"): int(fila["cantidad"])
        for fila in cursor.fetchall()
    }

    cursor.execute(
        """
        SELECT
            SUM(CASE WHEN LOWER(LTRIM(RTRIM(sentimiento))) = 'negativo' THEN 1 ELSE 0 END) AS negativas,
            COUNT(*) AS total_analizadas
        FROM ANALISIS
        WHERE sentimiento IS NOT NULL;
        """
    )
    fila_sent = cursor.fetchone()
    negativas = int(fila_sent["negativas"] or 0)
    total_analizadas = int(fila_sent["total_analizadas"] or 0)
    pct_negativas = round((negativas / total_analizadas) * 100, 1) if total_analizadas else 0.0

    return {
        "total_quejas": total_quejas,
        "num_idiomas": num_idiomas,
        "formatos": formatos,
        "pct_negativas": pct_negativas,
    }


def obtener_estadisticas(cursor) -> dict:
    cursor.execute(
        """
        SELECT COALESCE(t.nombre, 'Sin clasificar') AS tipo, COUNT(*) AS cantidad
        FROM ANALISIS a
        LEFT JOIN tipos t ON a.id_tipo = t.id
        GROUP BY COALESCE(t.nombre, 'Sin clasificar')
        ORDER BY cantidad DESC;
        """
    )
    por_tipo = {fila["tipo"]: int(fila["cantidad"]) for fila in cursor.fetchall()}

    cursor.execute(
        """
        SELECT COALESCE(NULLIF(LTRIM(RTRIM(sentimiento)), ''), 'sin_dato') AS sentimiento,
               COUNT(*) AS cantidad
        FROM ANALISIS
        GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(sentimiento)), ''), 'sin_dato')
        ORDER BY cantidad DESC;
        """
    )
    por_sentimiento = {fila["sentimiento"]: int(fila["cantidad"]) for fila in cursor.fetchall()}

    cursor.execute(
        """
        SELECT COALESCE(NULLIF(LTRIM(RTRIM(idioma)), ''), 'desconocido') AS idioma,
               COUNT(*) AS cantidad
        FROM ANALISIS
        GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(idioma)), ''), 'desconocido')
        ORDER BY cantidad DESC;
        """
    )
    por_idioma = {fila["idioma"]: int(fila["cantidad"]) for fila in cursor.fetchall()}

    cursor.execute(
        """
        SELECT COALESCE(NULLIF(LTRIM(RTRIM(q.formato)), ''), 'sin_formato') AS formato,
               COUNT(*) AS cantidad
        FROM ANALISIS a
        INNER JOIN QUEJAS q ON a.id_queja = q.id
        GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(q.formato)), ''), 'sin_formato')
        ORDER BY cantidad DESC;
        """
    )
    por_formato = {fila["formato"]: int(fila["cantidad"]) for fila in cursor.fetchall()}

    cursor.execute(
        """
        SELECT COALESCE(t.nombre, 'Sin clasificar') AS tipo,
               COALESCE(NULLIF(LTRIM(RTRIM(a.sentimiento)), ''), 'sin_dato') AS sentimiento,
               COUNT(*) AS cantidad
        FROM ANALISIS a
        LEFT JOIN tipos t ON a.id_tipo = t.id
        GROUP BY COALESCE(t.nombre, 'Sin clasificar'),
                 COALESCE(NULLIF(LTRIM(RTRIM(a.sentimiento)), ''), 'sin_dato')
        ORDER BY tipo, sentimiento;
        """
    )
    sentimiento_por_tipo = [
        {
            "tipo": fila["tipo"],
            "sentimiento": fila["sentimiento"],
            "cantidad": int(fila["cantidad"]),
        }
        for fila in cursor.fetchall()
    ]

    cursor.execute("SELECT frases_clave FROM ANALISIS WHERE frases_clave IS NOT NULL;")
    contador = Counter()
    for fila in cursor.fetchall():
        for frase in (fila["frases_clave"] or "").split(","):
            limpia = frase.strip().lower()
            if limpia:
                contador[limpia] += 1

    top_frases = [{"frase": f, "cantidad": c} for f, c in contador.most_common(12)]

    return {
        "por_tipo": por_tipo,
        "por_sentimiento": por_sentimiento,
        "por_idioma": por_idioma,
        "por_formato": por_formato,
        "sentimiento_por_tipo": sentimiento_por_tipo,
        "top_frases": top_frases,
    }


def _construir_where_quejas(filtros: dict) -> tuple[str, list]:
    where_sql = " WHERE 1 = 1"
    params = []

    if filtros.get("tipo"):
        where_sql += " AND LOWER(COALESCE(t.nombre, '')) = LOWER(%s)"
        params.append(filtros["tipo"])
    if filtros.get("sentimiento"):
        where_sql += " AND LOWER(COALESCE(a.sentimiento, '')) = LOWER(%s)"
        params.append(filtros["sentimiento"])
    if filtros.get("idioma"):
        where_sql += " AND LOWER(COALESCE(a.idioma, '')) = LOWER(%s)"
        params.append(filtros["idioma"])
    if filtros.get("formato"):
        where_sql += " AND LOWER(COALESCE(q.formato, '')) = LOWER(%s)"
        params.append(filtros["formato"])

    return where_sql, params


def obtener_quejas(
    cursor,
    filtros: dict,
    pagina: int = 1,
    tam_pagina: int = _TAM_PAGINA,
) -> tuple[list[dict], int, int]:
    where_sql, params = _construir_where_quejas(filtros)

    cursor.execute(
        f"""
        SELECT COUNT(*) AS total
        FROM ANALISIS a
        INNER JOIN QUEJAS q ON a.id_queja = q.id
        LEFT JOIN tipos t ON a.id_tipo = t.id
        {where_sql};
        """,
        tuple(params),
    )
    total_filtradas = int(cursor.fetchone()["total"])
    total_paginas = max(1, math.ceil(total_filtradas / tam_pagina))
    pagina_segura = min(max(1, pagina), total_paginas)
    offset = (pagina_segura - 1) * tam_pagina

    sql = f"""
        SELECT
            q.id,
            q.formato,
            q.texto_original,
            q.url_blob,
            q.procesada,
            a.texto_extraido,
            a.idioma,
            a.texto_es,
            a.sentimiento,
            a.score_positivo,
            a.score_neutro,
            a.score_negativo,
            a.frases_clave,
            a.metodo_clasif,
            a.error,
            COALESCE(t.nombre, 'Sin clasificar') AS tipo_nombre
        FROM ANALISIS a
        INNER JOIN QUEJAS q ON a.id_queja = q.id
        LEFT JOIN tipos t ON a.id_tipo = t.id
        {where_sql}
        ORDER BY q.id DESC
        OFFSET %s ROWS FETCH NEXT %s ROWS ONLY;
    """
    cursor.execute(sql, tuple(params + [offset, tam_pagina]))
    filas = cursor.fetchall()

    for fila in filas:
        es_foto = (fila.get("formato") or "").strip().lower() == "foto" and bool(fila.get("url_blob"))
        fila["foto_url"] = url_for("foto", queja_id=fila["id"]) if es_foto else None

    return filas, total_filtradas, total_paginas


def obtener_opciones_filtro(cursor) -> dict:
    cursor.execute("SELECT nombre FROM tipos ORDER BY nombre;")
    tipos = [fila["nombre"] for fila in cursor.fetchall()]

    cursor.execute(
        """
        SELECT DISTINCT LTRIM(RTRIM(idioma)) AS idioma
        FROM ANALISIS
        WHERE idioma IS NOT NULL AND LTRIM(RTRIM(idioma)) <> ''
        ORDER BY idioma;
        """
    )
    idiomas = [fila["idioma"] for fila in cursor.fetchall()]

    return {
        "tipos": tipos,
        "sentimientos": ["positivo", "neutro", "negativo"],
        "idiomas": idiomas,
        "formatos": ["texto", "foto"],
    }


@app.route("/", methods=["GET"])
def inicio():
    filtros = {
        "tipo": (request.args.get("tipo") or "").strip(),
        "sentimiento": (request.args.get("sentimiento") or "").strip(),
        "idioma": (request.args.get("idioma") or "").strip(),
        "formato": (request.args.get("formato") or "").strip(),
    }
    try:
        pagina = max(1, int(request.args.get("pagina", "1")))
    except ValueError:
        pagina = 1

    avisos = obtener_avisos_simulacion()
    clave_cache = (
        filtros["tipo"].lower(),
        filtros["sentimiento"].lower(),
        filtros["idioma"].lower(),
        filtros["formato"].lower(),
        pagina,
    )
    ahora = monotonic()
    entrada_cache = _CACHE_INICIO.get(clave_cache)
    if entrada_cache and (ahora - entrada_cache[0]) < _CACHE_TTL_SEG:
        datos_cached = entrada_cache[1]
        return render_template(
            "index.html",
            error=None,
            avisos=avisos,
            resumen=datos_cached["resumen"],
            stats=datos_cached["stats"],
            quejas=datos_cached["quejas"],
            total_filtradas=datos_cached["total_filtradas"],
            pagina=datos_cached["pagina"],
            total_paginas=datos_cached["total_paginas"],
            filtros=filtros,
            opciones=datos_cached["opciones"],
        )

    try:
        conn = conectar_sql()
        cursor = conn.cursor(as_dict=True)
        resumen = obtener_resumen(cursor)
        stats = obtener_estadisticas(cursor)
        quejas, total_filtradas, total_paginas = obtener_quejas(
            cursor, filtros, pagina=pagina, tam_pagina=_TAM_PAGINA
        )
        opciones = obtener_opciones_filtro(cursor)
        cursor.close()
        conn.close()
    except Exception as exc:
        return render_template(
            "index.html",
            error=str(exc),
            avisos=avisos,
            resumen={"total_quejas": 0, "num_idiomas": 0, "formatos": {}, "pct_negativas": 0},
            stats={
                "por_tipo": {},
                "por_sentimiento": {},
                "por_idioma": {},
                "por_formato": {},
                "sentimiento_por_tipo": [],
                "top_frases": [],
            },
            quejas=[],
            total_filtradas=0,
            pagina=1,
            total_paginas=1,
            filtros=filtros,
            opciones={"tipos": [], "sentimientos": [], "idiomas": [], "formatos": []},
        )

    pagina_actual = min(pagina, total_paginas)
    _CACHE_INICIO[clave_cache] = (
        monotonic(),
        {
            "resumen": resumen,
            "stats": stats,
            "quejas": quejas,
            "total_filtradas": total_filtradas,
            "pagina": pagina_actual,
            "total_paginas": total_paginas,
            "opciones": opciones,
        },
    )

    return render_template(
        "index.html",
        error=None,
        avisos=avisos,
        resumen=resumen,
        stats=stats,
        quejas=quejas,
        total_filtradas=total_filtradas,
        pagina=pagina_actual,
        total_paginas=total_paginas,
        filtros=filtros,
        opciones=opciones,
    )


@app.route("/formulario", methods=["GET", "POST"])
def formulario():
    texto = (request.form.get("texto") or "").strip()
    resultado = None
    error = None
    avisos = obtener_avisos_simulacion()

    if request.method == "POST":
        conn = None
        try:
            archivo = request.files.get("imagen")
            tiene_foto = bool(archivo and archivo.filename)
            tiene_texto = bool(texto)

            if tiene_foto and tiene_texto:
                raise ErrorServicio("Introduce solo el texto de la queja o sube una foto, pero no ambos a la vez.")

            if not tiene_foto and not tiene_texto:
                raise ErrorServicio("Introduce el texto de la queja o sube una foto.")

            datos_img = b""
            if tiene_foto:
                datos_img = archivo.read()
                if not datos_img:
                    raise ErrorServicio("La imagen seleccionada está vacía.")
                if len(datos_img) > config.LIMITE_IMAGEN:
                    raise ErrorServicio("La imagen supera el límite de 20 MB.")

            conn = conectar_sql()
            read_cur = conn.cursor(as_dict=True)
            write_cur = conn.cursor()

            catalogo_tipos = procesar.cargar_catalogo_tipos(read_cur)
            id_a_nombre = {tipo_id: nombre for nombre, tipo_id in catalogo_tipos.items()}

            if tiene_foto:
                nombre_blob = subir_foto_blob(archivo.filename, datos_img)
                write_cur.execute(
                    """
                    INSERT INTO QUEJAS (formato, texto_original, url_blob, procesada)
                    OUTPUT INSERTED.id
                    VALUES ('foto', NULL, %s, 0);
                    """,
                    (nombre_blob,),
                )
                queja_id = int(write_cur.fetchone()[0])
                conn.commit()
                _invalidar_cache_inicio()

                fila = {
                    "id": queja_id,
                    "formato": "foto",
                    "texto_original": None,
                    "url_blob": nombre_blob,
                }
                datos = procesar.procesar_queja(fila, catalogo_tipos)
                procesar.guardar_analisis(write_cur, queja_id, datos, error_msg=None)
                procesar.marcar_procesada(write_cur, queja_id)
                conn.commit()
                _invalidar_cache_inicio()

                mime_previa, _ = mimetypes.guess_type(archivo.filename)
                if not mime_previa:
                    mime_previa = "image/jpeg"

                resultado = {
                    "id_queja": queja_id,
                    "nombre": archivo.filename,
                    "blob": nombre_blob,
                    "previa": b64encode(datos_img).decode("ascii") if mime_previa != "image/tiff" else None,
                    "previa_mime": mime_previa,
                    "ocr": datos.get("texto_extraido") or "",
                    "traduccion": {
                        "idioma": datos.get("idioma"),
                        "confianza": None,
                        "texto_es": datos.get("texto_es") or "",
                    },
                    "analisis": {
                        "etiqueta": (datos.get("sentimiento") or "neutro").capitalize(),
                        "puntuaciones": {
                            "Positivo": datos.get("score_positivo") or 0.0,
                            "Neutro": datos.get("score_neutro") or 0.0,
                            "Negativo": datos.get("score_negativo") or 0.0,
                        },
                        "frases": [f.strip() for f in (datos.get("frases_clave") or "").split(",") if f.strip()],
                    },
                    "tipo": id_a_nombre.get(datos.get("id_tipo"), "consulta"),
                }
            else:
                write_cur.execute(
                    """
                    INSERT INTO QUEJAS (formato, texto_original, url_blob, procesada)
                    OUTPUT INSERTED.id
                    VALUES ('texto', %s, NULL, 0);
                    """,
                    (texto,),
                )
                queja_id = int(write_cur.fetchone()[0])
                conn.commit()
                _invalidar_cache_inicio()

                fila = {
                    "id": queja_id,
                    "formato": "texto",
                    "texto_original": texto,
                    "url_blob": None,
                }
                datos = procesar.procesar_queja(fila, catalogo_tipos)
                procesar.guardar_analisis(write_cur, queja_id, datos, error_msg=None)
                procesar.marcar_procesada(write_cur, queja_id)
                conn.commit()
                _invalidar_cache_inicio()

                resultado = {
                    "id_queja": queja_id,
                    "nombre": f"Texto #{queja_id}",
                    "blob": None,
                    "previa": None,
                    "previa_mime": None,
                    "ocr": texto,
                    "traduccion": {
                        "idioma": datos.get("idioma"),
                        "confianza": None,
                        "texto_es": datos.get("texto_es") or "",
                    },
                    "analisis": {
                        "etiqueta": (datos.get("sentimiento") or "neutro").capitalize(),
                        "puntuaciones": {
                            "Positivo": datos.get("score_positivo") or 0.0,
                            "Neutro": datos.get("score_neutro") or 0.0,
                            "Negativo": datos.get("score_negativo") or 0.0,
                        },
                        "frases": [f.strip() for f in (datos.get("frases_clave") or "").split(",") if f.strip()],
                    },
                    "tipo": id_a_nombre.get(datos.get("id_tipo"), "consulta"),
                }

            write_cur.close()
            read_cur.close()
            conn.close()
        except Exception as exc:
            if conn is not None:
                try:
                    conn.rollback()
                    conn.close()
                except Exception:
                    pass
            error = str(exc)

    return render_template(
        "formulario.html",
        texto=texto,
        resultado=resultado,
        error=error,
        avisos=avisos,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)