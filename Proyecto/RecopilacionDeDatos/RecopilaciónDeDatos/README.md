# Recopilación de datos: Llano Grande y Los Santos norte

**Actualización de la fase 3 (29 de octubre):** para continuar el modelado usar
`10_etiquetas_itm_v2/datos/pares_itm_llano_grande.npz`, verificado frente al núcleo
ITM de SPLAT!. `07_conjuntos/` contiene las etiquetas preliminares Bullington y
`10_etiquetas_itm/` conserva la primera versión mixta. Resultados, límites y comandos
con `uv` en [FASE3.md](../FASE3.md).

Todo lo que produce el cuaderno `RecopilacionDatos_LlanoGrande.ipynb`, ordenado por etapa. Esta carpeta se genera completa con:

```bash
.venv/bin/python RecopilaciónDeDatos/generar_datos.py
```

Última ejecución: 2026-10-28 16:20 (6.2 min). Semilla 42. Con la misma semilla, dos ejecuciones dan las mismas huellas SHA-256 (`07_conjuntos/datos/pares_*.json`). No coinciden con las del cuaderno porque aquí las alturas de antena son las del artículo: gateway en {4, 6, 12, 18, 24, 30} m y nodo a 1 m.

Cada etapa tiene `figuras/` (PNG a 200 ppp), `tablas/` (CSV en UTF-8) y `datos/` (GeoTIFF en EPSG:8908 que se abren en QGIS, GeoPackage, NPZ de NumPy y CSV).

## Cómo cargar los conjuntos para el modelado

```python
import numpy as np, pandas as pd
d = np.load("RecopilaciónDeDatos/07_conjuntos/datos/pares_llano_grande.npz")
X, y, pliegue = d["X"], d["y"], d["pliegue"]          # pliegue 0..3 = cuadrante; -1 = zona externa
tabla = pd.read_csv("RecopilaciónDeDatos/07_conjuntos/datos/pares_llano_grande_completo.csv.gz")
```

## Contenido

### 00_entorno

Versiones de software y parámetros con los que se generó todo.

| Archivo | Tamaño | Contenido |
|---|---|---|
| [00_entorno/tablas/versiones.csv](00_entorno/tablas/versiones.csv) | 0.2 kB | Versión de Python y de cada biblioteca usada. |
| [00_entorno/parametros.json](00_entorno/parametros.json) | 1.7 kB | Todos los parámetros de la ejecución: zonas, limpieza, MDE, muestreo y simulador. |

### 01_curvas_nivel

Validación y limpieza de las curvas de nivel IGN 1:5000 (sección 2.2).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [01_curvas_nivel/tablas/validacion_curvas.csv](01_curvas_nivel/tablas/validacion_curvas.csv) | 0.6 kB | Resultado de la validación y la limpieza de las curvas de cada zona. |
| [01_curvas_nivel/datos/curvas_limpias_llano_grande.gpkg](01_curvas_nivel/datos/curvas_limpias_llano_grande.gpkg) | 12.8 MB | Curvas de nivel de Llano Grande tras limpiar y recortar al recuadro + 400 m (abrir en QGIS). |
| [01_curvas_nivel/datos/curvas_limpias_los_santos.gpkg](01_curvas_nivel/datos/curvas_limpias_los_santos.gpkg) | 11.2 MB | Curvas de nivel de Los Santos norte tras limpiar y recortar al recuadro + 400 m (abrir en QGIS). |
| [01_curvas_nivel/figuras/fig01_curvas_nivel.png](01_curvas_nivel/figuras/fig01_curvas_nivel.png) | 2.9 MB | Figura 1: curvas de nivel de las dos zonas tras la limpieza. |

### 02_mde

