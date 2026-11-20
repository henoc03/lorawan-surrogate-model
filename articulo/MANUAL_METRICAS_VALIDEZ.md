# Manual: cambios al artículo de Overleaf (métricas y validez)

Revisado contra la versión de Overleaf del 20 nov 2026. Casi todo ya está bien; abajo van solo los cambios que faltan. Las cifras salen de los CSV de la ejecución del 16 nov 2026 (i7-13700H).

**Idea que deben transmitir estos cambios:** el sustituto no solo imita a ITM (RMSE 3,18 dB), sino que **decide como ITM**. Con la misma malla de 100 m, buscar con HGB en lugar de ITM dio la misma celda en 5 de 6 escenarios, con la cuarta parte del cómputo. Es el experimento de control (mismo buscador, distinto evaluador) y ya está calculado.

---

## 1. Metodología, Fase 6: malla de referencia y malla con el sustituto

**Buscar:** `Como referencia del óptimo se evalúa con el modelo físico una malla de candidatas cada 100~m (2025 candidatas y 656\,100 pares con los 324 dispositivos).`

**Reemplazar por:**

```latex
Como referencia se evalúa con el modelo físico una malla de candidatas cada 100~m: 2025 candidatas, el 1~\% de las celdas de $\Omega$, y 656\,100 pares con los 324 dispositivos. Como la pérdida no depende del SF ni de $M_{\text{seg}}$, la malla se calcula una vez y en cada escenario se toma su mejor candidata. Es el mejor punto de la malla, no el óptimo de $\Omega$, por lo que $\Delta$ puede ser negativa. Para separar el error del sustituto del de la búsqueda, la misma malla se evalúa también con el HGB y su mejor candidata se reevalúa con el modelo físico; entre ambas mallas solo cambia el evaluador.
```

En la frase siguiente, **cambiar** `brecha respecto al óptimo de la malla` por `brecha respecto a la mejor candidata de la malla`.

---

## 2. Tabla `tab:ubicacion`: agregar la fila «Malla HGB»

Agregar una fila debajo de cada `Malla física (100~m)`:

```latex
          & Malla HGB (100~m) & 60,2 & 60,5 & $-39{,}9$ & 0,00 & 69,3 & 27,6 \\
```

```latex
           & Malla HGB (100~m) & 76,9 & 76,9 & $-26{,}9$ & 0,00 & 69,3 & 27,6 \\
```

La primera va en el bloque de SF7 y la segunda en el de SF12.

---

## 3. Resultados, Costo del modelo físico: decir la razón

**Al final del párrafo** (después de `...en 16~s~\cite{artefactos2026}.`), **agregar**:

```latex
El sustituto requiere así 4,4 veces menos tiempo por enlace que el ITM, y Bullington 5,5 veces menos. Cerca del 80~\% del tiempo del sustituto corresponde a extraer el perfil y sus descriptores, un paso que también necesita el modelo físico, lo que acota el ahorro posible.
```

---

## 4. Resultados, Conjunto de datos sintético: la cifra de 92,6 % aparece dos veces

Ambas cifras son correctas (los avisos se deben casi todos al horizonte cercano), pero leídas seguidas parecen un error de copia.

**Buscar:** `En el 92,6~\% de los enlaces ITM el horizonte de radio de alguna antena queda a menos del 10~\% de la distancia de horizonte sobre terreno liso. En el 46,0~\% el ángulo de horizonte supera 0,2~rad.`

**Reemplazar por:**

```latex
Prácticamente todos esos avisos se deben a que el horizonte de radio de alguna antena queda a menos del 10~\% de la distancia de horizonte sobre terreno liso; en el 46,0~\% de los enlaces, además, el ángulo de horizonte supera 0,2~rad.
```

---

## 5. Resultados, Modelo sustituto: el aviso 3 y el papel del relieve

**Después de** `En Los Santos norte fue de 3,54~dB~\cite{artefactos2026}.`, **agregar**:

```latex
El error no se explica por el aviso~3: fue de 3,93~dB en los enlaces con aviso y de 4,17~dB en los que no lo tienen. Sin los descriptores del perfil, con solo distancia, desnivel y altura de antena, ningún modelo bajó de unos 20~dB, el error de log-distancia.
```

---

## 6. Resultados, Optimización: el control de la malla y la cobertura predicha

### 6.1 Primer párrafo

**Buscar:** `Para ambos factores de dispersión, al evaluar el sustituto sobre la misma malla de 100~m se seleccionó la misma celda que con la referencia física~\cite{artefactos2026}.`

**Reemplazar por:**

