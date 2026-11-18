# Plan de redacción del artículo (`articulo/main.tex`) con los resultados finales

## Contexto

El artículo de CI-0134 tiene secciones pendientes y cifras de una medición preliminar hecha en otro equipo. Los dos cuadernos ya corrieron completos, el 16 de noviembre de 2026, en un i7-13700H.

Este plan reúne, sección por sección, **qué falta**, **qué cifra cambia** y **de qué archivo sale**, para que el equipo redacte con los datos finales.

**Al aprobarlo:**

1. Guardo este plan como `articulo/PLAN_REDACCION.md`.
2. Copio a `articulo/images/` las figuras que faltan: `sensibilidad_mseg.png` y, si se usa, `mapa_cobertura_los_santos.png`. `mapa_cobertura.png` ya la actualizó el cuaderno.
3. No toco `main.tex`: lo redactan ustedes.

**Fuentes de datos:**

- `resultados/crisp/fase3_resumen.csv`, `fase3_tiempos.csv` y `fase4_prueba_externa.csv`;
- `resultados/investigacion/tabla6_modelos_sustitutos.csv`, `fase56_llano_grande_resumen.csv` y `_veredicto.csv`, `fase56_los_santos_*.csv` y `producto_ubicaciones.csv`;
- `verificacion/FASE3.md`.

---

## 1. Pendientes marcados con `\pendiente{}` (9)

| # | Dónde | Qué poner | Fuente |
|---|---|---|---|
| 1 | Resumen | Error del sustituto y resultado de la optimización (ver §3) | Tabla VI y `fase56_llano_grande_veredicto.csv` |
| 2 | Tabla I, nota a | «\pendiente{Remover}»: decidir si se quita la nota «Entorno urbano, con variables derivadas de LiDAR» o solo la marca | Decisión del equipo |
| 3 | Área de estudio | Coordenadas del Living Lab. **Siguen sin confirmarse**; los cuadernos usan el centro del recuadro: (508 882, 1 098 446) CRTM05 ≈ 9,93° N, 83,92° O. Si no llegan, dejar explícito que Ω es provisional y quitar la marca. | `lora_sustituto/config.py` (`LIVING_LAB`) |
| 4 | Fase 3 | Verificación con SPLAT! (ver §4.1) | `verificacion/FASE3.md` |
| 5 | Fase 3 | Justificar los 100 000 pares (ver §4.2) | `FASE3.md`, sección «Justificación» |
| 6 | Resultados: Tabla VI | Llenar la tabla (ver §5.3) | `tabla6_modelos_sustitutos.csv` |
| 7 | Resultados: Optimización | Tabla, mapa y sensibilidad (ver §5.4) | `fase56_*` y las figuras |
| 8 | Discusión | Error del sustituto y brecha de la optimización (ver §6) | — |
| 9 | Preámbulo | Al terminar: `\renewcommand{\pendiente}[1]{}` o borrar las marcas | — |

## 2. Cifras desactualizadas (de la medición preliminar en otro equipo)

**Usar las del cuaderno final en todo el texto,** para que coincidan con la Tabla VI. Recomiendo nombrar el equipo una vez: «un i7-13700H de 20 hilos».

| Texto actual | Dónde | Valor final |
|---|---|---|
| ITM 0,74 ms por enlace, «unas 6 veces» más que Bullington | Resumen, Costo del modelo físico, Discusión y Tabla VI (fila ITM) | **0,46 ms** (460 µs) por enlace en un núcleo; Bullington (perfil + descriptores) **84 µs**: **5,5 veces** |
| Bullington: 123 µs por par en lotes, 795 244 pares | Costo del modelo físico | 795 244 pares en 69,2 s: **87 µs por par** |
| 60 541 enlaces ITM en 5,8 s con 12 procesos | Costo del modelo físico | **14 s con 6 procesos** (y los 125 000 de Los Santos en 16 s) |
| «12 núcleos lógicos» | Costo del modelo físico | i7-13700H, 20 hilos, 16 GB |
| ITM − Bullington: mediana **13,3** dB | Conjunto de datos sintético | **13,2 dB** |
| Escalón «126,9 dB (0,9–1 km) → 140,2 dB (1–1,1 km)» | Conjunto de datos sintético | No sale de los cuadernos finales. **Verificar** con los datos o cambiarlo por los tramos de la Tabla V: 123,1 dB (0,5–1 km) → 147,3 dB (1–2 km). |
| «el sustituto solo reducirá el costo si… lo que se mide en la Fase 4» | Costo del modelo físico | Ya está medido: el sustituto tarda **105 µs**, 4,4 veces menos que ITM. Remitir a la Tabla VI. |
| «Con el ITM la diferencia medida es de unas 6 veces… se debe medir antes de afirmarlo» | Discusión | 5,5 veces; el sustituto ahorra 4,4 veces por enlace y de 7 a 10 veces de CPU en la búsqueda completa (§5.4) |
| Título «Resultados preliminares» | §V | «Resultados» |

