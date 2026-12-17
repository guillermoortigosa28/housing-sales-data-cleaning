# Notas de revisión (para el autor)

## ¿Merece la pena subir este proyecto?

**Sí, como proyecto complementario de Data Analytics/Data Engineering.** Su valor no está en aplicar un algoritmo sofisticado, sino en demostrar criterio de calidad de datos y un proceso trazable y reutilizable. Para que resulte convincente, el README debe explicar qué se revisa, por qué se recodifica y qué riesgos tienen las imputaciones.

## Problemas concretos del script original que se han corregido

1. `yr_renovated` se convertía a `str` y luego se comparaba con el entero `0`. Eso puede producir un indicador `prueba` incorrecto. Ahora `renovated` conserva 0, 1 y ausencias correctamente.
2. `.astype(str)` sobre una columna con nulos podía generar la categoría ficticia `'nan'`. Se utiliza el tipo nullable de pandas y se imputa después, según corresponda.
3. La ruta absoluta con `os.chdir('C:\\Users\\...')` impedía la ejecución en otros ordenadores. Ahora se acepta `--input` y el proyecto usa rutas portables.
4. La función docente de detección de atípicos se aplicaba a todas las variables numéricas explicativas, incluidas posibles fechas y coordenadas. Ahora se revisan de manera conservadora únicamente las medidas de superficie; latitudes/longitudes se validan por sus límites físicos.
5. La categoría de plantas `2+` contenía valores desde 2,5; se ha renombrado `2.5+` para reflejar lo que significa.
6. Se llamaba repetidamente a la detección de atípicos para calcular porcentajes y para sustituir valores. Ahora se detectan en una única pasada y se genera un listado de revisión.
7. Los nulos y la proporción de ausencias por fila se trataban como categorías de texto; ahora `prop_missings` es una variable numérica de 0 a 1.
8. La imputación aleatoria de categorías dependía del estado global del generador de números aleatorios. Ahora usa una semilla configurable y probabilidades observadas.
9. Llamadas de exploración como `datos.dtypes` en un `.py` no imprimían ninguna tabla por sí mismas. Ahora se guardan perfiles CSV y un informe JSON que puede examinarse realmente.
10. La lógica dependía de `FuncionesMineria.py`, código proporcionado por un profesor. Se ha reimplementado la funcionalidad necesaria sin redistribuir ese fichero.

## Qué debes poder explicar en una entrevista

- **No todo atípico es un error**. Una casa muy grande puede ser real; por defecto se deja señalada y solo se sustituye con `--outliers replace` cuando se haya justificado.
- **La imputación altera los datos**. La media puede distorsionar variables sesgadas; la imputación aleatoria puede preservar frecuencias aproximadamente, pero no necesariamente asociaciones entre columnas.
- **Evitar leakage**. Si entrenas modelos con esta información, divide los datos antes de aprender parámetros de imputación; y no uses `luxury` para predecir `price` ni `price` para predecir `luxury`.
- **Categorizar pierde información**. El agrupamiento se justifica en el contexto de la práctica, no es una receta universal para todos los modelos.
- **No se han contrastado los resultados reales**. Falta el Excel `VentaViviendas.xlsx`; la versión revisada supera pruebas con datos sintéticos, pero no se pueden afirmar cifras reales de limpieza.

## Verificación con el Excel original (17/12/2026)

Ahora se ha podido ejecutar con las **5.000 viviendas** de `VentaViviendas.xlsx`. No se elimina ninguna fila. Se han detectado 29 valores inverosímiles de dormitorios (29–70, frente a los demás casos 0–10), 382 códigos `-1` en parcela, 106 códigos `-1` en vistas al mar, 40 `?` en estado, 3 fechas de construcción y 1 renovación posteriores a la venta. Los 29 dormitorios se convierten en nulos **antes** de agrupar categorías. Se marcan 269 medidas extremas de superficie para revisar, sin borrarlas; se detecta una fila idéntica a otra, sin poder confirmar que sea una venta duplicada. Tras imputación quedan 0 nulos de entrada. Las **10 pruebas automáticas** pasan.

El ZIP **no contiene** el Excel real ni los resultados a nivel de vivienda; sí una muestra totalmente sintética de 60 filas y un resumen agregado de los resultados reales para exhibir el trabajo de forma prudente.

## Estado de la entrega

- Código Python revisado, autocontenido, con comentarios breves por fase.
- Documentación de reglas y limitaciones.
- Diez pruebas automáticas superadas con datos sintéticos y ejecución completa con las 5.000 observaciones reales.
- Se incluyen solo datos de demostración sintéticos y gráficos y resúmenes agregados reales; **no** el Excel original ni filas depuradas. Publica el fichero real solo si dispones de autorización.