```latex
Al evaluar la misma malla de 100~m con el HGB en lugar de la referencia física se eligió la misma celda en cinco de los seis escenarios, con el 23~\% de la CPU equivalente (69,3~s frente a 301,6~s). La excepción fue SF12 con $M_{\text{seg}} = 0$~dB, donde la celda elegida por el HGB cubrió 4,6~pp menos; con ese umbral, de 154~dB, la decisión depende de enlaces largos, donde el sustituto tiene su mayor error. En las corridas de GA y PSO, la cobertura predicha por el HGB difirió de la reevaluada con la referencia física entre $-2{,}5$ y $+3{,}7$~pp, con una diferencia absoluta media de 1,3~pp~\cite{artefactos2026}.
```

### 6.2 Segundo párrafo, última frase

**Buscar:** `con un costo proyectado de 8,4~h de CPU según el tiempo unitario del ITM~\cite{artefactos2026}.`

**Reemplazar por:**

```latex
con un costo proyectado de 8,4~h de CPU con el ITM y de 1,9~h con el sustituto~\cite{artefactos2026}.
```

### 6.3 Párrafo de Los Santos norte

**Al final**, **agregar**:

```latex
Con la malla de 100~m, el HGB eligió la misma celda que la referencia física con SF7 y una celda con 1,9~pp menos de cobertura con SF12.
```

---

## 7. Discusión

### 7.1 Tercer párrafo (el ahorro): agregar la limitación de `itmlogic`

**Después de** `...requirió cerca de la cuarta parte del tiempo del ITM.`, **agregar**:

```latex
Esa razón se midió frente a \texttt{itmlogic}, escrita en Python sin compilar; frente a una implementación compilada del ITM, el ahorro sería menor.
```

### 7.2 Cuarto párrafo (validación): decir qué sí está demostrado

**Al inicio del párrafo** (antes de `Las limitaciones de la validación espacial...`), **agregar**:

```latex
La evidencia de que el sustituto sirve para decidir no depende solo de su RMSE: con la misma malla eligió la misma celda que la referencia física en cinco de seis escenarios de Llano Grande, y la única discrepancia ocurrió con el umbral que más depende de los enlaces largos.
```

---

## 8. Conclusiones: una frase sobre la fidelidad del sustituto

**Después de** `...frente al 71,6~\% de la selección manual.`, **agregar**:

```latex
El sustituto reprodujo la decisión del modelo físico: con la misma malla eligió la misma ubicación en cinco de seis escenarios, con 4,4 veces menos tiempo por enlace.
```

---

## 9. Opcional: resumen

Si cabe por extensión, **después de** `...fue de 3,18~dB en cuatro cuadrantes de validación.`, **agregar**:

```latex
Con 4,4 veces menos tiempo por enlace que Longley-Rice, eligió la misma ubicación que este en una malla de 100~m en cinco de seis escenarios.
```

---

## Cifras verificadas (no tocar)

Coinciden con los datos: 13,2 dB (ITM − Bullington), 126,9 y 140,2 dB alrededor de 1 km, aviso 3 en 92,6 %, 46,0 % por ángulo, 200 000 pares de Los Santos, toda la Tabla `tab:ubicacion`, 10,2–14,3 %, 1,8–8,4 pp, −2,0 a +3,5 pp, la celda del GA (509 077, 1 098 961) con 258 de 324 dispositivos (79,6 %) y alturas de 6 a 30 m entre 76,9 y 77,5 %.

## Fuentes de las cifras nuevas

| Cifra | Archivo |
|---|---|
| Malla HGB = malla física en 5 de 6; −4,6 pp en SF12, Mseg 0 | `resultados/investigacion/fase56_llano_grande_corridas.csv` |
| Malla HGB: 69,3 s de CPU y 27,6 s de duración | `fase56_llano_grande_resumen.csv` |
| C predicha − C física: −2,5 a +3,7 pp; media absoluta 1,3 pp | `fase56_llano_grande_corridas.csv` |
| Los Santos: misma celda con SF7, −1,9 pp con SF12 | `fase56_los_santos_corridas.csv` |
| RMSE con y sin aviso 3: 3,93 y 4,17 dB | `tabla6_modelos_sustitutos.csv` |
| Solo 3 descriptores: ≈ 20 dB | `resultados/crisp/fase3_resumen.csv` |
| 4,4× (459,68 / 105,47) y 5,5× (459,68 / 83,6) | `tabla6_modelos_sustitutos.csv`, `resultados/crisp/fase3_tiempos.csv` |
| 1,9 h = 65 610 000 × 105,47 µs | cálculo |