Construcción del modelo digital de elevación: candidatos, criterio de elección y MDE final (sección 2.3).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [02_mde/tablas/comparacion_interpoladores.csv](02_mde/tablas/comparacion_interpoladores.csv) | 0.4 kB | Indicadores de artefacto y error en curvas retenidas de los cuatro interpoladores (Llano Grande). |
| [02_mde/figuras/fig02_escalonamiento_mde.png](02_mde/figuras/fig02_escalonamiento_mde.png) | 0.2 MB | Figura 2: histograma de z mod 10 y relieve sombreado, TIN lineal frente al interpolador elegido. |
| [02_mde/datos/candidatos/llano_grande_tin_lineal.tif](02_mde/datos/candidatos/llano_grande_tin_lineal.tif) | 3.1 MB | MDE candidato «TIN lineal» de Llano Grande. |
| [02_mde/datos/candidatos/llano_grande_clough_tocher.tif](02_mde/datos/candidatos/llano_grande_clough_tocher.tif) | 3.4 MB | MDE candidato «Clough–Tocher» de Llano Grande. |
| [02_mde/datos/candidatos/llano_grande_tin_gaussiano.tif](02_mde/datos/candidatos/llano_grande_tin_gaussiano.tif) | 3.3 MB | MDE candidato «TIN + gaussiano» de Llano Grande. |
| [02_mde/datos/candidatos/llano_grande_clough_tocher_gaussiano.tif](02_mde/datos/candidatos/llano_grande_clough_tocher_gaussiano.tif) | 3.4 MB | MDE candidato «Clough–Tocher + gaussiano» de Llano Grande. |
| [02_mde/datos/mde_llano_grande.tif](02_mde/datos/mde_llano_grande.tif) | 3.4 MB | MDE final de Llano Grande (Clough–Tocher), 1000 × 1000 celdas de 10 m, EPSG:8908. |
| [02_mde/datos/mde_los_santos.tif](02_mde/datos/mde_los_santos.tif) | 3.3 MB | MDE final de Los Santos norte (Clough–Tocher), 1000 × 1000 celdas de 10 m, EPSG:8908. |
| [02_mde/tablas/mde_guardados.csv](02_mde/tablas/mde_guardados.csv) | 0.5 kB | Indicadores de artefacto del TIN lineal frente al MDE final en cada zona. |

### 03_terreno

Análisis exploratorio del terreno: variables derivadas por celda y autocorrelación espacial (sección 2.4).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [03_terreno/datos/llano_grande/pendiente_grados.tif](03_terreno/datos/llano_grande/pendiente_grados.tif) | 3.6 MB | Pendiente en grados, Llano Grande. |
| [03_terreno/datos/llano_grande/orientacion_grados.tif](03_terreno/datos/llano_grande/orientacion_grados.tif) | 3.5 MB | Orientación de la ladera (rumbo, 0 = norte, en grados), Llano Grande. |
| [03_terreno/datos/llano_grande/tpi_m.tif](03_terreno/datos/llano_grande/tpi_m.tif) | 3.7 MB | Índice de posición topográfica, entorno de 310 × 310 m, Llano Grande. |
| [03_terreno/datos/llano_grande/distancia_curva_m.tif](03_terreno/datos/llano_grande/distancia_curva_m.tif) | 0.4 MB | Distancia a la curva de nivel más cercana en m, Llano Grande. |
| [03_terreno/datos/llano_grande/relieve_sombreado.tif](03_terreno/datos/llano_grande/relieve_sombreado.tif) | 3.5 MB | Relieve sombreado (0–1), iluminación de Horn desde el NO, Llano Grande. |
| [03_terreno/datos/los_santos/pendiente_grados.tif](03_terreno/datos/los_santos/pendiente_grados.tif) | 3.6 MB | Pendiente en grados, Los Santos norte. |
| [03_terreno/datos/los_santos/orientacion_grados.tif](03_terreno/datos/los_santos/orientacion_grados.tif) | 3.6 MB | Orientación de la ladera (rumbo, 0 = norte, en grados), Los Santos norte. |
| [03_terreno/datos/los_santos/tpi_m.tif](03_terreno/datos/los_santos/tpi_m.tif) | 3.7 MB | Índice de posición topográfica, entorno de 310 × 310 m, Los Santos norte. |
| [03_terreno/datos/los_santos/distancia_curva_m.tif](03_terreno/datos/los_santos/distancia_curva_m.tif) | 0.4 MB | Distancia a la curva de nivel más cercana en m, Los Santos norte. |
| [03_terreno/datos/los_santos/relieve_sombreado.tif](03_terreno/datos/los_santos/relieve_sombreado.tif) | 3.5 MB | Relieve sombreado (0–1), iluminación de Horn desde el NO, Los Santos norte. |
| [03_terreno/tablas/resumen_terreno.csv](03_terreno/tablas/resumen_terreno.csv) | 0.7 kB | Estadísticos de elevación, pendiente, TPI y distancia a curva por zona. |
| [03_terreno/figuras/fig03_morfologia.png](03_terreno/figuras/fig03_morfologia.png) | 5.1 MB | Figura 3: mapas de elevación, pendiente, TPI y distancia a curva. |
| [03_terreno/figuras/fig04_distribuciones_terreno.png](03_terreno/figuras/fig04_distribuciones_terreno.png) | 81.7 kB | Figura 4: histogramas de las variables del terreno en las dos zonas. |
| [03_terreno/figuras/fig05_semivariograma.png](03_terreno/figuras/fig05_semivariograma.png) | 83.0 kB | Figura 5: semivariograma normalizado de tres variables (Llano Grande). |
| [03_terreno/tablas/semivariograma.csv](03_terreno/tablas/semivariograma.csv) | 1.6 kB | Semivarianza normalizada por distancia (los puntos de la figura 5). |
| [03_terreno/tablas/alcance_semivariograma.csv](03_terreno/tablas/alcance_semivariograma.csv) | 0.2 kB | Distancia a la que cada variable alcanza el 80 % y el 95 % de su varianza. |

