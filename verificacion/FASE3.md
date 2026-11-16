# Fase 3: verificación del simulador y tamaño del conjunto

> **Nota de la reorganización del repositorio (noviembre de 2026).** El proyecto quedó en dos cuadernos en la raíz:
> `MachinelearningCRISP.ipynb` genera los datos y modelos, e `InvestigacionAplicado.ipynb` hace el caso aplicado.
> - Las etiquetas ITM ya no se generan con `etiquetas_itm.py` sino en la sección 2.10 del cuaderno CRISP.
>   Usa el mismo adaptador (`lora_sustituto/itm_compatible.py`) y el mismo sorteo, y reproduce el conjunto v2 con la
>   misma huella SHA-256 (`42e936d0…`).
> - Este archivo, el verificador contra SPLAT! (`verificar_itm_splat.py`, `splat_itm_driver.cpp`) y sus resultados
>   (`11_validacion_fase3/`) se conservan como **evidencia**.
> - El verificador depende de `etiquetas_itm.py` y de las etapas intermedias `07_` y `10_`, que ya no están en el
>   árbol de trabajo. Para volver a ejecutarlo hay que recuperar esa versión del historial de git (commit `be72756`
>   de la rama `investigacion/fase3-validacion-itm`), donde valen los comandos de la última sección.
> - Las rutas `RecopilaciónDeDatos/...` de abajo se refieren a esa versión; los resultados están ahora en
>   `verificacion/11_validacion_fase3/`.

Actualizado el 29 de octubre de 2026. La verificación numérica está realizada.
La validez física de los enlaces con aviso 3 sigue siendo una limitación abierta.

## Qué es SPLAT! y para qué lo usamos

