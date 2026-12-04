# Guía del código del proyecto de Machine Learning

Explica, paso a paso, dónde está cada parte del proyecto de Aprendizaje Automático y qué hace. Sirve para responder preguntas del tipo «¿dónde se calcula X?» o «¿cómo se validó Y?».

- **Cuaderno principal:** `MachinelearningCRISP.ipynb`. Las secciones (2.6, 3.2…) son los títulos del cuaderno.
- **Código compartido:** paquete `lora_sustituto/`.
- **Resultados:** `resultados/crisp/`. **Datos:** `datos/`. **Modelos entrenados:** `modelos/`.

---

## 1. La idea en una figura

```
 Curvas de nivel (IGN)        Modelo físico base          Datos (X, y)
 datos/crudos/*.json   ──►   ITM (≥1 km) + Bullington ──►  100 000 pares
        │                     (lora_sustituto/itm.py,       datos/procesados/*.npz
        ▼                      bullington.py)                     │
 MDE 10 m (GeoTIFF)                                               ▼
 datos/procesados/*.tif ──► 12 descriptores del trayecto ──► Sustituto (red neuronal)
                            (bullington.py)        modelos/base_12_red_neuronal.joblib
                                                                  │
                                                                  ▼
                          Algoritmo genético ◄── tabla de cobertura (candidata × nodo)
                          (evolutivo.py)              (cobertura.py)
                                  │
                                  ▼
                 N gateways ──► verificación con el modelo físico base (≤ 2 pp)
```

- **Qué se aprende:** la **pérdida de señal (dB)** entre un gateway y un nodo, a partir de 12 descriptores del terreno.
- **Etiqueta (la "respuesta correcta"):** la calcula un simulador físico, no hay mediciones de campo.
- **Para qué sirve el modelo:** sustituye al simulador dentro de un algoritmo genético que decide **cuántos gateways y dónde** (fase 5).

---