### 04_particion

Partición de Llano Grande en cuatro cuadrantes para validación cruzada espacial (sección 2.5).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [04_particion/datos/cuadrantes_llano_grande.tif](04_particion/datos/cuadrantes_llano_grande.tif) | 7.5 kB | Pliegue de cada celda de Llano Grande: 0 = NO, 1 = NE, 2 = SO, 3 = SE. |
| [04_particion/figuras/fig06_cuadrantes.png](04_particion/figuras/fig06_cuadrantes.png) | 0.9 MB | Figura 6: los cuatro cuadrantes (pliegues) de Llano Grande. |
| [04_particion/tablas/cuadrantes.csv](04_particion/tablas/cuadrantes.csv) | 0.4 kB | Área, elevación, pendiente y TPI de cada pliegue y de la zona externa. |

### 05_muestreo

Emplazamientos candidatos (gateways) y pares gateway–nodo, con su representatividad (sección 2.6).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [05_muestreo/datos/gateways_llano_grande.csv](05_muestreo/datos/gateways_llano_grande.csv) | 0.2 MB | Emplazamientos candidatos de Llano Grande: celda, coordenadas CRTM05, terreno, estrato y pares que generó. |
| [05_muestreo/datos/gateways_los_santos.csv](05_muestreo/datos/gateways_los_santos.csv) | 70.2 kB | Emplazamientos candidatos de Los Santos norte: celda, coordenadas CRTM05, terreno, estrato y pares que generó. |
| [05_muestreo/figuras/fig07_representatividad.png](05_muestreo/figuras/fig07_representatividad.png) | 98.0 kB | Figura 7: gateways frente al terreno y distancias por grupo. |
| [05_muestreo/tablas/ks_gateways_vs_terreno.csv](05_muestreo/tablas/ks_gateways_vs_terreno.csv) | 0.1 kB | Estadístico de Kolmogórov–Smirnov de los gateways frente al terreno. |
| [05_muestreo/tablas/pares_por_grupo.csv](05_muestreo/tablas/pares_por_grupo.csv) | 0.4 kB | Gateways, pares y distancias de cada pliegue y de la zona externa. |

