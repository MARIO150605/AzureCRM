"""
Recorta las primeras 120 filas del dataset original, conserva las
columnas "queue", "priority", "language", "text", limpia espacios y 
genera dataset120.csv
"""

from pathlib import Path
import pandas as pd

ARCHIVO_ORIGEN = Path("ticket_helpdesk_labeled_multi_languages_english_spain_french_german.csv")
ARCHIVO_SALIDA = Path("dataset_120.csv")
COLUMNAS = ["queue", "priority", "language", "text"]
NUM_FILAS = 120


def main() -> None:
    df = pd.read_csv(ARCHIVO_ORIGEN, encoding="utf-8")
    df_120 = df[COLUMNAS].head(NUM_FILAS)
    df_120.to_csv(ARCHIVO_SALIDA, index=False, encoding="utf-8")
    print(f"Copiadas {len(df_120)} filas y las columnas {COLUMNAS} a '{ARCHIVO_SALIDA}'.")


if __name__ == "__main__":
    main()