**Coinciden con lo final (no tocar):** las cifras del MDE, la Tabla V de etiquetas, 19,8 % con línea de vista, mediana 138,5 dB (p5 78,5, p95 179,4), aviso 3 en el 92,6 %, la línea base 15,8 ± 1,1 dB y el GB con Bullington de 2,41 ± 0,17 dB.

## 3. Resumen: lo que falta (sustituye el `\pendiente`)

Datos para redactar:

- **Sustituto:** Gradient Boosting, **RMSE 3,18 ± 0,41 dB** y MAE 2,01 dB por cuadrantes, frente a 20,2 dB de log-distancia. Tarda 105 µs por enlace frente a 460 µs de ITM.
- **Ω de Llano Grande, 6 escenarios** (SF7 y SF12 × Mseg de 0, 5 y 10 dB, 10 semillas):
  - el GA y el PSO con el sustituto superan a la selección manual por **1,8 a 8,4 pp** de cobertura confirmada con ITM;
  - quedan entre **−2,0 y +3,5 pp** de la malla exhaustiva de 100 m;
  - usan el **10 a 14 % de su CPU**.
- **Ejemplo SF12, Mseg = 5 dB:** GA 78,9 % frente a 71,6 % de la selección manual y 76,9 % de la malla.

## 4. Metodología: lo que falta o hay que precisar

### 4.1 Fase 3: verificación con SPLAT!

- `itmlogic` 1.2 tiene un error de índice en `qlrpfl`: usa la penúltima elevación en vez del extremo receptor. Además promedia el perfil distinto que SPLAT!.
- Un adaptador corrige ambas cosas.
- Contra la rutina `point_to_point_ITM` de SPLAT! 1.4.2 compilada, con los mismos perfiles, en **2000 enlaces** (200 por tramo × aviso):
  - diferencia máxima **0,00221 dB** y MAE 0,000174 dB;
  - avisos idénticos en 2000 de 2000.
- Sin la corrección, la diferencia máxima era de 2,39 dB.
- Cambiar la frase «itmlogic, que implementa el mismo algoritmo que SPLAT!» por una que mencione el adaptador.

### 4.2 Fase 3: tamaño del conjunto

- No hay un umbral universal en la literatura; Bitterling et al. respaldan medir cómo depende el error del tamaño, no un número.
- Presentarlo como presupuesto de simulación, respaldado por una curva propia: HGB fijo, cuatro cuadrantes y tres semillas.

| Pares de entrenamiento | 2000 | 5000 | 10 000 | 20 000 | 40 000 | máx. (≈75 000) |
|---|---|---|---|---|---|---|
| RMSE (dB) | 3,78 | 3,56 | 3,40 | 3,31 | 3,25 | 3,23 |

- La última ampliación mejora solo 0,025 dB, por debajo del criterio de 0,1 dB fijado antes de correrla.

### 4.3 Fase 4: búsqueda de hiperparámetros (no está descrita)

Agregar una o dos frases:

- **Gradient Boosting:** `HistGradientBoostingRegressor` de scikit-learn, búsqueda aleatoria de 12 configuraciones.
- **Random Forest:** rejilla de 150 árboles, hoja mínima {5, 20} y 50 o 100 % de las variables.
- **k-NN:** k ∈ {5, 10, 20, 40}, con escalado.
- Toda la selección se hace con la validación por cuadrantes y el mejor se reentrena con los 100 000 pares.

**Configuración elegida del GB:**

- tasa de aprendizaje 0,031;
- 213 hojas máximas;
- 19 muestras por hoja;
- 56 % de las variables por división;
- hasta 1500 iteraciones.

**Del RF:** hoja 5 y 50 %. **Del k-NN:** k = 10.

### 4.4 Fase 5: parámetros del GA y del PSO (no están)

- **GA:**
  - 40 individuos y 50 generaciones;
  - torneo de 3;
  - elitismo de 2;
  - mutación gaussiana con probabilidad 0,3 y paso de 15 % a 1 % del lado de Ω.
- **PSO:** 30 partículas, 50 iteraciones, w = 0,72 y c₁ = c₂ = 1,49 (constricción de Clerc y Kennedy).
- Las dos buscan en las **202 500 celdas de 10 m**.
- Cada escenario se corre con **10 semillas**, y la solución de **cada corrida** se confirma con ITM.
- Fuente: `lora_sustituto/ubicacion.py`.

### 4.5 Fase 6: candidatas manuales (precisar)

