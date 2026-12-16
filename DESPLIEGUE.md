# Despliegue en Azure App Service

Esta guía detalla cómo desplegar y operar la aplicación web Flask y el pipeline de procesamiento de quejas en **Microsoft Azure** a partir del paquete autocontenido ubicado en la carpeta `despliegue/`.

---

## Contenido de la carpeta `despliegue/`

La carpeta `despliegue/` está organizada para funcionar de forma autónoma en Azure App Service e incluye los scripts, dependencias, plantillas, recursos y el paquete listo para WebJob:

```text
despliegue/
├── .deployment                 # Habilita el build en servidor durante el despliegue (Oryx)
├── procesar.zip                # Paquete listo para WebJob (run.sh, settings.json y código para procesar.py)
├── requirements.txt            # Dependencias Python (Flask, Gunicorn, SDKs de Azure, pymssql, etc.)
├── startup.sh                  # Comando de arranque de Gunicorn para la web Flask
├── dataset/                    # Datos y notas de ejemplo incluidos en el paquete
├── db/                         # Scripts SQL (DDL, DML de tipos, evaluación y limpieza)
├── src/
│   ├── .env.example            # Referencia de variables de entorno
│   ├── cargar_dataset.py       # Carga inicial de datos y fotos
│   ├── config.py               # Lectura de configuración y variables de entorno
│   ├── evaluar_ia.py           # Evaluación de clasificación con Azure OpenAI
│   ├── procesar.py             # Procesamiento por lotes (OCR, traducción, análisis y clasificación)
│   ├── prompt_clasificacion.txt
│   └── servicios/              # Clientes de Blob Storage, Vision, Translator, Language y OpenAI
└── web/
    ├── app.py                  # Aplicación Flask (/, /formulario y /foto/<id>)
    ├── static/                 # Estilos CSS y dashboard.js
    └── templates/              # Plantillas HTML (index.html y formulario.html)
```

---

## 1. Creación y configuración de Azure App Service

1. **Crear el recurso en Azure Portal:**
   - **Tipo de recurso:** *Web App* (*App Service*).
   - **Pila de ejecución:** *Python 3.12* sobre **Linux** (por ejemplo, plan gratuito *F1* o superior según disponibilidad y necesidades).
2. **Comando de inicio (`Startup Command`):**
   - Ve a **Configuración → Configuración → Configuración de la pila** y establece en **Comando de inicio**:
     ```bash
     bash startup.sh
     ```
   - El archivo `startup.sh` arranca la aplicación con Gunicorn escuchando en `${PORT:-8000}`, con *timeout* de `120` segundos y apuntando a `web.app:app`.
3. **Compilación de dependencias durante el despliegue:**
   - El archivo `.deployment` define `SCM_DO_BUILD_DURING_DEPLOYMENT=true` para que Oryx instale `requirements.txt` durante el despliegue.
   - Comprueba que el contenido de `despliegue/` quede en la raíz del sitio desplegado (`startup.sh`, `requirements.txt`, `web/`, `src/`, etc.).

---

## 2. Variables de entorno en App Service

En Azure Portal, ve a **Configuración → Variables de entorno → Edición avanzada**, pega el siguiente JSON completando los valores que correspondan y guarda los cambios:

```json
[
  {
    "name": "AZURE_OPENAI_API_KEY",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_OPENAI_API_VERSION",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_OPENAI_DEPLOYMENT_NAME",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_OPENAI_ENDPOINT",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_SQL_DATABASE",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_SQL_PASSWORD",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_SQL_SERVER",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_SQL_USER",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_STORAGE_CONNECTION_STRING",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "AZURE_STORAGE_CONTAINER",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "COMPARAR_CON_IA",
    "value": "false",
    "slotSetting": false
  },
  {
    "name": "LANGUAGE_ENDPOINT",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "LANGUAGE_KEY",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "MODO_SIMULADO",
    "value": "0",
    "slotSetting": false
  },
  {
    "name": "SCM_DO_BUILD_DURING_DEPLOYMENT",
    "value": "true",
    "slotSetting": false
  },
  {
    "name": "TRANSLATOR_ENDPOINT",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "TRANSLATOR_KEY",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "TRANSLATOR_REGION",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "VISION_ENDPOINT",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "VISION_KEY",
    "value": " ",
    "slotSetting": false
  },
  {
    "name": "WEBJOBS_STOPPED",
    "value": "0",
    "slotSetting": false
  },
  {
    "name": "WEBSITES_ENABLE_APP_SERVICE_STORAGE",
    "value": "true",
    "slotSetting": false
  }
]
```

