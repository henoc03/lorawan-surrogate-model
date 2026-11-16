# Fuentes y criterios para cerrar la fase 3

Consulta: 29 de octubre de 2026. Esta nota distingue hechos documentados, evidencia del repositorio y propuestas de análisis. No constituye una validación experimental de la propagación.

## Qué es SPLAT! y qué comprobaría

SPLAT! significa *Signal Propagation, Loss, And Terrain*. Es una herramienta libre de análisis de radio que produce informes de trayecto y mapas de pérdida/cobertura. Incluye los modelos Longley–Rice ITM e ITWOM. La página del autor distribuye SPLAT! 1.4.2 y el código fuente. [Página oficial de John A. Magliacane](https://www.qsl.net/kd2bd/splat.html).

Para contrastar con `itmlogic` hay que seleccionar **ITM con `-olditm`**, porque SPLAT! 1.4.2 usa ITWOM por defecto. Sus archivos QTH expresan longitud positiva al oeste y altura sobre el terreno, en pies salvo que se añada `m`. Requiere terreno en archivos SDF; las elevaciones se guardan en metros enteros y el programa asigna nivel del mar si falta una tesela. El archivo LRP controla frecuencia, refractividad, suelo, clima, polarización y porcentajes estadísticos. [Manual oficial, secciones INPUT FILES y OPTIONS](https://www.qsl.net/kd2bd/splat.pdf).

**Inferencia para el diseño del contraste:** cambiar a SRTM o remuestrear el MDE propio a SDF mezcla discrepancias del terreno con discrepancias de implementación. Conviene primero dar el mismo perfil numérico y los mismos parámetros a `itmlogic` y a la rutina ITM incluida en SPLAT!, describiendo el resultado como verificación del núcleo. La ejecución completa de la interfaz CLI, si se hace, debe documentar por separado el remuestreo y la extracción del perfil.

La coincidencia entre implementaciones comprueba consistencia numérica, no que las pérdidas sean correctas en Llano Grande. La validez física sigue necesitando evidencia frente a mediciones.

## ITM, sus avisos y el límite de las conclusiones

NTIA describe ITM como un modelo basado en teoría electromagnética y datos empíricos que incluye pérdida de espacio libre, difracción y dispersión troposférica; su documentación delimita los trayectos a más de 1 km. NTIA declara que la implementación C++ 1.3 es funcionalmente idéntica a la FORTRAN 1.2.2 archivada. [Repositorio oficial actual](https://github.com/NTIA/itm) y [archivo de la versión 1.2.2](https://github.com/NTIA/itm-longley-rice).

En la API histórica, `errnum=3` indica una combinación de parámetros fuera de rango y resultados probablemente inválidos. El código comprueba, en cada extremo, ángulo de horizonte superior a 0,2 rad, distancia al horizonte inferior a 0,1 veces o superior a tres veces la de terreno liso, y también una distancia de enlace inferior a la mínima derivada de alturas efectivas. El perfil numérico tiene el formato `[n_intervalos, paso_m, elevaciones_m...]`; la refractividad se corrige con la altitud antes del cálculo. [Código oficial histórico de NTIA, `lrprop` y `point_to_pointMDH`](https://raw.githubusercontent.com/NTIA/itm-longley-rice/master/cpp/ITMDLL.cpp).

La API actual de NTIA separa códigos de retorno y bits de advertencia; sus códigos no deben compararse directamente con el entero `kwx` histórico. Explicita advertencias de ángulos grandes y horizontes demasiado cercanos o lejanos. [Documentación oficial de errores y advertencias](https://github.com/NTIA/itm/blob/master/ERRORS_AND_WARNINGS.md).

**Evidencia local ya guardada:** el conjunto tiene 60.541 enlaces ITM; 56.080 tienen `kwx=3` (92,63 %) y 4.461 no tienen aviso. La tabla `10_etiquetas_itm/tablas/condiciones_aviso3.csv` atribuye el 92,63 % al horizonte cercano y el 46,04 % al ángulo grande; las condiciones se solapan. Estos porcentajes proceden del repositorio, no de un experimento nuevo de esta nota.

**Recomendación:** preservar todos los códigos y reportar las diferencias entre implementaciones también por estado de aviso. No borrar enlaces con aviso sin analizar el sesgo que introduciría, ni describirlos como válidos porque una segunda implementación devuelva la misma pérdida. Si se mantiene el conjunto completo, las conclusiones deben referirse a imitación del simulador bajo estas condiciones.

## Cómo justificar los 100.000 pares

Bitterling, Nettersheim, Hees y Rademacher estudian explícitamente el efecto del tamaño de entrenamiento en pérdida LoRa: parten de 64.294 mediciones urbanas procesadas y evalúan tamaños de entrenamiento entre 100 y 48.220. Muestran rendimientos decrecientes y que evaluar gateways no vistos cambia el error respecto a particiones aleatorias. Es una fuente directamente pertinente para justificar **el procedimiento de curvas de aprendizaje y validación geográfica**, pero su escenario urbano medido a 868 MHz difiere del sintético montañoso a 915 MHz. No establece que 100.000 sea necesario o suficiente aquí. [Artículo primario, secciones III–V, agosto de 2026](https://arxiv.org/html/2608.11083v1); ya existe la clave `bitterling2026sample` en `References.bib`.

Como respaldo metodológico adicional, Viering y Loog describen curvas de aprendizaje para estudiar generalización según tamaño del conjunto; advierten que sus formas son diversas y no existe un modelo universal. [The Shape of Learning Curves: a Review, versión 2, 2022](https://arxiv.org/abs/2103.10948v2).

**Inferencia:** buscar un artículo que use exactamente 100.000 pares no justificaría por sí solo este tamaño. La justificación defendible combina presupuesto de simulación, cobertura de los estratos y evidencia empírica del error marginal al aumentar datos.

La curva local de `08_resultados/tablas/curva_aprendizaje.csv` usa etiquetas Bullington y solo el cuadrante 0 como validación. Es un antecedente, no evidencia suficiente de saturación para la etiqueta mixta ITM/Bullington. Además, 100.000 es el tamaño total: con validación por cuatro cuadrantes cada ajuste usa aproximadamente 75.000 para entrenar, y los restantes para validar.

**Protocolo propuesto, sin ejecutar en esta nota:**

1. Fijar el modelo piloto y los hiperparámetros antes de estudiar tamaños. Reservar el mismo cuadrante para validación en cada pliegue y tomar subconjuntos anidados del resto.
2. Comparar, por ejemplo, 2.000, 5.000, 10.000, 20.000, 40.000 y el máximo disponible de entrenamiento por pliegue. Repetir varias semillas manteniendo estratos de distancia y terreno.
3. Guardar RMSE y MAE globales, por tramo de distancia, por etiqueta física y por aviso. Contar gateways únicos; muchos pares de un mismo gateway no equivalen a ubicaciones independientes.
4. Declarar un criterio práctico de mejora marginal antes de interpretar resultados. Presentar la variabilidad entre semillas y cuadrantes. No afirmar saturación si la curva sigue bajando apreciablemente.
5. Si hay mejora importante al llegar al máximo, ampliar el conjunto. Si no se evalúa un tamaño superior, escribir que 100.000 es un presupuesto inicial respaldado por la curva observada, sin asegurar optimalidad o suficiencia universal.

## Redacción sugerida para el artículo

Texto que puede usarse **antes** de disponer de la curva definitiva:

> Se fijó un presupuesto inicial de 100.000 pares, seleccionado mediante muestreo estratificado proporcional por terreno y distancia. Su suficiencia se evaluará mediante curvas de aprendizaje con etiquetas ITM/Bullington y validación por cuadrantes, siguiendo el análisis de dependencia entre tamaño y error aplicado a LoRa por Bitterling et al. El tamaño no se adopta como un umbral universal.

Texto para describir el contraste **solo cuando se haya ejecutado**:

> Se contrastaron las pérdidas de una muestra estratificada de enlaces con la rutina ITM distribuida en SPLAT!, usando perfiles y parámetros idénticos. Se reportaron diferencias y códigos de aviso por enlace. Este contraste verifica consistencia de implementación; la exactitud física en el área queda pendiente de mediciones de campo.

Los valores de diferencias y la identificación de versión/huella del código deben completarse con los resultados reales. No sustituirlos por una afirmación de concordancia anticipada.

## Observación de código para comprobar durante el contraste

En el `master` consultado de `itmlogic`, el chequeo superior del horizonte TX compara `dl[1]` con `3*dls[0]`, mientras el código histórico NTIA usa el mismo índice de extremo en ambas magnitudes. Es una discrepancia observable de código fuente, **sin evidencia aquí de que explique los avisos o pérdidas locales**, y no debe atribuirse automáticamente a la versión instalada. [Fuente primaria de `itmlogic`, líneas 58–66](https://raw.githubusercontent.com/edwardoughton/itmlogic/master/src/itmlogic/lrprop.py). Verificar la versión exacta antes de concluir.
