# Investigación CI-0134: ubicación de un gateway LoRaWAN con un modelo sustituto

*Ubicación de un gateway LoRaWAN en terreno montañoso mediante un modelo sustituto y optimización metaheurística: caso de Llano Grande de Cartago.*
Andrik Acuña, Henoc Rojas y Luis Fonseca, ECCI, Universidad de Costa Rica.

**Pregunta:** ¿Puede un algoritmo de optimización guiado por un modelo sustituto encontrar una ubicación de gateway LoRaWAN con igual o mayor cobertura que una selección manual, y con menor costo de cómputo que evaluar todo el terreno con el modelo físico?

## Documentos

| Archivo | Qué es |
|---|---|
| `Documentos/LoRA.pdf` | Artículo en formato IEEE (fuente en `tex/main.tex`) |
| `Documentos/LoRA-1.pdf` | Idea de investigación |
| `Documentos/LoRA-Pending.pdf` | Plan de trabajo por fase (tareas 1.1 a 7.3) |
| `FASE3.md` | Verificación de ITM contra SPLAT! y tamaño del conjunto |

## Qué hay en cada parte

| Fase | Dónde | Estado |
|---|---|---|
| 1. MDE desde curvas de nivel IGN | `RecopilaciónDeDatos/generar_datos.py` → `01_` a `04_` | Hecha |
| 2. Escenarios: zona Ω y 324 sensores | `RecopilaciónDeDatos/escenarios_optimizacion.py` → `09_` | Hecha (Living Lab provisional) |
| 3. Etiquetas ITM (desde 1 km) + Bullington, verificadas con SPLAT! | `RecopilaciónDeDatos/etiquetas_itm.py` → `10_etiquetas_itm_v2/`, `11_` | Hecha |
| 4. Modelo sustituto (Tabla VI) | `Fase4_ModeloSustituto.ipynb` | Hecha: Gradient Boosting, RMSE 3,19 dB, unas 3,7 veces más rápido que ITM por enlace |
| 5-6. Optimización GA/PSO frente a exhaustiva ITM y selección manual (V-F) | `Fase5-6_Optimizacion.ipynb` | Hecha (resultados abajo) |
| Producto final | `ProductoFinal.ipynb` | Hecho: ejecutado con los valores por defecto |

**Resultados principales**, todos confirmados con ITM. Las tablas están en `resultados/` y el mapa en `tex/images/mapa_cobertura.png`.

- **Ω de Llano Grande, dentro del campo de entrenamiento:** el sustituto con GA/PSO supera a la selección manual en los 6 escenarios, por entre 4,2 y 9,1 pp de cobertura, usando entre el 13 % y el 17 % del cómputo de la exhaustiva ITM en la malla de 100 m. En SF12 iguala o supera a la exhaustiva; en SF7 queda entre 2,7 y 3,3 pp por debajo en media.
- **Ω de Los Santos, fuera del campo:** gana a la selección manual en SF12 (59,6 % frente a 58,3 %) y pierde en SF7 (40,4 % frente a 41,7 %).
- **Fuerza bruta completa en las 202 500 celdas de Ω:** unas 8,5 h de CPU con ITM. El GA evalúa alrededor del 0,5 % de esos enlaces.

**No hace falta volver a entrenar.** El sustituto está en `modelos/sustituto.joblib`, y los cuadernos ya ejecutados guardan todas sus salidas. Para un caso nuevo (otro centro de Ω, otro MDE, otro SF o Mseg) basta con cambiar la primera celda de `ProductoFinal.ipynb` y ejecutarlo: tarda unos 12 minutos.

## Planteamiento de las fases 4 a 6

**Entrenamiento:**

- Recuadro de Llano Grande de 10 × 10 km, con validación por 4 cuadrantes de 5 × 5 km: se entrena con tres y se valida en el cuarto.
- 100 000 pares etiquetados con ITM (desde 1 km) y Bullington (por debajo).

**Prueba y uso:**

- Una zona de búsqueda **Ω de 4,5 × 4,5 km** centrada en **cualquier coordenada**, dentro o fuera del campo de entrenamiento.
- 202 500 ubicaciones posibles del gateway y **324 sensores** (uno cada 250 m, a 1 m de altura).
- Se busca **un gateway**, con una antena de 4 m.

**Cobertura:** un sensor está cubierto si L ≤ 18 − S_SF − Mseg. Escenarios: SF7 y SF12, con Mseg de 0, 5 y 10 dB.

**Métodos:**

- GA y PSO guiados por el sustituto;
- búsqueda exhaustiva con ITM en una malla de 100 m;
- la misma malla evaluada con el sustituto;
- selección manual (5 candidatas).

**ITM es el árbitro:** la ubicación de cada método se confirma con ITM.

**Ejes de comparación:**

- optimización: C(g), Mmín y Δ frente a la exhaustiva;
- costo: enlaces calculados y CPU equivalente en un núcleo;
- tiempo de pared.

## Código

- `investigacion_lora/`: zona Ω en cualquier coordenada y MDE (`zona.py`), pérdida y cobertura con caché (`cobertura.py`), GA y PSO (`optimizacion.py`), exhaustiva y candidatas manuales (`exhaustiva.py`), procedimiento completo (`experimento.py`) y mapa (`figuras.py`).
- La física (Bullington, descriptores, ITM con el adaptador compatible con SPLAT!) es la del módulo compartido `../MachineLearning/lora_sustituto/`. `investigacion_lora/config.py` lo agrega al camino de importación, así que **la carpeta `MachineLearning/` debe estar al lado**.
- `modelos/sustituto.joblib`: el sustituto entrenado (Gradient Boosting). El producto final **no reentrena**.

## Cómo ejecutar

Con Python 3.12. El entorno se crea una sola vez en la raíz del repositorio y sirve para las dos carpetas:

```bash
python -m venv .venv
.venv\Scripts\activate                     # Windows; en macOS/Linux: source .venv/bin/activate
pip install -r MachineLearning/requirements.txt
```

Luego, desde la carpeta `Investigacion/` (tiempos en un i7-13700H):

```bash
python -m jupyter nbconvert --to notebook --execute --inplace ProductoFinal.ipynb          # ~12 min, no entrena
python -m jupyter nbconvert --to notebook --execute --inplace Fase5-6_Optimizacion.ipynb   # ~50 min, no entrena
python -m jupyter nbconvert --to notebook --execute --inplace Fase4_ModeloSustituto.ipynb  # ~3 min, reentrena el sustituto
```

En Windows, Smart App Control debe estar desactivado o bloquea las DLL de scikit-learn. Para no quedarse sin memoria (16 GB), el código limita los procesos paralelos a 6 (`investigacion_lora/config.py`, `PROCESOS`).

Las fases 1 a 3 se regeneran con los scripts de `RecopilaciónDeDatos/` (ver su `README.md` y `FASE3.md`). Las curvas de nivel de origen están en `../MachineLearning/Fase1-2_RecopilacionDeDatos/`.

## Pendientes conocidos

- Coordenadas reales del Living Lab: hoy Ω se centra en el centro del recuadro. En el producto final es un parámetro.
- Validez física de los enlaces con aviso 3 de ITM (92,6 %), y validación de campo.
- Actualizar `tex/main.tex` con las tablas y figuras de `resultados/`. El mapa también se copia a `tex/images/mapa_cobertura.png`.