- Son cuatro candidatas distintas:
  - el punto más alto de Ω;
  - el centro, que hoy coincide con el Living Lab provisional;
  - dos cumbres visibles: máximos locales en 500 m con más dispositivos en línea de vista, separados al menos 1 km.
- Se evalúan con ITM y se queda la mejor.
- Aclarar que **Δ puede ser negativo**: la malla es de 100 m y las metaheurísticas buscan a 10 m.

### 4.6 (Opcional) Zona fuera del campo de entrenamiento

La metodología no menciona Los Santos norte. Si se incluye su resultado (§5.5), agregar una frase:

- es una segunda Ω de 4,5 km a unos 22 km, en otra cordillera, centrada en (505 750, 1 076 550) CRTM05;
- se usa el mismo sustituto, sin reentrenar.

## 5. Resultados: lo que falta

### 5.1 Costo del modelo físico

Reescribir con los valores de §2.

### 5.2 Conjunto de datos sintético

Ajustar el 13,3 y el escalón (§2). El resto coincide.

### 5.3 Modelo sustituto: texto y Tabla VI

**Tabla VI** (fuente: `tabla6_modelos_sustitutos.csv`). Sugiero agregar la columna «± entre cuadrantes».

| Modelo | RMSE (dB) | ± cuadrantes | MAE (dB) | Tiempo/par |
|---|---|---|---|---|
| Log-distancia | 20,19 | 1,70 | 16,33 | 0,12 µs |
| k-NN (línea base) | 5,68 | 0,14 | 4,08 | 141 µs |
| Random Forest | 3,22 | 0,40 | 2,05 | 113 µs |
| Gradient Boosting | **3,18** | 0,41 | **2,01** | 105 µs |
| Modelo físico (ITM) | 0 | — | 0 | **460 µs** |

**Datos para el párrafo:**

- **GB es el mejor,** empatado con RF; el RF pesa 69 MB.
- **El error se concentra en los enlaces ITM:** 3,94 dB en los de 1 km o más y 1,31 dB en los de Bullington.
- **El aviso 3 no lo explica:** 3,93 dB con aviso y 4,17 dB sin él.
- **Peor cuadrante:** 3,71 dB. **Sesgo:** −0,02 dB.
- **El tiempo por par** del sustituto (105 µs) se va casi todo en extraer el perfil y calcular los descriptores (84 µs). Por eso el ahorro tiene techo: 4,4 veces frente a ITM.
- **Sin el perfil no hay modelo útil:** con solo distancia, desnivel y altura, todos quedan en unos 20 dB, igual que log-distancia.
- **(Opcional) Prueba externa en Los Santos norte:** el GB da 3,54 dB.
- **(Opcional) Por distancia:** menos de 2,2 dB bajo 1 km, 3,7 dB entre 1 y 2 km y 5,1 dB entre 5 y 7 km.

### 5.4 Optimización: tabla, mapa y sensibilidad

**Tabla nueva** (Ω de Llano Grande, Mseg = 5 dB; fuente: `fase56_llano_grande_resumen.csv`). El GA y el PSO dan la media de 10 semillas ± desviación.

| SF | Método | C(g*) ITM (%) | C predicha (%) | Mmín (dB) | Δ (pp) | CPU 1 núcleo (s) | Pared (s) |
|---|---|---|---|---|---|---|---|
| 7 | Selección manual | 51,5 | — | −42,8 | 8,95 | 0,6 | 0,6 |
| 7 | Malla ITM (100 m) | 60,5 | — | −39,9 | 0 | 302 | 73 |
| 7 | GA + sustituto | 57,6 ± 2,4 | 58,3 | −44,6 | 2,93 | 34 | 28 |
| 7 | PSO + sustituto | 59,0 ± 1,9 | 59,9 | −42,4 | 1,51 | 40 | 33 |
| 12 | Selección manual | 71,6 | — | −29,8 | 5,25 | 0,6 | 0,6 |
| 12 | Malla ITM (100 m) | 76,9 | — | −26,9 | 0 | 302 | 73 |
| 12 | GA + sustituto | 78,9 ± 1,2 | 77,2 | −26,9 | −2,01 | 33 | 30 |
| 12 | PSO + sustituto | 78,0 ± 2,3 | 77,2 | −27,0 | −1,14 | 41 | 37 |

**Fila opcional, «Malla con el sustituto»:** elige la misma celda que la malla ITM, con 69 s de CPU y 26 s de pared.

**Figuras:**

- **Mapa de cobertura** (`images/mapa_cobertura.png`, ya actualizado):
  - dos paneles, SF7 y SF12, así que va en `figure*`;
  - muestra Ω, los 324 sensores cubiertos o no, las candidatas manuales y la ubicación de cada método.
  - Pie: «…cobertura ITM con la ubicación del GA: 60,2 % (SF7) y 79,6 % (SF12)».
