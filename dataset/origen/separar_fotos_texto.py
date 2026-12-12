"""
Selecciona 20 quejas de forma aleatoria (según la semilla) para ser transformadas a notas
manuscritas y las almacena en quejas_fotos_20.csv. De igual modo las restantes las almacena en 
quejas_texto_100.csv
"""

import pandas as pd

ARCHIVO_ENTRADA = "dataset_120.csv"
ARCHIVO_FOTOS = "quejas_fotos_20.csv"
ARCHIVO_TEXTO = "quejas_texto_100.csv"
POR_IDIOMA = 5
SEMILLA = 42


def main() -> None:
    df = pd.read_csv(ARCHIVO_ENTRADA, encoding="utf-8")

    # Seleccionar 5 filas de cada idioma (20 en total) para convertir a fotos
    df_fotos = (
        df.groupby("language", group_keys=False)
        .sample(n=POR_IDIOMA, random_state=SEMILLA)
    )

    # El resto (100 filas) quedan como quejas de texto
    df_texto = df.drop(df_fotos.index)

    # Ordenar por el índice original para mantener consistencia
    df_fotos = df_fotos.sort_index()
    df_texto = df_texto.sort_index()

    df_fotos.to_csv(ARCHIVO_FOTOS, index=False, encoding="utf-8")
    df_texto.to_csv(ARCHIVO_TEXTO, index=False, encoding="utf-8")

    print(f"Guardadas {len(df_fotos)} filas en '{ARCHIVO_FOTOS}':")
    print(df_fotos["language"].value_counts().to_string())
    print(f"\nGuardadas {len(df_texto)} filas en '{ARCHIVO_TEXTO}':")
    print(df_texto["language"].value_counts().to_string())


if __name__ == "__main__":
    main()