### 06_simulador

Simulador de propagación (espacio libre + Bullington): pruebas, rendimiento y perfiles de ejemplo (sección 2.7).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [06_simulador/tablas/pruebas_simulador.csv](06_simulador/tablas/pruebas_simulador.csv) | 0.3 kB | Pruebas del simulador contra espacio libre y J(ν) de UIT-R P.526. |
| [06_simulador/tablas/rendimiento.csv](06_simulador/tablas/rendimiento.csv) | 0.3 kB | Memoria y tiempo del etiquetado en el equipo donde se ejecutó (varía entre equipos). |
| [06_simulador/figuras/fig08_perfiles_ejemplo.png](06_simulador/figuras/fig08_perfiles_ejemplo.png) | 0.2 MB | Figura 8: un perfil con línea de vista y otro sin ella. |
| [06_simulador/datos/perfiles_ejemplo.csv](06_simulador/datos/perfiles_ejemplo.csv) | 0.1 MB | Los 1024 puntos de los dos perfiles de la figura 8: terreno, recta entre antenas y primera zona de Fresnel. |

### 07_conjuntos

Conjuntos de datos finales X, y por zona, listos para la fase de modelado (sección 2.8).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [07_conjuntos/datos/pares_llano_grande.npz](07_conjuntos/datos/pares_llano_grande.npz) | 19.3 MB | Conjunto de Llano Grande para el modelado: X, y, columnas, pliegue y metadatos de cada par (np.load). |
| [07_conjuntos/datos/pares_llano_grande_completo.csv.gz](07_conjuntos/datos/pares_llano_grande_completo.csv.gz) | 29.7 MB | Los 595,244 pares de Llano Grande con todas las columnas, en CSV comprimido (pd.read_csv lo abre directo). |
| [07_conjuntos/datos/pares_llano_grande_muestra.csv](07_conjuntos/datos/pares_llano_grande_muestra.csv) | 0.1 MB | Mil pares de Llano Grande al azar, para inspeccionar a mano o en Excel. |
| [07_conjuntos/datos/pares_llano_grande.json](07_conjuntos/datos/pares_llano_grande.json) | 0.8 kB | Metadatos del conjunto de Llano Grande: semilla, parámetros, versiones y huella SHA-256. |
| [07_conjuntos/datos/pares_los_santos.npz](07_conjuntos/datos/pares_los_santos.npz) | 6.5 MB | Conjunto de Los Santos norte para el modelado: X, y, columnas, pliegue y metadatos de cada par (np.load). |
| [07_conjuntos/datos/pares_los_santos_completo.csv.gz](07_conjuntos/datos/pares_los_santos_completo.csv.gz) | 10.1 MB | Los 200,000 pares de Los Santos norte con todas las columnas, en CSV comprimido (pd.read_csv lo abre directo). |
| [07_conjuntos/datos/pares_los_santos_muestra.csv](07_conjuntos/datos/pares_los_santos_muestra.csv) | 0.1 MB | Mil pares de Los Santos norte al azar, para inspeccionar a mano o en Excel. |
| [07_conjuntos/datos/pares_los_santos.json](07_conjuntos/datos/pares_los_santos.json) | 0.8 kB | Metadatos del conjunto de Los Santos norte: semilla, parámetros, versiones y huella SHA-256. |
| [07_conjuntos/tablas/resumen_conjuntos.csv](07_conjuntos/tablas/resumen_conjuntos.csv) | 0.3 kB | Pares, columnas, tamaño y huella SHA-256 de cada conjunto. |
| [07_conjuntos/tablas/estadisticas_descriptores_llano_grande.csv](07_conjuntos/tablas/estadisticas_descriptores_llano_grande.csv) | 0.8 kB | Estadísticos de cada descriptor y de la etiqueta en Llano Grande. |
| [07_conjuntos/tablas/estadisticas_descriptores_los_santos.csv](07_conjuntos/tablas/estadisticas_descriptores_los_santos.csv) | 0.8 kB | Estadísticos de cada descriptor y de la etiqueta en Los Santos norte. |