## 2. Cómo ejecutarlo

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128   # o la versión CPU
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 MachinelearningCRISP.ipynb
```

- **Duración:** unos 27 min en un i7-13700H; el entrenamiento (fase 3) toma unos 10.
- **Prueba rápida:** `LORA_RAPIDO=1` corre todo con menos configuraciones (unos 20 min) y guarda en `rapido/`, sin tocar los resultados entregados.
- **No hace falta ejecutar para ver resultados:** el cuaderno está guardado con todas sus salidas.

---

## 3. El cuaderno, fase por fase

La estructura sigue CRISP-ML(Q): seis fases, cada una con código, figuras, discusión y conclusiones.

### Fase 1. Comprensión del negocio y de los datos (sección 1)

Solo texto: contexto de Llano Grande, objetivo del modelo y papel de cada zona.

- **Llano Grande:** zona de desarrollo. Se entrena y se valida por cuadrantes.
- **Los Santos norte:** zona externa. Nunca se usa para entrenar, solo para probar.

La primera celda de código lee `LORA_RAPIDO`.

### Fase 2. Preparación de los datos (secciones 2.1 a 2.12)

Es la fase más larga: aquí se **fabrica** el conjunto de datos.

| Sección | Qué hace | Dónde está el código | Qué produce |
|---|---|---|---|
| 2.1 Recursos | Importa librerías, define las dos zonas (recuadros de 10 × 10 km en CRTM05) y el estilo de figuras | Cuaderno | — |
| 2.2 Curvas de nivel | Descarga las curvas 1:5000 del IGN por WFS (solo si no existen) y las valida automáticamente: sistema de referencia, geometrías, equidistancia de 10 m y curvas índice. Elimina tramos de menos de 1 m y duplicados | Cuaderno (`descargar_curvas`, `cargar_y_limpiar`) | `datos/crudos/CurvasNivel*.json` |
| 2.3 MDE | Interpola las curvas a una grilla de 1000 × 1000 celdas de 10 m con cuatro métodos (TIN, Clough–Tocher, cada uno con y sin filtro gaussiano). Elige el de menor error en curvas retenidas: se aparta el 10 % de las curvas, se interpola sin ellas y se mide el error, 3 veces | Cuaderno (`interpolar`, `indicadores`) | `datos/procesados/mde_*.tif` (gana Clough–Tocher: 3,84 m frente a 4,88 m) |
| 2.4 Exploración del terreno | Pendiente, orientación, TPI (posición topográfica), distancia a la curva más cercana y semivariograma | Cuaderno | Figuras 3–5 |
| 2.5 Partición | Divide Llano Grande en **4 cuadrantes de 5 × 5 km**, los pliegues de validación. Los Santos no se divide | Cuaderno (y `terreno.cargar_zona`) | Figura 6 |
| 2.6 Muestreo | Sortea **3000 gateways** en Llano Grande y 1000 en Los Santos, estratificados en 27 estratos (terciles de elevación × pendiente × TPI). A cada uno le asigna 200 nodos repartidos en 8 tramos de distancia (100 m a 7 km), **siempre dentro del mismo cuadrante**, para que ningún enlace cruce entre pliegues. La altura del gateway se sortea entre 4, 6, 12, 18, 24 y 30 m | `muestreo.py` (`muestrear_pares`) | 595 244 pares en Llano Grande y 200 000 en Los Santos |
| 2.7 Descriptores y simulador | Extrae el perfil del terreno (1024 muestras) entre gateway y nodo, calcula la pérdida con **Bullington** (espacio libre + difracción, UIT-R P.526) y los **12 descriptores**. Incluye pruebas del simulador contra valores teóricos (terreno plano y filo de cuchillo) | `bullington.py` (`J`, `simular`) y cuaderno (`simular_lote`) | — |
| 2.8 Conjuntos | Guarda X, y, pliegue y celdas, con huella SHA-256 para comprobar la reproducibilidad | Cuaderno | `datos/procesados/pares_*.npz`, `.json` y `_muestra.csv` |
| 2.9 Análisis y línea base | Distribución de la etiqueta, LoS frente a NLoS, **línea base log-distancia** por cuadrantes (15,8 dB), una prueba rápida con HGB, la curva de aprendizaje y la correlación de Spearman | Cuaderno (`ajustar_logdist`, `ajustar_hgb`) | Figuras 9–12 |
| 2.10 Modelo físico base | Sortea **100 000 pares** estratificados (estrato del gateway × tramo de distancia) y los re-etiqueta: **ITM si d ≥ 1 km, Bullington si no** (el **modelo físico base**; Bullington bajo 1 km porque ITM no es válido ahí). Hace lo mismo con todo Los Santos | `lora_sustituto/etiquetas.py` + `itm.py` | `pares_modelado_llano_grande.npz` y `pares_los_santos_itm.npz` |
| 2.11–2.12 | Discusión y conclusiones | Texto | — |

**Los 12 descriptores** (`config.COLUMNAS_X`):

| Descriptor | Qué mide |
|---|---|
| `dist_m` | Distancia horizontal gateway–nodo |
| `desnivel_m` | Cota del nodo menos cota del gateway |
| `h_ant_gw_m` | Altura de la antena del gateway |
| `los` | 1 si hay línea de vista |
| `despeje_fresnel_min` | Peor despeje del trayecto, medido en radios de la primera zona de Fresnel |
| `h_obst_dom_m` | Altura del obstáculo dominante sobre la línea de vista |
| `pos_obst_dom` | Posición de ese obstáculo (0 = en el gateway, 1 = en el nodo) |
| `n_obstrucciones` | Cuántos tramos del perfil cortan la línea de vista |
| `frac_obstruida` | Fracción del trayecto bajo la línea de vista |
| `rugosidad_m` | Desviación del perfil respecto a la recta entre sus extremos |
| `angulo_hzn_gw` | Pendiente del horizonte vista desde la antena del gateway (la de Bullington) |
| `angulo_hzn_nodo` | Lo mismo desde la antena del nodo |

Los 3 primeros son los "baratos": no necesitan extraer el perfil. Ningún descriptor usa coordenadas ni cotas absolutas, para que el modelo no dependa del lugar. Los dos ángulos de horizonte se agregaron a una primera versión con 10 descriptores para bajar el error con la etiqueta ITM.

### Fase 3. Modelado (secciones 3.1 a 3.4)

| Sección | Qué hace | Dónde está el código | Qué produce |
|---|---|---|---|
| 3.1 Criterio | Umbral de aceptación: RMSE ≤ 3 dB y mejor que log-distancia | Cuaderno (`UMBRAL_RMSE_DB`) | — |
| 3.2 Búsqueda de hiperparámetros | Matriz completa con el modelo físico base como etiqueta: **2 juegos de descriptores** (12 o 3) × **6 familias**. Cada configuración se evalúa con validación cruzada por cuadrantes (entrenar con 3, validar con 1, cuatro veces). La mejor de cada familia se reentrena con todos los datos y se guarda | Familias y espacios: `modelos.py` (`FAMILIAS`). Validación: `validacion.py` (`cv_cuadrantes`, `busqueda_aleatoria`) | `modelos/*.joblib`, `fase3_resumen.csv`, `fase3_busqueda.csv`, figura 14 |
| 3.3 Costo por par | Mide en un núcleo cuánto tarda cada modelo (perfil + descriptores + predicción) frente al modelo físico, sobre 1000 enlaces, y elige el **sustituto: el más rápido con RMSE ≤ 3 dB** | Cuaderno (`cronometrar`), `modelos.elegir_sustituto` | `fase3_tiempos.csv` |
| 3.4 Discusión | Interpretación | Texto | — |

**Las 6 familias** (`lora_sustituto/modelos.py`):

| Familia | Cómo se busca | Detalle |
|---|---|---|
| Log-distancia | Sin hiperparámetros | `LogDist`: y = a + b·log10(d), la línea base |
| Ridge polinómica | 8 configuraciones al azar | Grado 1–3 y regularización α |
| k-NN | Rejilla k ∈ {5, 10, 20, 40} | Con escalado; es la línea base del artículo |
| Random Forest | Rejilla de 4 configuraciones | 150 árboles; hoja mínima 5 o 20; 50 o 100 % de las variables |
| HGB (Gradient Boosting) | 12 configuraciones al azar | Parada temprana con el 10 % interno del entrenamiento |
| Red neuronal | 10 configuraciones al azar | `MLPTorch`: perceptrón en PyTorch, en GPU si hay CUDA |

**Importante:** todo escalado vive **dentro** del modelo y se ajusta solo con los datos de entrenamiento de cada pliegue, así que nunca ve el cuadrante de validación (no hay fuga de información). Los modelos de más de 50 MB no se guardan; por eso falta el Random Forest de 12 descriptores.

**Resultados (modelo físico base, 12 descriptores, tiempos en un núcleo de CPU):**

| Modelo | RMSE (dB) | MAE (dB) | µs por par |
|---|---|---|---|
| Log-distancia | 20,19 | 16,33 | 0,04 |
| k-NN | 5,35 | 3,90 | 188 |
| Random Forest | 2,99 | 1,93 | 124 |
| HGB | 2,72 | 1,73 | 142 |
| **Red neuronal (sustituto)** | **2,77** | **1,80** | **105** |
| Modelo físico base (ITM) | 0 | 0 | 434 |

- **Con 3 descriptores:** todos quedan alrededor de 20 dB. Sin el perfil del terreno no hay modelo útil.
- **Frente a la versión de 10 descriptores:** los dos ángulos de horizonte bajaron el HGB de 3,18 a 2,72 dB y la red neuronal de 3,61 a 2,77 dB.
- **Por qué la red neuronal:** es la más rápida de las que cumplen 3 dB. Empata con el HGB en error (0,05 dB) y predice más rápido: unos 16 frente a 53 µs por par en un núcleo, y 1 µs en GPU. En los dos casos manda el costo del perfil (89 µs).

### Fase 4. Evaluación (secciones 4.1 a 4.5)

Todo se mide en **Los Santos norte**, que el modelo nunca vio.

| Sección | Qué hace | Dónde está el código | Qué produce |
|---|---|---|---|
| (inicio) Prueba externa | Carga todos los modelos guardados y los evalúa en los 200 000 pares de Los Santos | Cuaderno + `validacion.metricas` | `fase4_prueba_externa.csv` (sustituto: **3,01 dB**) |
| 4.1 Error por distancia | RMSE por tramo de distancia | Cuaderno | Figura 15 |
| 4.2 SHAP | Contribución de cada descriptor, separada en LoS y NLoS, para comprobar que el modelo aprendió física y no atajos | Cuaderno (`shap.PermutationExplainer`, sirve para la red neuronal) | Figura 16 |
| 4.3 Robustez | Recalcula los descriptores y las etiquetas con un MDE degradado (30 m, ruido de 1, 3 y 5 m) | Cuaderno (`recalcular`) + `terreno.degradar_mde` | `fase4_robustez.csv`: con 30 m, el error sube a 5,3 dB, y también para el propio ITM |
| 4.4 Residuos | Semivariograma de los residuos: ¿el error depende del lugar? | Cuaderno | Figura 17 |

### Fase 5. Despliegue: cuántos gateways (secciones 5.1 a 5.5)

| Sección | Qué hace | Dónde está el código | Qué produce |
|---|---|---|---|
| 5.1 Presupuesto y tablas de cobertura | Define **625 candidatas** (una cada 400 m) y **2500 nodos** (uno cada 200 m) en el recuadro de 10 × 10 km. Calcula la pérdida de cada par candidata–nodo (hasta 7 km) con el modelo físico base y los sustitutos, y la convierte en una **tabla de sí/no**: cubierto si la pérdida ≤ 149 dB (SF12, margen de 5 dB, antena de 4 m) | `construir_matrices` (cuaderno), `cobertura.py` (`reticula`, `pares_matriz`, `matriz`, `Presupuesto`) | `fase5_matrices.csv`: modelo físico 105 s, sustituto 41 s; coinciden en el 97,3 % |
| 5.2 GA y verificación | Algoritmo genético que elige N gateways (N = 1 a 10, 10 semillas) usando la tabla del sustituto. Luego **verifica** cada solución con la tabla del modelo físico base. Criterio: la cobertura verificada no cae más de 2 pp bajo la predicha. También corre el GA directamente sobre la tabla del modelo físico (la "cota") | `evolutivo.py` (`genetico`, `refinar`, `vecinos_geograficos`) | `fase5_verificacion_fisica.csv` |
| 5.3 Líneas base | Compara con retícula regular, k-means de los nodos (Correia et al.), cumbres y método voraz | `evolutivo.py` (`reticula_regular`, `kmeans_nodos`, `cumbres`, `voraz`) | `fase5_cobertura_llano_grande.csv`, figuras 18–19 |
| 5.4 Los Santos | Repite todo en la zona externa | Cuaderno | `fase5_cobertura_los_santos.csv` |

**Cómo funciona el GA** (`evolutivo.genetico`):

- **Genoma:** N índices distintos de candidatas.
- **Aptitud:** fracción de nodos cubiertos por al menos una (unión de filas de la tabla).
- **Selección:** torneo de 3, con elitismo de 2.
- **Cruce:** se toman N índices al azar de la unión de los dos padres.
- **Mutación:** con probabilidad 0,2 por gen, cambia a un vecino geográfico (70 %) o a una candidata al azar.
- **Parámetros:** 60 individuos, 150 generaciones.
- **Final:** una búsqueda local (`refinar`) que prueba mover cada gateway a sus 8 vecinos.

**Resultados:**

| Sustituto | Caída media (pp) | Caída máxima (pp) | ¿Cumple ≤ 2 pp? |
|---|---|---|---|
| **Red neuronal, 12 descriptores** | **−0,24** | 0,88 | **Sí** |
| HGB, 3 descriptores | −3,0 | 14,9 | No |

**Cobertura verificada con el modelo físico base, con el GA y el sustituto:**

| N | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Cobertura (%) | 44,7 | 64,4 | 74,9 | 80,9 | 84,8 | 87,2 | 89,7 | 91,9 | 92,9 | 94,0 |

- Con **4 gateways** se supera el 80 % y con **8** el 90 %.
- Queda en promedio a 0,8 pp del GA sobre el modelo físico.
- Con 4 gateways supera a k-means y a la retícula, que dan 57,8 %.

### Fase 6. Monitoreo (secciones 6.1 a 6.3)

| Sección | Qué hace | Dónde está el código | Qué produce |
|---|---|---|---|
| (inicio) Reglas de configuración | Marca lo que el detector no puede ver: frecuencia, altura del nodo, altura del gateway fuera de 4–30 m, MDE más grueso o distancias de más de 7 km | Cuaderno (`revisar_configuracion`) | — |
| 6.1 Detector fuera de distribución | Distancia de Mahalanobis a los datos de entrenamiento más un control de rango [p0,5, p99,5] por descriptor. Se prueba con versiones alteradas de Los Santos | `monitoreo.py` (`DetectorOOD`) | `fase6_deteccion.csv`: con antenas de 45 m marca el 100 % |
| 6.2 Auditoría | Toma 2000 pares, los recalcula con el modelo físico base y comprueba si el RMSE sigue ≤ 3 dB | `monitoreo.py` (`auditar`) | `fase6_auditorias.csv`: detecta el MDE de 30 m, el ruido y que Los Santos norte necesita reentrenar (3,06 dB) |

### Cierre (al final del cuaderno)

Cumplimiento de cada objetivo de la propuesta, trabajo pendiente, tiempos y declaración de uso de IA.

---

## 4. El paquete `lora_sustituto/`: qué archivo usa el proyecto de ML

| Archivo | Qué contiene | Lo usa la fase |
|---|---|---|
| `config.py` | Rutas, semilla (42), zonas, alturas, presupuesto de enlace (Tabla III), sensibilidades por SF y nombres de los descriptores. **La única fuente de constantes** | Todas |
| `terreno.py` | `cargar_zona` (MDE, pendiente, TPI, cuadrantes), `perfiles` (extrae el perfil con interpolación bilineal), `degradar_mde` | 3–6 |
| `muestreo.py` | `muestrear_pares` (sorteo estratificado), `pares_desde_celdas` (reconstruye los pares desde los `.npz`) | 2.6, 3, 4, 6 |
| `bullington.py` | `simular` (Bullington + descriptores), `simular_pares` (por lotes), `simular_pares_paralelo` (`PROCESOS` procesos), `construir_X` (matriz de descriptores) | 2.10–6 |
| `itm.py` | `itm_p2p` (ITM de un enlace con itmlogic), `simular_pares_itm` (en paralelo), `etiqueta_mixta` (ITM desde 1 km, Bullington por debajo) | 2.10, 3.3, 4.3, 5 |
| `itm_compatible.py` | Corrección de itmlogic 1.2, verificada contra SPLAT! 1.4.2 (diferencia máxima 0,002 dB en 2000 enlaces; ver `verificacion/FASE3.md`) | Dentro de `itm.py` |
| `etiquetas.py` | `sorteo_estratificado` (100 000 pares), `etiquetar_mixta`, `guardar` (con SHA-256) | 2.10 |
| `modelos.py` | Las 6 familias y sus espacios de búsqueda (`FAMILIAS`), `LogDist`, `MLPTorch` | 3 |
| `validacion.py` | `rmse`, `mae`, `metricas`, `cv_cuadrantes`, `busqueda_aleatoria` | 3, 4 |
| `cobertura.py` (parte superior) | `Presupuesto`, `reticula`, `pares_matriz`, `matriz`, `cercanos`, `cobertura_matriz` | 5 |
| `evolutivo.py` | GA para N gateways y líneas base | 5 |
| `monitoreo.py` | `DetectorOOD`, `auditar` | 6 |
| `estilo.py` | Colores y estilo de las figuras | 3–6 |

Los demás archivos (`zona.py`, `ubicacion.py`, `exhaustiva.py`, `experimento.py`, `figuras.py` y la clase `Evaluador` de `cobertura.py`) son del cuaderno de investigación.

**Una aclaración por si te preguntan:** las funciones de la fase 2 (`simular`, `J`, `muestrear_pares`) viven solo en `bullington.py` y `muestreo.py`; el cuaderno las importa. Así la fase 2, las fases 3 a 6 y la investigación usan el mismo código.

---

## 5. Archivos que produce

| Archivo | Contenido |
|---|---|
| `datos/procesados/mde_llano_grande.tif`, `mde_los_santos.tif` | MDE de 10 m |
| `datos/procesados/pares_llano_grande.npz`, `pares_los_santos.npz` | Todos los pares con etiqueta Bullington |
| `datos/procesados/pares_modelado_llano_grande.npz` | Los 100 000 pares de modelado con el modelo físico base |
| `datos/procesados/pares_los_santos_itm.npz` | Los Santos con el modelo físico base |
| `datos/procesados/*.json` | Metadatos y huella SHA-256 de cada conjunto |
| `modelos/{etiqueta}_{n descriptores}_{familia}.joblib` | Modelo entrenado, columnas, hiperparámetros y resultado de validación cruzada |
| `resultados/crisp/fase3_*.csv` | Búsqueda, resumen y tiempos |
| `resultados/crisp/fase4_*.csv` | Prueba externa y robustez |
| `resultados/crisp/fase5_*.csv` | Tablas de cobertura, verificación y cobertura por N |
| `resultados/crisp/fase6_*.csv` | Detección y auditorías |
| `resultados/crisp/fig_*.png` | Figuras guardadas |

---

## 6. Preguntas probables y dónde está la respuesta

| Pregunta | Respuesta corta | Dónde |
|---|---|---|
| ¿Cómo evitan la fuga de información espacial? | Validación por cuadrantes: el gateway y el nodo siempre están en el mismo cuadrante, y todo escalado se ajusta dentro del pliegue | 2.5, 2.6, `validacion.cv_cuadrantes`, `modelos.py` |
| ¿De dónde salen las etiquetas? | De un simulador: ITM desde 1 km (itmlogic corregido y verificado contra SPLAT!) y Bullington por debajo | 2.7, 2.10, `itm.py`, `etiquetas.py` |
| ¿Por qué 100 000 pares? | Por presupuesto de cómputo; la curva de aprendizaje muestra que pasar de 40 000 al máximo mejora solo 0,025 dB | 2.9 y `verificacion/11_validacion_fase3/` |
| ¿Por qué la red neuronal? | Es la más rápida de las que cumplen 3 dB (105 µs por par frente a 142 del HGB). En error empata con el HGB (2,77 frente a 2,72 dB) | 3.2, `fase3_resumen.csv` |
| ¿Cumple el criterio de 3 dB? | Sí: 2,77 dB por cuadrantes. Con 10 descriptores ningún modelo cumplía (el mejor, 3,18). Supera por mucho a log-distancia (20,2) | 3.4 |
| ¿Generaliza? | Casi: 3,01 dB en Los Santos, que nunca vio (0,24 dB más que por cuadrantes), justo sobre el umbral | 4, `fase4_prueba_externa.csv` |
| ¿Aprendió física o atajos? | SHAP: lo que más pesa, con y sin línea de vista, es la distancia, el despeje de Fresnel y los dos ángulos de horizonte; la altura de antena casi no aporta. Son variables físicas de obstrucción, no atajos | 4.2 |
| ¿Cómo se valida el resultado de negocio? | Cada solución del GA se verifica con la tabla del modelo físico base: la caída media es −0,24 pp (criterio ≤ 2 pp) | 5.2, `fase5_verificacion_fisica.csv` |
| ¿Cuánto más rápido es? | 4,1 veces por enlace (105 µs frente a 434 µs); la tabla de cobertura tarda 41 s frente a 105 s | 3.3, 5.1 |
| ¿Por qué calcular la tabla completa del modelo físico si el sustituto es para ahorrar? | Para **validar**: en uso real solo se calcula la tabla del sustituto y se verifican con el modelo físico las N ubicaciones elegidas | 5.1 |
| ¿Qué pasa si cambian el MDE o la antena? | El detector OOD y la auditoría por re-simulación lo detectan | 6 |
| ¿Hay mediciones reales? | No. Todo se valida contra el simulador; queda como trabajo futuro | Cierre |

---

## 7. Reproducibilidad

- **Semilla única:** 42 (`config.SEMILLA`) en todo el flujo.
- **Huellas SHA-256:** cada conjunto se guarda con la suya en su `.json`. El cuaderno comprueba que los pares, las etiquetas y los 10 descriptores originales coinciden con el conjunto del artículo (`42e936d0…`).
- **Versiones fijadas:** en `requirements.txt`.