- **Sensibilidad a Mseg** (`images/sensibilidad_mseg.png`, se copia).

**Datos de sensibilidad** (fuente: `fase56_llano_grande_veredicto.csv`):

| SF | Mseg (dB) | Mejor metaheurística | Manual | Malla ITM |
|---|---|---|---|---|
| 7 | 0 | 67,3 (PSO) | 59,3 | 68,2 |
| 7 | 5 | 59,0 (PSO) | 51,5 | 60,5 |
| 7 | 10 | 52,6 (PSO) | 45,1 | 54,3 |
| 12 | 0 | 81,1 (GA) | 79,3 | 84,6 |
| 12 | 5 | 78,9 (GA) | 71,6 | 76,9 |
| 12 | 10 | 72,0 (PSO) | 63,6 | 72,2 |

**Datos para el párrafo:**

- La metaheurística le gana a la selección manual en los 6 escenarios.
- Cada 5 dB de margen cuestan de 5 a 8 pp.
- Pasar de SF7 a SF12 suma de 16 a 18 pp.
- **El peor caso es SF12 con Mseg = 0:** Δ = 3,5 pp, porque el umbral (154 dB) cae en enlaces largos, donde el sustituto erra más.
- **Costo:** de 290 000 a 410 000 predicciones por corrida, el 0,4–0,6 % de los 65,6 millones de enlaces de la fuerza bruta. La fuerza bruta costaría **8,4 h de CPU con ITM** y 1,9 h con el sustituto.
- **Ubicación del GA (SF12, Mseg = 5):**
  - (509 077, 1 098 961) CRTM05 = 9,93866° N, 83,91722° O, a 2293 m de cota;
  - a 22 m de la celda de la malla, con 79,6 % de cobertura;
  - 4 m de antena bastan: subirla hasta 30 m no mejora en esa celda.

### 5.5 (Opcional) Ω fuera del campo de entrenamiento

Fuente: `fase56_los_santos_veredicto.csv`; figura `mapa_cobertura_los_santos.png`.

| SF | Mejor metaheurística | Manual | Malla ITM |
|---|---|---|---|
| 7 | 40,1 (GA) | 41,7 | 37,7 |
| 12 | 58,1 (PSO) | 58,3 | 60,2 |

Aquí empata con la selección manual: −1,5 y −0,2 pp.

## 6. Discusión: completar

1. **Respuesta a la pregunta de investigación.** En Llano Grande, sí: en los 6 escenarios supera a la selección manual con el 10–14 % del cómputo de la malla. Fuera del campo de entrenamiento empata.
2. **El costo:** el ahorro por enlace es moderado (4,4 veces), pero la búsqueda evalúa menos del 1 % de los enlaces de la fuerza bruta. Actualizar el párrafo de las «6 veces».
3. **Error del sustituto:** 3,18 dB, concentrado en enlaces ITM largos y sin línea de vista. Aun así predice bien la cobertura de sus soluciones: de −1,6 a +2,2 pp frente a ITM.
4. **Δ negativo:** la malla de 100 m no es el óptimo. La cobertura cambia varios puntos en decenas de metros.
5. **Limitaciones:**
   - sin mediciones de campo;
   - aviso 3 en el 93 % de los enlaces;
   - Living Lab provisional;
   - un solo gateway;
   - malla regular de dispositivos;
   - una sola zona externa.
6. **Trabajo futuro:**
   - mediciones de RSSI en el Living Lab;
   - capa de uso del suelo;
   - descriptores propios del ITM (horizontes, Δh);
   - ITM compilado;
   - varios gateways (el cuaderno CRISP, fase 5, ya lo explora).

## 7. Lo que falta por completo

- **Sección «Conclusiones»** antes de Agradecimientos. IEEE la espera: de 3 a 5 frases que respondan la pregunta con las cifras de §3.
- **Citas que faltan en `References.bib`:**
  - GA: Holland 1975 o Goldberg 1989;
  - PSO: Kennedy y Eberhart 1995, y Clerc y Kennedy 2002 para w y c;
  - Gradient Boosting: Friedman 2001;
  - Random Forest: Breiman 2001;
  - scikit-learn: Pedregosa et al. 2011.

  Hoy el Marco teórico de metaheurísticas y la Fase 4 no citan nada.
- **Agradecimientos:** corregir «posteriorimente debidamenre».

## Verificación

- Compilar con LaTeX Workshop (`Ctrl+Alt+B`) y confirmar que no quedan `[Pendiente:` en el PDF, con una búsqueda en el PDF o en el `.tex`.
- Confirmar que las figuras nuevas existen en `articulo/images/` y que `\ref` no da «??».