### 08_resultados

Discusión de resultados: variable objetivo, comparación entre zonas, línea base y suficiencia de datos (sección 3).

| Archivo | Tamaño | Contenido |
|---|---|---|
| [08_resultados/figuras/fig09_variable_objetivo.png](08_resultados/figuras/fig09_variable_objetivo.png) | 0.3 MB | Figura 9: distribución de la pérdida, pérdida frente a distancia y difracción frente a despeje. |
| [08_resultados/tablas/perdida_por_tramo_distancia.csv](08_resultados/tablas/perdida_por_tramo_distancia.csv) | 0.5 kB | Línea de vista, pérdida y difracción medianas por tramo de distancia (Llano Grande). |
| [08_resultados/figuras/fig10_comparacion_zonas.png](08_resultados/figuras/fig10_comparacion_zonas.png) | 75.4 kB | Figura 10: distribución de la etiqueta y tres descriptores en las dos zonas. |
| [08_resultados/tablas/comparacion_zonas.csv](08_resultados/tablas/comparacion_zonas.csv) | 0.5 kB | Mediana de cada descriptor en las dos zonas y estadístico KS entre ellas. |
| [08_resultados/tablas/linea_base_logdistancia.csv](08_resultados/tablas/linea_base_logdistancia.csv) | 0.6 kB | Error de la línea base log-distancia por pliegue y en la zona externa. |
| [08_resultados/figuras/fig11_curva_aprendizaje.png](08_resultados/figuras/fig11_curva_aprendizaje.png) | 62.3 kB | Figura 11: RMSE en el cuadrante no visto según el tamaño del entrenamiento. |
| [08_resultados/tablas/curva_aprendizaje.csv](08_resultados/tablas/curva_aprendizaje.csv) | 0.7 kB | Puntos de la curva de aprendizaje de la figura 11. |
| [08_resultados/tablas/validacion_cruzada_hgb.csv](08_resultados/tablas/validacion_cruzada_hgb.csv) | 0.2 kB | RMSE de un HistGradientBoosting sin ajustar en validación cruzada por cuadrantes. |
| [08_resultados/figuras/fig12_correlacion_descriptores.png](08_resultados/figuras/fig12_correlacion_descriptores.png) | 65.1 kB | Figura 12: correlación de Spearman de cada descriptor con la pérdida. |
| [08_resultados/tablas/correlacion_spearman.csv](08_resultados/tablas/correlacion_spearman.csv) | 0.3 kB | Correlación de Spearman de cada descriptor con la pérdida, por zona. |

### Raíz

| Archivo | Contenido |
|---|---|
| [generar_datos.py](generar_datos.py) | El script que genera todo esto. |
| [verificar_ubicacion.py](verificar_ubicacion.py) | Verifica con OpenStreetMap e imagen satelital que el recuadro es Llano Grande; escribe en `01_curvas_nivel/`. Requiere internet. |
| [escenarios_optimizacion.py](escenarios_optimizacion.py) | Zona de búsqueda Ω y malla de 324 dispositivos (Fase 2); escribe en `09_escenarios_optimizacion/`. |
| [etiquetas_itm.py](etiquetas_itm.py) | Etiqueta 100 000 pares con ITM corregido (≥ 1 km) y Bullington; escribe en `10_etiquetas_itm_v2/`. |
| [verificar_itm_splat.py](verificar_itm_splat.py) | Compara con la rutina ITM original de SPLAT! usando perfiles idénticos. |
| [evaluar_tamano_itm.py](evaluar_tamano_itm.py) | Curva piloto con etiquetas corregidas, cuatro cuadrantes y tres semillas. |
| [figuras_articulo.py](figuras_articulo.py) | Genera las figuras del artículo en `../tex/images/`. |
| [registro_ejecucion.txt](registro_ejecucion.txt) | Todo lo que imprimió la ejecución, incluidas las tablas en texto. |
