from base64 import b64encode
from collections import Counter
from pathlib import Path
import sys

from flask import Flask, render_template, request
import pymssql

RAIZ = Path(__file__).resolve().parent.parent
PASO6_DIR = RAIZ / "paso6_respuesta_ia"

if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
if str(PASO6_DIR) not in sys.path:
    sys.path.insert(0, str(PASO6_DIR))

import config  # noqa: E402
from servicios import language, respuesta_ia, storage, traductor, vision  # noqa: E402
from servicios.errores import ErrorServicio  # noqa: E402

BASE_WEB = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder=str(BASE_WEB / "templates"),
    static_folder=str(BASE_WEB / "static"),
    static_url_path="/static",
)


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


def obtener_foto_base64(url_blob: str | None) -> str | None:
    if not url_blob:
        return None
    try:
        ruta = Path(url_blob)
        if ruta.is_file():
            datos = ruta.read_bytes()
        elif storage.en_simulacion():
            candidata = storage.CARPETA / ruta.name
            if not candidata.is_file():
                return None
            datos = candidata.read_bytes()
        else:
            from azure.storage.blob import BlobServiceClient

            with BlobServiceClient.from_connection_string(
                config.AZURE_STORAGE_CONNECTION_STRING,
                retry_total=0,
                connection_timeout=5,
                read_timeout=20,
            ) as cliente:
                contenedor = cliente.get_container_client(config.AZURE_STORAGE_CONTAINER)
                datos = contenedor.get_blob_client(ruta.name).download_blob().readall()
        return b64encode(datos).decode("ascii")
    except Exception:
        return None


def obtener_quejas(cursor, filtros: dict) -> list[dict]:
    sql = """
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
        WHERE 1 = 1
    """
    params = []

    if filtros.get("tipo"):
        sql += " AND LOWER(COALESCE(t.nombre, '')) = LOWER(%s)"
        params.append(filtros["tipo"])
    if filtros.get("sentimiento"):
        sql += " AND LOWER(COALESCE(a.sentimiento, '')) = LOWER(%s)"
        params.append(filtros["sentimiento"])
    if filtros.get("idioma"):
        sql += " AND LOWER(COALESCE(a.idioma, '')) = LOWER(%s)"
        params.append(filtros["idioma"])
    if filtros.get("formato"):
        sql += " AND LOWER(COALESCE(q.formato, '')) = LOWER(%s)"
        params.append(filtros["formato"])

    sql += " ORDER BY q.id DESC;"
    cursor.execute(sql, tuple(params))
    filas = cursor.fetchall()

    for fila in filas:
        if (fila.get("formato") or "").strip().lower() == "foto":
            fila["foto_b64"] = obtener_foto_base64(fila.get("url_blob"))
        else:
            fila["foto_b64"] = None

    return filas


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

    servicios = [storage, vision, traductor, language, respuesta_ia]
    avisos = [s.NOMBRE for s in servicios if s.en_simulacion()]

    try:
        conn = conectar_sql()
        cursor = conn.cursor(as_dict=True)
        resumen = obtener_resumen(cursor)
        stats = obtener_estadisticas(cursor)
        quejas = obtener_quejas(cursor, filtros)
        opciones = obtener_opciones_filtro(cursor)
        cursor.close()
        conn.close()
    except ErrorServicio as exc:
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
            filtros=filtros,
            opciones={"tipos": [], "sentimientos": [], "idiomas": [], "formatos": []},
        )

    return render_template(
        "index.html",
        error=None,
        avisos=avisos,
        resumen=resumen,
        stats=stats,
        quejas=quejas,
        filtros=filtros,
        opciones=opciones,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)