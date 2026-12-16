# Evaluación de clasificación con Azure OpenAI

Informe generado a partir de los resultados sobre el conjunto etiquetado de la tabla `EVALUACION`.

---

## Resumen de métricas

| Métrica | Valor |
| :--- | :--- |
| **Modelo** | `gpt-4.1-mini` |
| **Total en `EVALUACION`** | `60` |
| **Evaluadas con respuesta** | `60` |
| **Aciertos** | `52` |
| **Fallos** | `8` |
| **Errores de ejecución** | `0` |
| **Porcentaje de aciertos** | `86.67%` |
| **Tiempo total** | `453.97 s` |
| **Tokens de entrada** | `20331` |
| **Tokens de salida** | `223` |
| **Coste estimado (USD)** | `$0.008489` |

---

## Detalle de fallos (`8` casos)

1. **`id=4`**
   - **Esperado:** `problema técnico`
   - **Predicho:** `otros`
   - **Texto:** Estimados, me gustaría saber si hay alguna actualización próxima para el software Drug Discovery que solucione algunos errores menores que he encontrado. No es urgente, pero apreciaría una respuesta.

2. **`id=25`**
   - **Esperado:** `producto defectuoso`
   - **Predicho:** `problema técnico`
   - **Texto:** Hola soporte, tras la última actualización, la pantalla de mi Spectre x360 se mantiene negra al arrancar. Necesito el dispositivo con urgencia para trabajos importantes. Ya he quitado la batería y reiniciado, pero no sirve de nada. ¿Podrían ayudarme lo antes posible? Muchas gracias, Max Bauer

3. **`id=34`**
   - **Esperado:** `producto defectuoso`
   - **Predicho:** `problema técnico`
   - **Texto:** La aspiradora ya no arranca después de la última actualización.

4. **`id=36`**
   - **Esperado:** `problema técnico`
   - **Predicho:** `producto defectuoso`
   - **Texto:** Hola equipo de soporte, estoy experimentando un problema de calibración con mi cinta de correr VR. Después de usarla unos 25-30 minutos, el seguimiento empieza a fallar, lo que afecta a mi experiencia de RV. He intentado recalibrarla, pero el problema persiste. ¿Pueden ayudarme a diagnosticar y resolverlo? Gracias de antemano. Saludos cordiales, Alex Turner

5. **`id=39`**
   - **Esperado:** `facturación`
   - **Predicho:** `otros`
   - **Texto:** Hola equipo de contabilidad, quisiera realizar un cambio en mi contrato actual en cuanto a la dirección corporativa. Ahora operamos desde la calle Gran Vía, 52, 28013 Madrid. ¿Podrían generar un nuevo contrato con esta dirección? No hay urgencia pero apreciaría la confirmación. Gracias de antemano.

6. **`id=47`**
   - **Esperado:** `producto defectuoso`
   - **Predicho:** `problema técnico`
   - **Texto:** Hola soporte, mi tarjeta gráfica se ha estado sobrecalentando desde la última actualización. ¿Qué puedo hacer? Saludos, Lena Schmidt

7. **`id=105`**
   - **Esperado:** `producto defectuoso`
   - **Predicho:** `problema técnico`
   - **Texto:** Hola equipo de soporte, Estoy teniendo problemas para conectar mi Huion Inspiroy H1060P a mi PC. A veces pierde la conexión y otras veces no es detectado por completo. Ya probé diferentes puertos USB y cables, pero el problema sigue. ¿Podrían ayudarme con una solución? Gracias de antemano.

8. **`id=108`**
   - **Esperado:** `facturación`
   - **Predicho:** `otros`
   - **Texto:** Señoras y señores, por favor explíquense el estado actual de mi contrato nº 123456.  Existen incertidumbres sobre la duración y la estructura de tarifas. Es extremadamente urgente, ya que la próxima semana vence un plazo. Muchas gracias y un cordial saludo, Martin Keller