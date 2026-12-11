# Notas manuscritas de prueba

Las notas son ficticias. Cada JPG tiene 1.600 píxeles de ancho y un TXT con las líneas que contiene. Conserva el nombre del archivo al subirlo para que Vision simulado encuentre la transcripción.

| Imagen | Idioma | Tipo esperado | Cómo se generó |
| --- | --- | --- | --- |
| [queja_es.jpg](queja_es.jpg) · [texto](queja_es.txt) | Español | Queja | Pillow, Kalam y cuaderno rayado |
| [sugerencia_es.jpg](sugerencia_es.jpg) · [texto](sugerencia_es.txt) | Español | Sugerencia | Pillow, Caveat y pósit amarillo |
| [felicitacion_es.jpg](felicitacion_es.jpg) · [texto](felicitacion_es.txt) | Español | Felicitación | ImageGen, nota sobre madera |
| [complaint_en.jpg](complaint_en.jpg) · [texto](complaint_en.txt) | Inglés | Queja | ImageGen, hoja rayada sobre una mesa gris |
| [suggestion_fr.jpg](suggestion_fr.jpg) · [texto](suggestion_fr.txt) | Francés | Sugerencia | Pillow, Handlee y folio |
| [beschwerde_de.jpg](beschwerde_de.jpg) · [texto](beschwerde_de.txt) | Alemán | Queja | Pillow, Patrick Hand y cuaderno rayado |
| [consulta_it.jpg](consulta_it.jpg) · [texto](consulta_it.txt) | Italiano | Consulta | Pillow, Caveat y folio |
| [dificil_es.jpg](dificil_es.jpg) · [texto](dificil_es.txt) | Español | Queja | Pillow, Nanum Pen Script con apoyo de Handlee para tildes y papel arrugado |

Las notas renderizadas incorporan rotación, grano, sombra, iluminación irregular y un ligero desenfoque. Para regenerarlas, activa el entorno de un paso y ejecuta `python generar_muestras.py` desde esta carpeta. La prueba de caligrafía difícil sirve para comparar la foto y el texto esperado durante la demostración con OCR real. En simulación, la app devuelve el TXT completo.

## Fuentes y licencias

| Familia | Fuente | Licencia incluida |
| --- | --- | --- |
| Caveat | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/caveat) | [OFL](fuentes/caveat/OFL.txt) |
| Handlee | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/handlee) | [OFL](fuentes/handlee/OFL.txt) |
| Kalam | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/kalam) | [OFL](fuentes/kalam/OFL.txt) |
| Nanum Pen Script | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/nanumpenscript) | [OFL](fuentes/nanumpenscript/OFL.txt) |
| Patrick Hand | [Google Fonts](https://github.com/google/fonts/tree/main/ofl/patrickhand) | [OFL](fuentes/patrickhand/OFL.txt) |

## Instrucciones de las dos fotos generadas

Se usó ImageGen integrado. Se comprobó visualmente la escritura de cada foto y después se transcribió y convirtió la imagen a JPG.

- **Felicitación.** Foto de móvil horizontal, cenital, de una nota crema sobre mesa de madera, con luz lateral natural, leve giro y bolígrafo azul. Escribir en líneas separadas y sin texto adicional «El técnico fue muy amable.», «Resolvió todo con paciencia.» y «Muchas gracias por la ayuda.»
- **Queja en inglés.** Foto de móvil horizontal, casi cenital, de una hoja rayada y algo gastada sobre mesa gris piedra, con luz irregular de ventana, bolígrafo azul y el texto enfocado. Escribir en líneas separadas y sin texto adicional «My router still does not work.», «Three visits did not fix it.» y «Please help me solve this.»
