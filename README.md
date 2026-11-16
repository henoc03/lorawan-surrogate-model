# LoRa_ML-Model: ubicación de gateways LoRaWAN con un modelo sustituto

Repositorio compartido por dos trabajos de la Universidad de Costa Rica sobre la planificación de redes LoRaWAN para sensores agrícolas en terreno montañoso (Llano Grande de Cartago):

| Orden | Cuaderno | Curso | Qué hace |
|---|---|---|---|
| 1 | [`MachinelearningCRISP.ipynb`](MachinelearningCRISP.ipynb) | Aprendizaje Automático (propuesta en `documentos/MachineLearning.pdf`) | Las seis fases de CRISP-ML(Q): datos desde curvas de nivel, etiquetas Bullington e ITM, seis familias de modelos, evaluación externa, despliegue con un algoritmo genético para N gateways y monitoreo. **Genera los datos y los modelos.** |
| 2 | [`InvestigacionAplicado.ipynb`](InvestigacionAplicado.ipynb) | CI-0134 Investigación en Ciencias de la Computación (artículo en `documentos/LoRA.pdf`) | Ubica **un gateway** en una zona Ω de 4,5 × 4,5 km: GA y PSO con el sustituto frente a la búsqueda exhaustiva con ITM y la selección manual. Incluye un producto para cualquier zona. **Solo carga** los datos y modelos del cuaderno 1. |

Autores de la investigación: Andrik Acuña, Henoc Rojas y Luis Fonseca. Proyecto de Aprendizaje Automático: Henoc Rojas.

## No hace falta volver a entrenar

Los dos cuadernos están **guardados con todas sus salidas**: para leer los resultados no hay que ejecutar nada. Los datos procesados (`datos/procesados/`) y los modelos entrenados (`modelos/`) están en el repositorio, así que `InvestigacionAplicado.ipynb` funciona sin ejecutar antes el cuaderno CRISP.

**Para ubicar un gateway en otra zona** (producto):

1. Abrir `InvestigacionAplicado.ipynb`.
2. Cambiar la celda de parámetros de la sección 1: centro de Ω (en CRTM05 o en latitud y longitud), MDE (`"llano_grande"`, `"los_santos"` o la ruta de un GeoTIFF propio), SF, margen de seguridad y algoritmo.
3. Ejecutar las secciones 1 y 2 y luego la sección 5. Las secciones 3 y 4 (resultados del artículo) no hacen falta.

El resultado es un mapa de cobertura y una tabla con las coordenadas, la cota del terreno y la altura de antena necesaria en la ubicación de cada método, más la comparación por ejes (cobertura, costo y tiempo).

Solo hay que volver a ejecutar `MachinelearningCRISP.ipynb` si cambian los datos, el simulador o los modelos.

## Resultados principales

Todos los resultados son estimaciones por simulación. Faltan las mediciones de campo.

**Modelo sustituto (CRISP, fases 3 y 4):**

| | Etiqueta Bullington | Etiqueta ITM (la del artículo) |
|---|---|---|
| Mejor modelo | HGB con 10 descriptores | HGB con 10 descriptores |
| RMSE por cuadrantes de Llano Grande | 2,42 dB | 3,18 dB |
| RMSE en Los Santos norte (zona externa) | 2,66 dB | 3,54 dB |
| Línea base log-distancia | 15,8 dB | 20,2 dB |
| Criterio de 3 dB | Cumple | No cumple, por 0,18 dB |

- **Costo:** el HGB tarda 105 µs por enlace y ITM 460 µs, así que el sustituto es 4,4 veces más rápido.
- **Sin el perfil del terreno no hay modelo útil:** con solo 3 descriptores, ningún modelo supera a la línea base.
- **El MDE importa:** con uno de 30 m el error sube a unos 5 dB, también para el propio simulador.

**N gateways (CRISP, fase 5):**

- El sustituto ITM pasa la verificación física: la cobertura real no cae más de 2 puntos porcentuales bajo la predicha, en las dos zonas.
- Queda en promedio a 1 pp de optimizar directamente con ITM.
- Con SF12, 5 dB de margen y antenas de 4 m, Llano Grande necesita 4, 7 u 8 y 10 gateways para superar el 80, el 90 y el 95 % de cobertura.

**Un gateway en Ω (investigación):**

