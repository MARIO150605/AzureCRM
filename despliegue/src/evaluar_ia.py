import os
import time
from pathlib import Path

from openai import OpenAI

import config
from procesar import (
    _quitar_tildes,
    cargar_catalogo_tipos,
    conectar_sql,
    obtener_texto_segun_formato,
    reintentar_429,
    resolver_id_tipo,
    traducir_a_espanol,
)
from servicios import respuesta_ia

# Tarifas de referencia GPT 4.1 mini (Global) por 1 millón de tokens (USD)
PRECIO_INPUT_1M = float(os.getenv("OPENAI_PRECIO_INPUT_1M", "0.40"))
PRECIO_OUTPUT_1M = float(os.getenv("OPENAI_PRECIO_OUTPUT_1M", "1.60"))

# Ritmo seguro para 10 RPM (60s / 10 = 6s; 6.5s reduce errores 429)
PAUSA_ENTRE_PETICIONES = float(os.getenv("OPENAI_PAUSA_SEG", "6.5"))

RUTA_PROMPT = config.BASE / "prompt_clasificacion.txt"
RUTA_SALIDA = Path(
    os.getenv("RUTA_EVALUACION_IA", str(config.RAIZ_PROYECTO / "evaluacion_ia.txt"))
)


def cargar_instrucciones_clasificacion(tipos_catalogo: list[str]) -> str:
    if not RUTA_PROMPT.is_file():
        raise FileNotFoundError(f"No se encuentra el archivo de prompt en: {RUTA_PROMPT}")
    plantilla = RUTA_PROMPT.read_text(encoding="utf-8").strip()
    if not plantilla:
        raise ValueError(f"El archivo de prompt está vacío: {RUTA_PROMPT}")
    listado = ", ".join(tipos_catalogo)
    if "{tipos_catalogo}" in plantilla:
        return plantilla.replace("{tipos_catalogo}", listado)
    return f"{plantilla}\nTipos permitidos: [{listado}]."


def obtener_filas_evaluacion(cursor) -> list[dict]:
    cursor.execute(
        """
        SELECT
            e.id_queja,
            e.tipo_correcto,
            q.formato,
            q.texto_original,
            q.url_blob,
            a.texto_es
        FROM EVALUACION e
        JOIN QUEJAS q ON q.id = e.id_queja
        LEFT JOIN ANALISIS a ON a.id_queja = e.id_queja
        WHERE e.tipo_correcto IS NOT NULL
        ORDER BY e.id_queja ASC;
        """
    )
    return cursor.fetchall()


def obtener_texto_en_espanol(fila: dict) -> str:
    texto_es = (fila.get("texto_es") or "").strip()
    if texto_es:
        return texto_es
    texto_base = obtener_texto_segun_formato(fila)
    if not texto_base:
        return ""
    _, traducido = traducir_a_espanol(texto_base)
    return traducido


def clasificar_fila_con_ia(
    cliente: OpenAI,
    texto_es: str,
    instrucciones: str,
    tipos_catalogo: list[str],
) -> tuple[str, int, int]:
    resp = reintentar_429(
        cliente.responses.create,
        model=config.AZURE_OPENAI_DEPLOYMENT_NAME,
        instructions=instrucciones,
        input=texto_es,
        max_output_tokens=30,
        store=False,
    )
    raw = (resp.output_text or "").strip()
    tipo_detectado = next(
        (t for t in tipos_catalogo if _quitar_tildes(t).lower() in _quitar_tildes(raw).lower()),
        raw,
    )

    usage = getattr(resp, "usage", None)
    t_in = int(getattr(usage, "input_tokens", 0) or 0)
    t_out = int(getattr(usage, "output_tokens", 0) or 0)
    return tipo_detectado, t_in, t_out


