# Aprendizaje Automático: modelo sustituto de propagación LoRaWAN en terreno montañoso

Proyecto del curso de Aprendizaje Automático (UCR), desarrollado con la metodología **CRISP-ML(Q)**. La propuesta está en `Propuesta/MachineLearning.pdf` (versión final del 11 de octubre). La v1 del 13 de septiembre se conserva como referencia.

## Fases

| Fase | Dónde | Contenido |
|---|---|---|
| 1-2. Comprensión y preparación de datos | `Fase1-2_RecopilacionDeDatos/RecopilacionDatos_LlanoGrande.ipynb` | Curvas de nivel IGN → MDE, muestreo de pares, simulador de Bullington, partición por cuadrantes, conjuntos `datos/procesados/` |
| 3. Modelado | `Fase3_Modelado/Modelado.ipynb` | Etiquetas Bullington e ITM, descriptores completos frente a baratos, log-distancia, Ridge, HGB y red neuronal; búsqueda aleatoria; costo por par |
| 4. Evaluación | `Fase4_Evaluacion/Evaluacion.ipynb` | Prueba externa en Los Santos, SHAP, robustez a MDE de 30 m y a ruido, autocorrelación de residuos |
| 5. Despliegue | `Fase5_Despliegue/Optimizacion.ipynb` | Presupuesto de enlace, matrices de cobertura, algoritmo genético para N gateways, verificación física |
| 6. Monitoreo | `Fase6_Monitoreo/Monitoreo.ipynb` | Detector fuera de distribución, auditoría por re-simulación, reglas de configuración |
| Pruebas | `Pruebas_ModelosEntrenados.ipynb` | Carga los modelos guardados (**no entrena**) y muestra sus resultados |

## Estado y resultados

Todos los cuadernos están **ejecutados y guardados con sus salidas**. Para leerlos no hay que correr nada.

| Fase | Resultado principal | Tiempo de ejecución en un i7-13700H |
|---|---|---|
| 3 | Bullington + 10 descriptores: red neuronal 2,28 dB y HGB 2,29 dB (cumplen el umbral de 3 dB). ITM: HGB 3,69 dB. 3 descriptores: no superan la línea base | 27 min (el entrenamiento pesado) |
| 4 | En Los Santos (zona nunca vista): 2,52 dB con Bullington y 4,04 dB con ITM; SHAP coherente con la física; con MDE de 30 m sube a 4,3 dB | 7 min |
| 5 | La verificación física cumple el criterio de 2 pp (caída máxima de 0,4 pp); el genético con el sustituto queda a ≤ 1,2 pp de la cota y supera a retícula, k-means y cumbres | 36 min |
| 6 | La auditoría por re-simulación detecta los casos fuera del umbral; el detector fuera de distribución solo no basta | 2 min |
| Pruebas | Carga los 16 modelos y los prueba en Los Santos | < 1 min |

**No hace falta volver a entrenar.** Los modelos de la fase 3 están en `modelos/`, y las fases 4, 5 y 6 y `Pruebas_ModelosEntrenados.ipynb` solo los cargan. Para probar los modelos basta con ejecutar `Pruebas_ModelosEntrenados.ipynb`. Solo hay que volver a ejecutar la fase 3 si cambian los datos o el simulador.

## Código y modelos

- `lora_sustituto/`: módulo compartido con la investigación.
  - Contenido: configuración, terreno, muestreo, simulador de Bullington y descriptores, ITM, modelos, validación, cobertura, algoritmo evolutivo y monitoreo.
  - El muestreo y el simulador se copiaron sin cambios del cuaderno de las fases 1-2: regenerar los conjuntos con el módulo reproduce su SHA-256.
  - `itm.py` usa el adaptador `itm_compatible.py` de la investigación, verificado contra SPLAT! 1.4.2, con N0 = 365.
- `modelos/`: los 16 modelos finales de la fase 3 (`joblib`). Las fases 4 a 6 y el cuaderno de pruebas solo los cargan.

## Cómo ejecutar

Con Python 3.12, desde la raíz del repositorio (un solo `.venv` sirve para las dos carpetas):

```bash
python -m venv .venv
.venv\Scripts\activate                     # Windows; en macOS/Linux: source .venv/bin/activate
pip install -r MachineLearning/requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cu128   # GPU NVIDIA (o la versión CPU de torch)
```

Para volver a ejecutar un cuaderno sin abrir Jupyter, desde su carpeta:

```bash
python -m jupyter nbconvert --to notebook --execute --inplace NombreDelCuaderno.ipynb
```

Orden de ejecución: fases 1-2, 3, 4, 5, 6. Cada cuaderno se ejecuta desde su propia carpeta. Hay que ejecutarlos **de uno en uno**: el código limita los procesos paralelos a 6 para no agotar 16 GB de RAM. En Windows, Smart App Control debe estar desactivado.