- **En Ω de Llano Grande,** el GA y el PSO con el sustituto superan a la selección manual en los seis escenarios, por 1,8 a 8,4 pp.
- **Frente a la búsqueda exhaustiva con ITM en una malla de 100 m,** quedan entre −2,0 y +3,5 pp, con el 10 a 14 % de su cómputo.
- **En Ω de Los Santos norte,** fuera del campo de entrenamiento, empatan con la selección manual (−1,5 y −0,2 pp).

## Estructura

```
MachinelearningCRISP.ipynb    1. CRISP-ML(Q) completo: genera datos/procesados, modelos y resultados/crisp
InvestigacionAplicado.ipynb   2. Caso de la investigación: carga datos y modelos; escribe resultados/investigacion
lora_sustituto/               Módulo compartido por los dos cuadernos
datos/crudos/                 Curvas de nivel IGN 1:5000 descargadas del SNIT (GeoJSON)
datos/procesados/             MDE de 10 m, pares gateway–nodo con descriptores y etiquetas
modelos/                      Modelos entrenados en la fase 3 (joblib)
resultados/crisp/             Tablas y figuras de las fases 3 a 6
resultados/investigacion/     Tablas y figuras del caso aplicado
resultados/verificacion_ubicacion/   Comprobación de que el recuadro es Llano Grande
documentos/                   Propuestas y PDF del artículo (LoRA.pdf, LoRA-1.pdf, LoRA-Pending.pdf)
articulo/                     Fuente LaTeX del artículo e imágenes
verificacion/                 Verificación de ITM contra SPLAT! (FASE3.md) y de la ubicación del recuadro
```

**Módulo `lora_sustituto/`:**

| Archivo | Contenido |
|---|---|
| `config.py` | Rutas y parámetros únicos del proyecto: zonas, alturas de la Tabla III del artículo, presupuesto de enlace, escenarios |
| `terreno.py`, `muestreo.py` | MDE, descriptores del terreno y sorteo de pares gateway–nodo |
| `bullington.py` | Simulador de pérdida (espacio libre + difracción de Bullington, UIT-R P.526) y los diez descriptores del perfil |
| `itm.py`, `itm_compatible.py` | Longley-Rice (ITM) con `itmlogic` y el adaptador verificado contra SPLAT! 1.4.2 (N0 = 365) |
| `etiquetas.py` | Sorteo estratificado de los 100 000 pares de modelado y etiqueta mixta (ITM desde 1 km, Bullington por debajo) |
| `modelos.py`, `validacion.py` | Las seis familias de modelos y la validación por cuadrantes |
| `cobertura.py` | Presupuesto de enlace, matrices de cobertura y evaluador con caché (ITM o sustituto) |
| `evolutivo.py` | Algoritmo genético para N gateways y líneas base (fase 5 de CRISP) |
| `zona.py`, `ubicacion.py`, `exhaustiva.py`, `experimento.py`, `figuras.py` | Zona Ω, GA y PSO para un gateway, búsqueda exhaustiva y experimento de la investigación |
| `monitoreo.py`, `estilo.py` | Detector fuera de distribución y auditoría (fase 6); estilo de las figuras |

## Cómo ejecutar

Con Python 3.12, desde la raíz del repositorio:

```bash
python -m venv .venv
.venv\Scripts\activate                     # Windows; en macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128   # GPU NVIDIA; o la versión CPU de torch
```

Para ejecutar un cuaderno completo sin abrir Jupyter:

```bash
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 MachinelearningCRISP.ipynb
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 InvestigacionAplicado.ipynb
```

Tiempos medidos en un i7-13700H con 16 GB de RAM:

| Qué se ejecuta | Tiempo |
|---|---|
| `MachinelearningCRISP.ipynb` completo | 36 min (la fase 3, el entrenamiento, se lleva 16) |
| `InvestigacionAplicado.ipynb` completo | 42 min |
| Solo el producto (secciones 1, 2 y 5) en una zona nueva | 3 a 5 min |

- Los cuadernos se ejecutan **de uno en uno**: el código limita los procesos paralelos a 6 para no agotar 16 GB de RAM (`PROCESOS` en `config.py`).
- Con la variable de entorno `LORA_RAPIDO=1`, el cuaderno CRISP hace una prueba rápida del flujo completo (unos 20 minutos) con búsquedas y semillas reducidas. En ese modo los modelos y resultados van a `rapido/`, que git ignora, y no reemplazan a los entregados.
- En Windows, Smart App Control debe estar desactivado: bloquea las bibliotecas de scikit-learn.
- La verificación contra SPLAT! (`verificacion/`) es evidencia de una etapa anterior. Cómo reproducirla se explica en `verificacion/FASE3.md`.
