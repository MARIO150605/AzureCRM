# Paso 6 · Redactar un borrador en el idioma del cliente

`servicios/respuesta_ia.py` lee las instrucciones de `prompt_respuesta.txt` y envía a Foundry la nota original, el idioma detectado y el tipo de mensaje. Translator devuelve la versión en español del borrador. Para las notas en español, la misma respuesta se muestra en las dos columnas.

El cliente oficial `OpenAI` usa la API **Responses** de Azure. La aplicación construye la URL con el endpoint base y la versión configurada, y envía el nombre del despliegue en `model`. [API v1 en Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle) · [Modelos compatibles con Responses](https://learn.microsoft.com/en-us/azure/cognitive-services/openai/quickstart)

## Cuota y modelo para la clase

Usa la suscripción docente o institucional para la demostración. La documentación de cuotas publica filas con «N/A» para Azure for Students, incluidas las cuotas de Batch de `gpt-4o-mini` y `gpt-5.4-mini`. Los límites de inferencia dependen de modelo, región, tipo de despliegue y suscripción. Comprueba la capacidad disponible en Foundry para el despliegue concreto. Si el portal indica 0 TPM, conserva la simulación para los alumnos. La tabla pública no confirma una cuota universal de 0 TPM para todas las combinaciones. [Cuotas y límites](https://learn.microsoft.com/en-us/azure/foundry/openai/quotas-limits) · [Administrar cuota](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/quota)

La demo propone **`gpt-5.4-mini`**, una opción ligera posterior a `gpt-4o-mini` y compatible con Responses. **`gpt-5.4-nano`** es otra opción ligera si aparece con capacidad en la región elegida. Valida el despliegue con las notas sintéticas durante la preparación docente. [Catálogo de modelos](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure) · [Regiones y despliegues](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)

## Crear el recurso y desplegar el modelo para la demo docente

1. En el portal de Azure, busca **Azure OpenAI → Crear**. En **Datos básicos**, selecciona la suscripción docente, un grupo propio como `rg-crm-uva-docente`, nombre único `oai-crm-uva-<alias>`, una región que ofrezca el modelo y cuota (por ejemplo, **Europa occidental** para Global Standard si está disponible en tu suscripción), y el nivel **Standard S0** del recurso si el asistente lo pide.
2. En **Redes**, selecciona acceso al endpoint desde el entorno que ejecutará Flask y mantén habilitada la autenticación por clave. Conserva el filtro de contenido predeterminado del servicio. En **Etiquetas**, puedes usar `curso=crm-uva`. Pulsa **Revisar y crear → Crear → Ir al recurso**. [Crear el recurso Azure OpenAI](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/create-resource?pivots=web-portal)
3. En el recurso usa **Ir a Microsoft Foundry**. En **Despliegues** o **Modelos y endpoints**, elige **Desplegar modelo base**, busca `gpt-5.4-mini` y selecciona una versión disponible. Nombre de despliegue sugerido `crm-respuestas`. Elige **Global Standard** si la institución permite el procesamiento global y hay cuota. En otro caso, elige una opción disponible acorde con su política de datos. Revisa el límite de TPM del propio despliegue y deja el filtro de contenido predeterminado. Pulsa **Desplegar**. [Tipos y regiones de despliegue](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
4. Abre el despliegue y consulta **Consumir / Ver código**. Configura las variables solo en el entorno del profesor o en App Service. Los alumnos pueden ejecutar esta fase en simulado con sus propias copias.

| Variable | Dónde obtener el valor |
| --- | --- |
| `AZURE_OPENAI_ENDPOINT` | Recurso Azure OpenAI → **Claves y punto de conexión → Endpoint**. Copia la URL base del recurso, sin la ruta `/openai/v1/`. |
| `AZURE_OPENAI_API_KEY` | Misma página → **Clave 1** o **Clave 2**. |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Foundry → **Despliegues → Nombre**, por ejemplo `crm-respuestas`. |
| `AZURE_OPENAI_API_VERSION` | Foundry → **Consumir / Ver código**. Usa `v1`, el segmento de versión de la URL de Responses. |

Configura también [Blob](../paso1_blob/README.md), [Vision](../paso2_ocr/README.md), [Translator](../paso3_traduccion/README.md) y [Language](../paso5_analisis/README.md) para la demo de principio a fin. El [procedimiento de App Service](DESPLIEGUE.md) indica dónde colocar estas variables en la aplicación docente.

## Ejecutar y probar en local

Ejecuta estos comandos desde esta carpeta con Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
MODO_SIMULADO=1 python -m pytest -q
MODO_SIMULADO=1 python -m flask --app app run
```

Abre `http://127.0.0.1:5000/` y sube [`consulta_it.jpg`](../muestras/consulta_it.jpg). Aparece el tipo Consulta y un borrador que empieza por «Grazie per la tua domanda.» Su versión en español empieza por «Gracias por tu consulta.»

Para la ejecución con Azure del profesor, copia `.env.example` a `.env`, rellena las variables de esta etapa y de las etapas anteriores, y arranca Flask con `MODO_SIMULADO=0`. Si falta un valor de un servicio, su aviso de simulación sigue visible.
