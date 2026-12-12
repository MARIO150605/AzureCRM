from pathlib import Path
import sys

import pandas as pd
import pymssql

RAIZ = Path(__file__).resolve().parent
PASO6_DIR = RAIZ / "paso6_respuesta_ia"

if str(PASO6_DIR) not in sys.path:
    sys.path.insert(0, str(PASO6_DIR))

import config  # noqa: E402
from servicios.storage import CARPETA, en_simulacion, guardar_imagen  # noqa: E402

FORMATOS = {
    "JPEG": {"jpg", "jpeg"},
    "PNG": {"png"},
    "BMP": {"bmp"},
    "TIFF": {"tif", "tiff"},
}
EXTENSIONES_IMAGEN = tuple(ext for grupo in FORMATOS.values() for ext in grupo)


def resolver_foto_nota(numero_nota: int, idioma: str) -> Path:
    """Busca en config.FOTOS_DIR la imagen correspondiente a la foto #NN (dos dígitos)."""
    idioma_limpio = str(idioma).strip()
    nn = f"{numero_nota:02d}"

    candidatas = [
        *(config.FOTOS_DIR / f"nota_{nn}_{idioma_limpio}.{ext}" for ext in EXTENSIONES_IMAGEN),
        *(config.FOTOS_DIR / f"notas_{nn}_{idioma_limpio}.{ext}" for ext in EXTENSIONES_IMAGEN),
        *(config.FOTOS_DIR / f"nota_{numero_nota}_{idioma_limpio}.{ext}" for ext in EXTENSIONES_IMAGEN),
        *(config.FOTOS_DIR / f"notas_{numero_nota}_{idioma_limpio}.{ext}" for ext in EXTENSIONES_IMAGEN),
    ]
    for ruta in candidatas:
        if ruta.is_file():
            return ruta

    for patron in (f"nota*_{nn}_{idioma_limpio}*", f"nota*_{numero_nota}_{idioma_limpio}*"):
        for ruta in sorted(config.FOTOS_DIR.glob(patron)):
            if ruta.is_file() and ruta.suffix.lower().lstrip(".") in EXTENSIONES_IMAGEN:
                return ruta

    raise FileNotFoundError(
        f"No se encontró imagen para la foto #{numero_nota} ({idioma_limpio}) en '{config.FOTOS_DIR}'."
    )


def extraer_cuenta_blob(conn_str: str) -> str | None:
    for parte in conn_str.split(";"):
        if parte.strip().lower().startswith("accountname="):
            return parte.split("=", 1)[1].strip()
    return None


def construir_url_blob(nombre_blob: str) -> str:
    if en_simulacion():
        return str(CARPETA / nombre_blob)

    cuenta = extraer_cuenta_blob(config.AZURE_STORAGE_CONNECTION_STRING)
    contenedor = config.AZURE_STORAGE_CONTAINER.strip("/")
    if cuenta and contenedor:
        return f"https://{cuenta}.blob.core.windows.net/{contenedor}/{nombre_blob}"
    return f"{contenedor}/{nombre_blob}" if contenedor else nombre_blob


def leer_bytes_foto(ruta_foto: Path) -> bytes:
    tamano = ruta_foto.stat().st_size
    if tamano >= config.LIMITE_IMAGEN:
        raise ValueError(f"La imagen '{ruta_foto.name}' supera el límite permitido en config.")
    return ruta_foto.read_bytes()


def main() -> None:
    if not all([
        config.AZURE_SQL_SERVER,
        config.AZURE_SQL_DATABASE,
        config.AZURE_SQL_USER,
        config.AZURE_SQL_PASSWORD,
    ]):
        raise ValueError(
            "Faltan AZURE_SQL_SERVER, AZURE_SQL_DATABASE, AZURE_SQL_USER o AZURE_SQL_PASSWORD en config/.env."
        )

    df_texto = pd.read_csv(config.TEXTO_CSV)
    df_fotos = pd.read_csv(config.FOTOS_CSV)

    conn = pymssql.connect(
        server=config.AZURE_SQL_SERVER,
        user=config.AZURE_SQL_USER,
        password=config.AZURE_SQL_PASSWORD,
        database=config.AZURE_SQL_DATABASE,
        port=1433,
        timeout=30,
        login_timeout=30,
    )
    cursor = conn.cursor()

    insert_sql = """
        INSERT INTO quejas (
            formato,
            cola,
            prioridad,
            texto_original,
            url_blob,
            procesada
        )
        VALUES (%s, %s, %s, %s, %s, 0);
    """

    cargadas_texto = 0
    for _, row in df_texto.iterrows():
        cola = str(row["queue"]).strip() if pd.notna(row["queue"]) else None
        prioridad = int(row["priority"]) if pd.notna(row["priority"]) else None
        texto = str(row["text"]) if pd.notna(row["text"]) else None

        cursor.execute(insert_sql, ("texto", cola, prioridad, texto, None))
        cargadas_texto += 1

    cargadas_fotos = 0
    for idx, row in df_fotos.iterrows():
        numero_nota = idx + 1
        cola = str(row["queue"]).strip() if pd.notna(row["queue"]) else None
        prioridad = int(row["priority"]) if pd.notna(row["priority"]) else None
        idioma = str(row["language"]).strip() if pd.notna(row["language"]) else ""

        ruta_foto = resolver_foto_nota(numero_nota, idioma)
        datos_foto = leer_bytes_foto(ruta_foto)
        nombre_blob = guardar_imagen(ruta_foto.name, datos_foto)
        url_blob = construir_url_blob(nombre_blob)

        cursor.execute(insert_sql, ("foto", cola, prioridad, None, url_blob))
        cargadas_fotos += 1

    conn.commit()
    cursor.close()
    conn.close()

    print(
        f"Carga completada: {cargadas_texto} de texto + {cargadas_fotos} de foto "
        f"= {cargadas_texto + cargadas_fotos} filas insertadas en 'quejas'."
    )


if __name__ == "__main__":
    main()