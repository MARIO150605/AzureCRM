# Sistema de Clasificación y Análisis de Quejas de Clientes en Azure

Aplicación web y pipeline de procesamiento por lotes en **Python 3.12** que ingesta quejas de clientes en formato **texto** o **foto**, extrae el texto mediante OCR, detecta el idioma y lo traduce al español, analiza sentimiento y frases clave, clasifica cada mensaje según el catálogo de negocio y muestra los resultados en un panel web interactivo con **Flask** y **Chart.js**.

![](assets/FotoWeb.png)

---

## Dataset de origen

El dataset base utilizado para preparar las quejas de prueba y validación procede del recurso publicado en Kaggle:
[Queue Priority Prediction & Sentiment Analysis (Kaggle)](https://www.kaggle.com/code/sukanto/queue-priority-prediction-sentiment-analysis).

A partir de él se realizó un proceso de preparación y selección de datos (`dataset/origen/preparar_dataset.py` y `dataset/origen/separar_fotos_texto.py`) en el que:
- Se seleccionaron únicamente las columnas `queue`, `priority`, `language` y `text` y se tomaron las primeras 120 filas (`dataset_120.csv`).
- Se separaron de forma muestreada 20 registros (5 por idioma, con semilla fija `42`) para generar las notas manuscritas en imagen (`dataset/quejas_fotos_20.csv` y `dataset/notas/nota_01_*` ... `nota_20_*`).
- Las 100 filas restantes se destinaron al lote de entrada en texto (`dataset/quejas_texto_100.csv`).

---

## Arquitectura y flujo del sistema

![Diagrama de flujo del sistema](assets/DiagramaFlujo.png)

El sistema separa la **ingesta y el procesamiento** de la **consulta visual**:

- **Almacenamiento de imágenes (`Azure Blob Storage`):** guarda las fotografías en un contenedor privado con nombres únicos.
- **Base de datos relacional (`Azure SQL Database`):** almacena las quejas recibidas (`QUEJAS`), el catálogo de categorías (`TIPOS`), los resultados del análisis (`ANALISIS`) y el conjunto de validación (`EVALUACION`).
- **Extracción OCR (`Azure AI Vision · Image Analysis 4.0 Read`):** transcribe el texto de las imágenes almacenadas en Blob Storage.
- **Detección de idioma y traducción (`Azure AI Translator`):** identifica el idioma de origen y traduce el mensaje al español.
- **Análisis de sentimiento y frases clave (`Azure AI Language`):** calcula las puntuaciones (`positivo`, `neutro`, `negativo`) y extrae las frases clave más relevantes.
- **Clasificación por tipo:**
  - **Motor por reglas en Python** (por defecto): ponderación aproximada por frases, palabras y raíces sin tilde.
  - **Clasificación asistida por IA** (opcional, `COMPARAR_CON_IA=true`): mediante **Azure OpenAI / Microsoft Foundry** (`gpt-4.1-mini`).
- **Cuadro de mando web (`Flask`):**
  - Panel `/` con KPIs, 6 gráficos dinámicos (`Chart.js`), filtros por tipo, sentimiento, idioma y formato, listado paginado.
  - Formulario `/formulario` para dar de alta y analizar nuevas quejas de texto o imagen al instante.

Para el despliegue en la nube (Azure App Service, variables de entorno, WebJob, etc.), consulta `DESPLIEGUE.md`.

---

## Base de datos (Azure SQL Database)

| Tabla | Columnas |
| :--- | :--- |
| `tipos` | `id`, `nombre` (`facturación`, `producto defectuoso`, `problema técnico`, `atencion recibida`, `otros`), `descripcion` |
| `quejas` | `id`, `formato` (`texto` / `foto`), `cola`, `prioridad`, `texto_original` (si es texto), `url_blob` (si es foto), `fecha`, `procesada` (`0` / `1`) |
| `analisis` | `id_analisis`, `id_queja`, `texto_extraido`, `idioma`, `texto_es`, `sentimiento` (`positivo` / `neutro` / `negativo`), `score_positivo`, `score_neutro`, `score_negativo`, `frases_clave`, `id_tipo`, `metodo_clasif` (`reglas` / `IA`), `fecha_analisis`, `error` (si lo hubo) |
| `evaluacion` | `id_evaluacion`, `id_queja`, `tipo_correcto`, `texto_correcto` |[cite: 2]

---

## Estructura del proyecto

```text
.
├── README.md                   # Documentación del proyecto y ejecución en local
├── DESPLIEGUE.md               # Guía de despliegue en Azure App Service y WebJob
├── diagramaFlujo.png           # Diagrama de flujo de procesamiento de quejas
├── requirements.txt            # Dependencias Python del proyecto
├── dataset/
│   ├── notas/                  # Imágenes de notas manuscritas (nota_01_en.jpg ... nota_20_en.jpg)
│   ├── origen/                 # Dataset original y scripts de preparación
│   ├── quejas_fotos_20.csv     # Metadatos de las 20 quejas en imagen
│   └── quejas_texto_100.csv    # 100 quejas en texto multilingüe
├── db/
│   ├── DDL.sql                 # Creación de tablas TIPOS, QUEJAS, ANALISIS y EVALUACION
│   ├── DMLtipos.sql            # Carga inicial del catálogo de tipos de queja
│   ├── DMLevaluacion.sql       # Conjunto de evaluación etiquetado manualmente
│   ├── delete_analisis.sql     # Limpieza de tabla ANALISIS
│   └── delete_quejas.sql       # Limpieza de tabla QUEJAS
├── src/
│   ├── .env.example            # Plantilla de variables de entorno
│   ├── cargar_dataset.py       # Carga inicial de CSV e imágenes en Azure SQL y Blob Storage
│   ├── config.py               # Carga de configuración y límites de entrada
│   ├── evaluar_ia.py           # Evaluación de precisión, tiempos y coste con Azure OpenAI
│   ├── procesar.py             # Procesamiento por lotes (OCR, traducción, análisis y clasificación)
│   ├── prompt_clasificacion.txt
│   └── servicios/
│       ├── errores.py          # Gestión unificada de errores de Azure
│       ├── language.py         # Cliente de Azure AI Language
│       ├── respuesta_ia.py     # Cliente de Microsoft Foundry / Azure OpenAI
│       ├── storage.py          # Cliente de Azure Blob Storage
│       ├── traductor.py        # Cliente de Azure AI Translator
│       └── vision.py           # Cliente de Azure AI Vision (OCR)
├── web/
│   ├── app.py                  # Aplicación Flask (rutas /, /formulario y /foto/<id>)
│   ├── static/
│   │   ├── dashboard.js        # Inicialización de gráficos Chart.js y despliegue de fichas
│   │   ├── estilos.css         # Estilos de /formulario
│   │   └── styles.css          # Estilos del dashboard /
│   └── templates/
│       ├── formulario.html     # Formulario de alta y análisis individual
│       └── index.html          # Cuadro de mando de estadísticas y listado
└── despliegue/                 # Paquete preparado para despliegue web en Azure
```

---

## Instalación y ejecución en local

Todos los comandos siguientes se ejecutan desde la **raíz del proyecto**.

### 1. Requisitos previos

- **Python 3.12** instalado en el sistema.
- Recursos aprovisionados en **Microsoft Azure**:
  - **Azure SQL Database** (con regla de firewall habilitada para tu IP pública y acceso de servicios de Azure).
  - **Azure Storage Account** (con un contenedor privado para almacenar las imágenes).
  - **Azure AI Vision**, **Azure AI Translator** y **Azure AI Language**.
  - *(Opcional)* **Azure OpenAI / Microsoft Foundry** con un despliegue activo (`gpt-4.1-mini`) si se desea habilitar la clasificación o evaluación por IA.

### 2. Crear y activar el entorno virtual

Desde la raíz del proyecto, crea el entorno virtual:

```bash
python -m venv .venv
```

Actívalo según tu terminal:

- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):**
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  ```

### 3. Instalar las dependencias

Con el entorno virtual activado, actualiza `pip` e instala los paquetes definidos en `requirements.txt`:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configurar las variables de entorno

Crea el archivo `src/.env` a partir de la plantilla `src/.env.example`:

- **Windows (PowerShell):**
  ```powershell
  Copy-Item src\.env.example src\.env
  ```
- **Linux / macOS:**
  ```bash
  cp src/.env.example src/.env
  ```

Edita `src/.env` y rellena los valores de tus recursos:

- `AZURE_STORAGE_CONNECTION_STRING` y `AZURE_STORAGE_CONTAINER`
- `VISION_ENDPOINT` y `VISION_KEY`
- `TRANSLATOR_ENDPOINT`, `TRANSLATOR_KEY` y `TRANSLATOR_REGION`
- `LANGUAGE_ENDPOINT` y `LANGUAGE_KEY`
- `AZURE_SQL_SERVER`, `AZURE_SQL_DATABASE`, `AZURE_SQL_USER` y `AZURE_SQL_PASSWORD`
- *(Opcional)* `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT_NAME`, `AZURE_OPENAI_API_VERSION` y `COMPARAR_CON_IA=false`

### 5. Inicializar la base de datos en Azure SQL

Conéctate a tu instancia de Azure SQL Database (desde Azure Portal Query Editor, Azure Data Studio o SSMS) y ejecuta los scripts de `db/` en este orden:

1. `db/DDL.sql` — crea las tablas `TIPOS`, `QUEJAS`, `ANALISIS` y `EVALUACION`.
2. `db/DMLtipos.sql` — carga el catálogo de categorías de negocio.
3. `db/DMLevaluacion.sql` — *(opcional)* carga los registros etiquetados para validar precisión.

### 6. Cargar el dataset y ejecutar el procesamiento por lotes

Desde la raíz del proyecto:

1. **Ingestar las 120 quejas iniciales** (100 en texto + 20 en imagen) en `QUEJAS` y subir las fotos a Blob Storage:
   ```bash
   python src/cargar_dataset.py
   ```

2. **Procesar las quejas pendientes** (`procesada = 0`) mediante OCR, traducción, análisis de sentimiento, frases clave y clasificación:
   ```bash
   python src/procesar.py
   ```

3. *(Opcional)* **Evaluar la clasificación con Azure OpenAI** sobre la tabla `EVALUACION` (genera `evaluacion_ia.txt` con aciertos, tiempos y coste estimado):
   ```bash
   python src/evaluar_ia.py
   ```

### 7. Levantar la aplicación web Flask en local

Desde la raíz del proyecto, ejecuta:

```bash
flask --app web/app.py run
```

Accede desde el navegador a:

- **Cuadro de mando de estadísticas y listado:** `http://localhost:5000/`
- **Formulario de alta y análisis en tiempo real:** `http://localhost:5000/formulario`