# Publicar la aplicación Flask en Azure App Service con VS Code

Este procedimiento está pensado para la demostración con Azure del profesor. En el ensayo local usa los comandos de [README.md](README.md) y deja `MODO_SIMULADO=1`.

## 1 · Preparar los recursos

Crea un grupo `rg-crm-uva` en la suscripción de la práctica. Usa los nombres como ejemplos y elige un sufijo propio donde se requiera un nombre único. Conserva los valores de sus claves en la configuración del entorno que ejecuta la app. [Grupos de recursos en el portal](https://learn.microsoft.com/es-es/azure/azure-resource-manager/management/manage-resource-groups-portal)

| Recurso | Datos básicos y opciones del formulario | Dónde obtener los valores |
| --- | --- | --- |
| Blob Storage | **Cuentas de almacenamiento → Crear**. En el grupo de la práctica, usa `stcrmuva<alias>`, Europa occidental, StorageV2 Estándar y LRS. En **Avanzado**, selecciona Hot, habilita la clave de cuenta y deshabilita el acceso anónimo. En **Redes**, permite la conexión desde App Service. Crea el contenedor privado `notas-manuscritas`. | **Claves de acceso → Cadena de conexión** y **Contenedores → Nombre**. [Guía de Blob](../paso1_blob/README.md) |
| Vision | **Computer Vision → Crear**, recurso individual, mismo grupo, `vision-crm-uva-<alias>`, Europa occidental, **Free F0** si está disponible. En **Redes**, habilita el endpoint para el aula y App Service con acceso por clave. | **Claves y punto de conexión → Punto de conexión** y **Clave 1 o 2**. [Guía de Vision](../paso2_ocr/README.md) |
| Translator | **Translator → Crear**, recurso individual, mismo grupo, `translator-crm-uva-<alias>`, región **Global**, **Free F0** si está disponible. En **Redes**, habilita el endpoint para el aula y App Service con acceso por clave. | **Claves y punto de conexión → Traducción de texto** y **Clave 1 o 2**. En **Información general** consulta la ubicación. [Guía de Translator](../paso3_traduccion/README.md) |
| Language, desde el paso 5 | **Language service → Crear → Continuar para crear el recurso**. Usa el mismo grupo, Europa occidental, `language-crm-uva-<alias>` y **Free F0** si está disponible. Acepta el aviso de IA responsable y permite el acceso por clave. | **Claves y punto de conexión → Punto de conexión** y **Clave 1 o 2**. [Guía de Language](../paso5_analisis/README.md) |
| Azure OpenAI, desde el paso 6 | **Azure OpenAI → Crear**, suscripción y grupo docentes, `oai-crm-uva-<alias>`, región con cuota, **Standard S0**. En Foundry despliega `gpt-5.4-mini` si hay capacidad. | Azure OpenAI → **Claves y punto de conexión**, y Foundry → **Despliegues → Consumir**. [Guía de Foundry](../paso6_respuesta_ia/README.md) |

En las pestañas adicionales de cada recurso, conserva las opciones descritas en su guía y confirma **Revisar y crear** antes de crearlo. Los recursos separados de Vision, Translator y Language pueden usar F0. El multiservicio S0 es de pago y comparte una clave. [Creación del multiservicio](https://learn.microsoft.com/es-es/azure/ai-services/multi-service-resource)

## 2 · Crear la aplicación web en el portal

1. Busca **App Services → Crear → Aplicación web**. En **Datos básicos**, selecciona la suscripción que alojará la app, el grupo `rg-crm-uva` y un nombre único `app-crm-uva-<alias>`. Selecciona **Código**, **Python 3.12**, **Linux**, y **Europa occidental** o una región permitida.
2. En **Plan de App Service**, selecciona un plan Linux de esa región o crea `asp-crm-uva-<alias>`. Escoge **Free F1** si está disponible, o **Basic B1** para la demo docente si se acepta el coste del plan. [Precios de App Service Linux](https://azure.microsoft.com/es-es/pricing/details/app-service/linux/)
3. En **Base de datos**, deja desactivada la creación. En **Implementación**, deja deshabilitada la implementación continua. El despliegue manual se realiza desde VS Code con la cuenta de Azure. Si aparece **Autenticación básica**, puedes mantenerla deshabilitada con un cliente de despliegue compatible con Microsoft Entra. [Autenticación para la implementación](https://learn.microsoft.com/en-us/azure/app-service/deploy-authentication-types)
4. En **Redes**, habilita el acceso público para abrir la demo desde el aula sin una red virtual. Para la práctica puedes dejar desactivada la integración con red virtual y omitir Application Insights en **Supervisión**. En **Etiquetas**, puedes añadir `curso=crm-uva`. Pulsa **Revisar y crear → Crear → Ir al recurso**. [Asistente de creación y despliegue Python](https://learn.microsoft.com/es-es/azure/app-service/quickstart-python)

## 3 · Añadir variables de aplicación y arranque

En la aplicación web abre **Configuración → Variables de entorno → Configuración de la aplicación → Agregar**. Añade cada variable como configuración de aplicación. Guarda y aplica los cambios. Usa los valores de los recursos descritos arriba. [Variables de aplicación](https://learn.microsoft.com/es-es/azure/app-service/configure-common?tabs=portal#configure-app-settings)

| Variable | Valor |
| --- | --- |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true`. Oryx instala `requirements.txt` durante el despliegue. |
| `MODO_SIMULADO` | `0` para usar los servicios configurados. Usa `1` para el ensayo íntegro sin ellos. |
| `AZURE_STORAGE_CONNECTION_STRING` | Cadena completa de **Claves de acceso** de la cuenta Storage. |
| `AZURE_STORAGE_CONTAINER` | Nombre del contenedor privado, `notas-manuscritas` en el ejemplo. |
| `VISION_ENDPOINT`, `VISION_KEY` | Punto de conexión y clave de Vision. |
| `TRANSLATOR_ENDPOINT`, `TRANSLATOR_KEY` | Endpoint de traducción de texto y clave de Translator. |
| `TRANSLATOR_REGION` | Código de ubicación, `global` si se creó con la región Global. |
| `LANGUAGE_ENDPOINT`, `LANGUAGE_KEY` | Punto de conexión y clave de Language si publicas el paso 5 o 6. |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` | Endpoint base y clave de Azure OpenAI si publicas el paso 6. |
| `AZURE_OPENAI_DEPLOYMENT_NAME`, `AZURE_OPENAI_API_VERSION` | Nombre del despliegue y versión `v1` si publicas el paso 6. |

En **Configuración → Configuración general** o **Configuración de pila**, localiza **Comando de inicio** e introduce `bash startup.sh`. Guarda. El script abre Gunicorn en `0.0.0.0:8000` con la aplicación `app:app`. Para el flujo con compilación remota usa el despliegue ZIP con automatización de compilación. [Configuración de Gunicorn y Oryx](https://learn.microsoft.com/es-es/azure/app-service/configure-language-python)

## 4 · Publicar desde VS Code y comprobar

1. Abre en VS Code una copia limpia de la carpeta del paso que vas a desplegar. `app.py`, `requirements.txt` y `startup.sh` deben quedar en la raíz, con `templates/`, `static/` y `servicios/` al mismo nivel. Mantén `muestras_ocr/` para la simulación y `prompt_respuesta.txt` para el paso 6. Prepara la copia sin `.env`, `.venv`, cachés ni `uploads_simulado/`.
2. Para la sesión con Azure, abre la vista **Azure** con la extensión **Azure App Service** e inicia sesión con la cuenta autorizada para la aplicación web. En **Resources**, despliega **Suscripción → App Services**. Pulsa con el botón derecho sobre la aplicación web, elige **Deploy to Web App…**, selecciona la carpeta del paso y confirma el destino. [Despliegue desde VS Code](https://learn.microsoft.com/en-us/azure/app-service/quickstart-python?pivots=python-framework-flask&tabs=vs-code#deploy-your-application-code-to-azure)
3. Comprueba el log del despliegue en **Output** y abre **Browse Website** cuando termine. En el paso 4, sube `suggestion_fr.jpg`. Deben aparecer su imagen, texto reconocido, idioma y traducción al español. Con los tres servicios configurados y `MODO_SIMULADO=0` la página se ejecuta en Azure. La redacción del OCR y la traducción pueden variar respecto de las transcripciones simuladas.
4. Si aparece la página por defecto o un error de arranque, revisa en **Deployment Center → Logs** que Oryx encontró `requirements.txt`. En **Log stream**, revisa que Gunicorn encuentre `app:app`. Si la portada muestra un aviso de simulación, comprueba que todos los nombres de variables del servicio coincidan con la tabla. Para Blob simulado, la carpeta de subida local es temporal dentro del entorno de App Service. [Diagnóstico de aplicaciones Python](https://learn.microsoft.com/en-us/azure/app-service/configure-language-python#troubleshooting)