SPLAT! es un programa libre de análisis de propagación de radio sobre el terreno.
Produce perfiles, informes y mapas de cobertura. Incluye Longley–Rice (ITM) e
ITWOM; en la versión 1.4.2, la opción `-olditm` selecciona Longley–Rice.
Fuentes: [página del autor](https://www.qsl.net/kd2bd/splat.html) y
[manual oficial](https://www.qsl.net/kd2bd/splat.pdf).

En este trabajo compilamos **la rutina `point_to_point_ITM` del código original
de SPLAT! 1.4.2** y le pasamos los mismos perfiles de nuestro MDE y parámetros
que a `itmlogic`. No ejecutamos la interfaz geográfica completa de SPLAT!:
así evitamos confundir diferencias de implementación con diferencias de
remuestreo del terreno a SDF. Tampoco es una validación con mediciones reales.

## Hallazgo y corrección

El contraste inicial incluyó 20 enlaces: dos por cada combinación de cinco
tramos de distancia (1–2, 2–3, 3–4, 4–5 y 5–7 km) y `kwx` 0/3, con semilla 42.
La selección se fijó antes de observar los errores y sobre-representa los
enlaces sin aviso; no estima la frecuencia poblacional de discrepancias.

La reproducción del conjunto original difiere del CSV guardado en menos de
0,00005 dB, pero tres enlaces difieren del núcleo SPLAT! en más de 0,1 dB.
El máximo es 2,3947 dB. La prueba original termina con código de salida 1,
como corresponde a esa falta de concordancia.

Se aislaron dos diferencias, cambiando una por vez:

| Implementación en los mismos 20 enlaces | Diferencia absoluta máxima frente a SPLAT! |
|---|---:|
| Original | 2,39469 dB |
| Solo media interior del perfil | 2,39387 dB |
| Solo índice receptor corregido | 0,00624 dB |
| Ambas correcciones | 0,00058 dB |

La causa principal es un índice en `qlrpfl` de `itmlogic 1.2`: en la rama de
horizontes largos usa `pfl[np+1]`, la penúltima elevación, donde SPLAT! usa
`pfl[np+2]`, el extremo receptor. El adaptador local `itm_compatible.py`
corrige ese índice sin modificar la biblioteca instalada. Conserva la licencia
MIT de la función original en `LICENSE.itmlogic`. Además, `itm_p2p` usa la
media interior del perfil con los mismos índices que SPLAT!, en vez de promediar
todos los puntos. `compatibilidad_splat=False` permite reproducir la versión
original para el contraste.

La comprobación ampliada tomó **2.000 enlaces** de la versión corregida:
200 por cada combinación de tramo y aviso, con tolerancia fijada en 0,01 dB.
La diferencia absoluta máxima fue **0,00221 dB**, el MAE **0,000174 dB** y
los códigos de aviso coincidieron en **2.000 de 2.000**. Es evidencia de
concordancia en esa muestra, no prueba exhaustiva de equivalencia de toda la
biblioteca. No se alteraron otros chequeos internos de `itmlogic`.

Resultados completos:

- [Contraste original](11_validacion_fase3/original_20/tablas/comparacion_splat_itm.csv).
- [Contraste corregido](11_validacion_fase3/corregida_2000/tablas/comparacion_splat_itm.csv).
- [Resumen y procedencia](11_validacion_fase3/corregida_2000/datos/resumen_verificacion.json).

## Conjunto que debe usarse a partir de ahora

`RecopilaciónDeDatos/10_etiquetas_itm/` conserva las etiquetas originales.
**Para continuar el modelado usar `RecopilaciónDeDatos/10_etiquetas_itm_v2/`.**
Los dos conjuntos tienen los mismos 100.000 pares, descriptores, cuadrantes y
alturas. Los 39.459 enlaces Bullington no cambian. Se recalcularon los 60.541
enlaces ITM con el adaptador.

En el conjunto completo, 1.190 etiquetas ITM cambian más de 0,1 dB y 348 más
de 1 dB; la mayor diferencia es 19,3731 dB. El percentil 95 del cambio absoluto
es solo 0,00517 dB: los cambios grandes se concentran en una minoría. Cambia
un código de aviso; quedan 56.081 enlaces con `kwx=3` (92,633 % de los ITM).
Estas cifras sí se calcularon sobre el conjunto completo, no sobre la muestra
balanceada de contraste.

La huella de contenido de v2 (X + y + pliegue + indicador ITM) es
`42e936d0fcd293014bbedbd4b20450f20607721d74e6069dcae4e0763ddee482`.
Se comprobó que ambos extremos de cada enlace pertenecen a su cuadrante.
La [auditoría v1/v2](11_validacion_fase3/datos/auditoria_v1_v2.json)
guarda las diferencias y comprobaciones de integridad.

## Justificación de los 100.000 pares

No se encontró un umbral universal que justifique exactamente ese número.
Se presenta como **presupuesto inicial de simulación**, con estratificación por
terreno y distancia, respaldado por una curva piloto propia. El estudio de
[Bitterling et al.](https://arxiv.org/abs/2608.11083), ya citado en el artículo,
respalda evaluar dependencia del error respecto al tamaño y generalización
a gateways no vistos; no transfiere un tamaño óptimo a nuestro escenario.
Las [notas de fuentes](../articulo/notas_fase3_fuentes.md) detallan ese límite.

Se evaluó un HistGradientBoosting fijo (300 iteraciones, 31 hojas máximas,
learning rate 0,1 y sin parada temprana), con cuatro cuadrantes y tres semillas.
Los subconjuntos son anidados y aproximadamente proporcionales por terreno ×
distancia. Cada cuadrante de validación permanece fijo y no comparte gateways
con su entrenamiento. El criterio exploratorio de mejora marginal se fijó
antes de ejecutar en 0,1 dB de RMSE.

| Pares de entrenamiento por ajuste | RMSE medio | MAE medio |
|---|---:|---:|
| 2.000 | 3,775 dB | 2,565 dB |
| 5.000 | 3,563 dB | 2,360 dB |
| 10.000 | 3,400 dB | 2,229 dB |
| 20.000 | 3,314 dB | 2,153 dB |
| 40.000 | 3,252 dB | 2,098 dB |
| Máximo por pliegue: 74.156–76.365 | 3,227 dB | 2,071 dB |

El último aumento mejora el RMSE medio en **0,0249 dB**, por debajo del criterio
exploratorio. Es una justificación práctica para conservar los 100.000 pares
totales al comenzar la fase 4. No demuestra suficiencia para cualquier modelo
ni compara con un conjunto total mayor. Las doce evaluaciones por tamaño
comparten datos: su dispersión no es un intervalo de confianza de muestras
independientes. Esta curva usa etiquetas mixtas corregidas; no debe confundirse
con el RMSE de 2,41 dB obtenido antes con Bullington.

![Curva piloto](11_validacion_fase3/figuras/curva_aprendizaje_itm.png)

## Qué sigue abierto

- **Validez física:** `kwx=3` indica resultados probablemente inválidos por una
  combinación de parámetros fuera de rango. La concordancia entre implementaciones
  no elimina el problema. Debe acordarse cómo condiciona la pregunta de investigación
  y reportar métricas separadas para enlaces sin aviso y con aviso. Descartarlos
  automáticamente introduciría sesgo hacia trayectos más fáciles.
- **Transición en 1 km:** continúa el cambio de Bullington a ITM. En los intervalos
  0,9–1 y 1–1,1 km, las medianas son 126,9 y 140,2 dB. Es una diferencia entre
  grupos de enlaces, no un experimento de continuidad sobre un único perfil.
- **Validación de campo:** pendiente; el resultado actual permite estudiar imitación
  y optimización del simulador, no afirmar cobertura real en el Living Lab.
- **Fase 4:** comparación definitiva de modelos y tiempos completos. Los tiempos
  históricos de Bullington en Linux no deben mezclarse con nuevos tiempos de ITM
  en macOS para calcular aceleraciones.

## Cómo reproducir con uv

Desde `Proyecto/RecopilacionDeDatos/`, con Python 3.12 y un compilador C++:

```bash
uv venv --python 3.12 .venv
uv pip sync --python .venv/bin/python requirements-fase3.lock.txt
curl -L --fail -o /tmp/lora-splat-1.4.2.tar.bz2 https://www.qsl.net/kd2bd/splat-1.4.2.tar.bz2
shasum -a 256 /tmp/lora-splat-1.4.2.tar.bz2
tar -xjf /tmp/lora-splat-1.4.2.tar.bz2 -C /tmp
uv run --python .venv/bin/python RecopilaciónDeDatos/etiquetas_itm.py --procesos 4
uv run --python .venv/bin/python RecopilaciónDeDatos/verificar_itm_splat.py \
  --fuente-splat /tmp/splat-1.4.2/itwom3.0.cpp --por-grupo 200 --tolerancia-db 0.01 \
  --salida RecopilaciónDeDatos/11_validacion_fase3/corregida_2000
uv run --python .venv/bin/python RecopilaciónDeDatos/evaluar_tamano_itm.py
```

La huella SHA-256 del archivo oficial descargado debe ser
`39b0b314e2e927bdf00d1eda4b9865efd128ba850305f987aec049c4fd58a29c`.
El verificador exige además la huella del archivo C++ original; compila en un
directorio temporal, sin instalar SPLAT! globalmente. Guarda los perfiles
utilizados y las versiones. Las bibliotecas se fijaron en un archivo separado
porque la lista original también contiene herramientas de Jupyter y geoprocesamiento
innecesarias para estas comprobaciones.

Para repetir el fallo original, usar `--version original`,
`--datos-etiquetas RecopilaciónDeDatos/10_etiquetas_itm/datos/pares_itm_llano_grande.csv.gz`
y `--salida RecopilaciónDeDatos/11_validacion_fase3/original_20`, sin `--por-grupo`
ni `--tolerancia-db`. Ese comando debe terminar con código 1.