def main() -> None:
    if respuesta_ia.en_simulacion():
        raise RuntimeError(
            "Azure OpenAI está en simulación o faltan variables en .env "
            "(AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT_NAME, AZURE_OPENAI_API_VERSION)."
        )

    conn = conectar_sql()
    cursor = conn.cursor(as_dict=True)
    catalogo_tipos = cargar_catalogo_tipos(cursor)
    filas = obtener_filas_evaluacion(cursor)
    cursor.close()
    conn.close()

    if not filas:
        print("No hay filas en EVALUACION con tipo_correcto.")
        return

    tipos_catalogo = list(catalogo_tipos.keys())
    instrucciones = cargar_instrucciones_clasificacion(tipos_catalogo)

    fallos: list[str] = []
    aciertos = 0
    errores_ejecucion = 0
    total_in = 0
    total_out = 0

    t0 = time.perf_counter()
    with OpenAI(
        base_url=respuesta_ia.url_api(),
        api_key=config.AZURE_OPENAI_API_KEY,
        timeout=30,
        max_retries=0,
    ) as cliente:
        for idx, fila in enumerate(filas):
            qid = fila["id_queja"]
            esperado_raw = (fila["tipo_correcto"] or "").strip()
            id_esperado = resolver_id_tipo(esperado_raw, catalogo_tipos)

            try:
                texto_es = obtener_texto_en_espanol(fila)
                if not texto_es:
                    errores_ejecucion += 1
                    fallos.append(
                        f"id={qid} | esperado={esperado_raw} | predicho=SIN_TEXTO | error=texto vacío"
                    )
                    continue

                pred_raw, u_in, u_out = clasificar_fila_con_ia(
                    cliente, texto_es, instrucciones, tipos_catalogo
                )
                total_in += u_in
                total_out += u_out

                id_pred = resolver_id_tipo(pred_raw, catalogo_tipos)
                coincide = (
                    id_esperado is not None and id_pred is not None and id_esperado == id_pred
                ) or (
                    _quitar_tildes(esperado_raw).lower() == _quitar_tildes(pred_raw).lower()
                )

                if coincide:
                    aciertos += 1
                else:
                    extracto = texto_es.replace("\r", " ").replace("\n", " ")[:100]
                    fallos.append(
                        f"id={qid} | esperado={esperado_raw} | predicho={pred_raw} | texto={extracto}"
                    )
            except Exception as exc:
                errores_ejecucion += 1
                fallos.append(f"id={qid} | esperado={esperado_raw} | predicho=ERROR | detalle={exc}")

            if idx < len(filas) - 1 and PAUSA_ENTRE_PETICIONES > 0:
                time.sleep(PAUSA_ENTRE_PETICIONES)

    elapsed = time.perf_counter() - t0
    evaluadas_validas = len(filas) - errores_ejecucion
    pct_acierto = (aciertos / evaluadas_validas * 100.0) if evaluadas_validas > 0 else 0.0
    coste_usd = (total_in / 1_000_000) * PRECIO_INPUT_1M + (total_out / 1_000_000) * PRECIO_OUTPUT_1M

    lineas = [
        "=== EVALUACION CLASIFICACION CON AZURE OPENAI ===",
        f"Modelo: {config.AZURE_OPENAI_DEPLOYMENT_NAME}",
        f"Total en EVALUACION: {len(filas)}",
        f"Evaluadas con respuesta: {evaluadas_validas}",
        f"Aciertos: {aciertos}",
        f"Fallos: {len(fallos)}",
        f"Errores de ejecucion: {errores_ejecucion}",
        f"Porcentaje de aciertos: {pct_acierto:.2f}%",
        f"Tiempo total: {elapsed:.2f} s",
        f"Tokens entrada: {total_in}",
        f"Tokens salida: {total_out}",
        f"Coste estimado (USD): ${coste_usd:.6f}",
        "",
        "--- FALLOS (uno por linea) ---",
        *fallos,
    ]

    RUTA_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    RUTA_SALIDA.write_text("\n".join(lineas), encoding="utf-8")
    print(f"Informe guardado en: {RUTA_SALIDA}")
    print(
        f"Aciertos: {aciertos}/{evaluadas_validas} ({pct_acierto:.2f}%) | "
        f"Tiempo: {elapsed:.2f}s | Coste: ${coste_usd:.6f}"
    )


if __name__ == "__main__":
    main()