---

## 3. Procedimiento de despliegue

### Opción A: despliegue mediante Azure CLI (ZIP deploy)

1. **Comprimir el contenido de `despliegue/`** (asegurándote de que `startup.sh` y `requirements.txt` queden en la raíz del `.zip`):
   - **Linux / macOS:**
     ```bash
     cd despliegue && zip -r ../app_despliegue.zip . -x "*.venv*" "*__pycache__*" "*.env" && cd ..
     ```
   - **Windows (PowerShell):**
     ```powershell
     Compress-Archive -Path despliegue\* -DestinationPath app_despliegue.zip -Force
     ```
2. **Subir el paquete al App Service:**
   ```bash
   az webapp deploy \
     --resource-group <TU_RESOURCE_GROUP> \
     --name <NOMBRE_DE_TU_WEBAPP> \
     --src-path app_despliegue.zip \
     --type zip
   ```
3. **Verificar el arranque y los logs:**
   - Revisa *Supervisión* → *Log stream* (o ejecuta `az webapp log tail`) para comprobar que Gunicorn inicia `web.app:app` sin errores y que la conexión a Azure SQL responde.

### Opción B: despliegue desde Git / VS Code / Azure Portal

- Conecta el repositorio o sube el paquete desde la extensión de Azure en VS Code o desde *Centro de implementación* (*Deployment Center*) del App Service.
- Verifica siempre que **Configuración → Configuración → Configuración de la pila → Comando de inicio** tenga `bash startup.sh` y que las variables de entorno estén guardadas antes de reiniciar el servicio.

---

## 4. Procesamiento por lotes: Azure WebJobs o ejecución manual de `procesar.py`

El diseño del sistema separa la **web de consulta y alta** (`web/app.py`) del **procesamiento por lotes** (`src/procesar.py`) para que las peticiones HTTP del cuadro de mando no queden bloqueadas por tareas de OCR, traducción o llamadas a servicios cognitivos.

Para procesar las quejas pendientes (`procesada = 0`) puedes optar por **configurar el WebJob en App Service** o **ejecutar `src/procesar.py` directamente de forma manual desde la terminal**:

### Opción 1: mediante Azure WebJob (`procesar.zip`)

En la carpeta `despliegue/` ya se encuentra preparado el archivo **`procesar.zip`**, que incluye:
- `run.sh`: script de entrada que ejecuta el proceso por lotes en el entorno del App Service.
- `settings.json`: configuración del WebJob.
- El código necesario para ejecutar `procesar.py` (OCR, traducción, análisis de sentimiento/frases clave y clasificación de quejas pendientes).

Para darlo de alta:
1. En el App Service, ve a **Configuración → WebJobs** (o *Tareas en segundo plano / WebJobs*) y selecciona **Agregar**.
2. Indica el **Nombre** del WebJob, sube el archivo **`despliegue/procesar.zip`** y elige el **Tipo** (*A petición* / *Programado* o *Continuo*, según la programación definida en `settings.json`, por defecto programado cada minuto `0 */1 * * * *`, o el uso deseado).
3. Asegúrate de mantener `WEBJOBS_STOPPED` en `"0"` y `WEBSITES_ENABLE_APP_SERVICE_STORAGE` en `"true"` en las variables de entorno del App Service, teniendo en cuenta las limitaciones del plan elegido.

### Opción 2: ejecución manual de `procesar.py` desde la terminal

Si prefieres lanzar el lote bajo demanda o en pruebas sin depender del WebJob, puedes ejecutar `src/procesar.py` directamente desde la terminal (con las variables de entorno cargadas en el entorno o en `src/.env` y apuntando a la base de datos de Azure SQL):

```bash
python src/procesar.py
```

---

## 5. Comprobaciones post-despliegue

1. Accede a la URL del App Service (`https://<tu-app>.azurewebsites.net/`) y comprueba que cargan los KPIs, gráficos y el listado paginado.
2. Prueba el alta de una queja desde `/formulario` y verifica que queda registrada en `QUEJAS` y reflejada en `ANALISIS`.
3. Si usas el WebJob, revisa en **WebJobs** (dentro del App Service) el historial de ejecuciones y los logs; si ejecutas `python src/procesar.py` desde la terminal, revisa la salida en consola para confirmar que completa el lote sin errores de conexión a SQL o de cuotas (`429`).