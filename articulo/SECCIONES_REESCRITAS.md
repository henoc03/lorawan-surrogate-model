# Secciones reescritas para copiar y pegar en Overleaf

Cada bloque reemplaza **completo** el bloque del mismo nombre en tu `.tex`: copia desde la primera línea hasta la última y pega encima del original. El resto del documento no cambia.

Bloques, en el orden en que aparecen en el documento:

1. Resumen
2. Fase 6 (Metodología)
3. Tabla `tab:ubicacion`
4. Costo del modelo físico
5. Conjunto de datos sintético
6. Modelo sustituto
7. Optimización
8. Discusión
9. Conclusiones

---

## 1. Resumen

Reemplaza desde `\begin{abstract}` hasta `\end{abstract}`.

```latex
\begin{abstract}
Las redes LoRaWAN permiten conectar sensores agrícolas a varios kilómetros de distancia, pero en terreno montañoso el relieve obstruye los enlaces y la ubicación del gateway determina qué dispositivos quedan con cobertura. Evaluar pocas ubicaciones elegidas a mano puede dejar fuera mejores alternativas, y evaluar todo el terreno con un modelo físico de propagación es costoso. Esta investigación propone un procedimiento que combina un modelo físico de propagación sobre terreno (Longley-Rice), un modelo sustituto de aprendizaje automático que lo aproxima y un algoritmo de optimización metaheurística que lo usa para buscar la ubicación del gateway con mayor cobertura estimada en Llano Grande de Cartago, Costa Rica. El modelo digital de elevación se construyó a partir de las curvas de nivel 1:5000 del Instituto Geográfico Nacional; la interpolación Clough--Tocher redujo el error en curvas retenidas de 4,88~m a 3,84~m frente a una triangulación lineal. Se etiquetaron 100\,000 enlaces con Longley-Rice desde 1~km y con el método de Bullington por debajo. La raíz del error cuadrático medio del sustituto fue de 3,18~dB en cuatro cuadrantes de validación. Con 4,4 veces menos tiempo por enlace que Longley-Rice, el sustituto eligió la misma ubicación que este en una malla de 100~m en cinco de seis escenarios. En los seis escenarios evaluados, la mayor cobertura media entre el algoritmo genético y el enjambre de partículas superó a la selección manual en 1,8 a 8,4 puntos porcentuales. Una corrida del método con mayor cobertura media requirió, en promedio, entre el 10 y el 14~\% del costo estimado de evaluar una malla de 100~m con el modelo físico. Los resultados corresponden al desempeño estimado por simulación y no constituyen una validación experimental de la red.
\end{abstract}
```

---

## 2. Fase 6 (Metodología)

Reemplaza desde `\subsection{Fase 6: comparación con la selección manual}` hasta antes de `\subsection{Variables del estudio y herramientas}`.

```latex
\subsection{Fase 6: comparación con la selección manual}

Se define un conjunto de candidatas con criterios de selección manual (el punto más alto de $\Omega$, su centro y dos cumbres con línea de vista hacia el mayor número de dispositivos entre las candidatas consideradas), que se evalúan con el modelo físico. Como referencia se evalúa con el modelo físico una malla de candidatas cada 100~m: 2025 candidatas, el 1~\% de las celdas de $\Omega$, y 656\,100 pares con los 324 dispositivos. Como la pérdida no depende del SF ni de $M_{\text{seg}}$, la malla se calcula una vez y en cada escenario se toma su mejor candidata. Es el mejor punto de la malla, no el óptimo de $\Omega$, por lo que la brecha puede ser negativa. Para separar el error del sustituto del de la búsqueda, la misma malla se evalúa también con el HGB y su mejor candidata se reevalúa con el modelo físico; entre ambas mallas solo cambia el evaluador. Las soluciones se comparan por cobertura estimada, margen mínimo, brecha respecto a la mejor candidata de la malla, $\Delta = 100[C(g^*_{\text{malla}}) - C(g^*)]$ en puntos porcentuales (pp), y tiempo de cómputo.

```

---

## 3. Tabla `tab:ubicacion`

Reemplaza desde `\begin{table*}[!t]` (la que tiene `\label{tab:ubicacion}`) hasta su `\end{table*}`.

```latex
\begin{table*}[!t]
    \centering
    \caption{Ubicación de un gateway en Llano Grande con 324 dispositivos y margen de seguridad de 5~dB~\cite{artefactos2026}}
    \label{tab:ubicacion}
    \small
    \begin{tabular}{clrrrrrr}
        \toprule
        SF & Método & $C$ predicha (\%) & $C$ física (\%) & $M_{\min}$ (dB) & $\Delta$ (pp) & CPU equiv. (s) & Duración (s) \\
        \midrule
        7 & Selección manual & --- & 51,5 & $-42{,}8$ & 8,95 & 0,6 & 0,6 \\
          & Malla física (100~m) & --- & 60,5 & $-39{,}9$ & 0,00 & 301,6 & 79,8 \\
          & Malla HGB (100~m) & 60,2 & 60,5 & $-39{,}9$ & 0,00 & 69,3 & 27,6 \\
          & GA + HGB & 58,3 & $57{,}6 \pm 2{,}4$ & $-44{,}6$ & 2,93 & 33,7 & 29,3 \\
          & PSO + HGB & 59,9 & $59{,}0 \pm 1{,}9$ & $-42{,}4$ & 1,51 & 40,0 & 34,7 \\
        \midrule
        12 & Selección manual & --- & 71,6 & $-29{,}8$ & 5,25 & 0,6 & 0,6 \\
           & Malla física (100~m) & --- & 76,9 & $-26{,}9$ & 0,00 & 301,6 & 79,8 \\
           & Malla HGB (100~m) & 76,9 & 76,9 & $-26{,}9$ & 0,00 & 69,3 & 27,6 \\
           & GA + HGB & 77,2 & $78{,}9 \pm 1{,}2$ & $-26{,}9$ & $-2{,}01$ & 32,9 & 31,2 \\
           & PSO + HGB & 77,2 & $78{,}0 \pm 2{,}3$ & $-27{,}0$ & $-1{,}14$ & 41,1 & 38,9 \\
        \bottomrule
    \end{tabular}

    \smallskip
    \parbox{0.95\textwidth}{\footnotesize $C$ física y $M_{\min}$ se calcularon con ITM desde 1~km y Bullington por debajo. La malla HGB evalúa la misma malla con el sustituto y reevalúa su mejor celda con la referencia física. Para GA y PSO se indica la media de diez corridas, con la desviación estándar de $C$ física en pp. $\Delta$ es la cobertura de la malla física menos la cobertura del método. La CPU equivalente es el costo estimado de los enlaces de una corrida en un núcleo. La duración de cada malla se midió una vez y se reutilizó para ambos SF. Las demás duraciones se estimaron para ejecuciones aisladas.}
\end{table*}
```

---

## 4. Costo del modelo físico

Reemplaza desde `\subsection{Costo del modelo físico}` hasta antes de `\subsection{Conjunto de datos sintético}`.

```latex
\subsection{Costo del modelo físico}

En el equipo del proyecto, un Intel Core i7-13700H, el método de Bullington evaluó por lotes los 795\,244 enlaces de las dos zonas en 69,2~s. En una muestra de 1000 enlaces de 1~km o más, con un solo hilo, el ITM tardó 0,46~ms por enlace. La extracción del perfil y el cálculo de los descriptores con Bullington tomaron 0,084~ms y la evaluación completa con el sustituto, 0,105~ms por enlace. El sustituto requiere así 4,4 veces menos tiempo por enlace que el ITM, y Bullington 5,5 veces menos. Cerca del 80~\% del tiempo del sustituto corresponde a extraer el perfil y sus descriptores, un paso que también necesita el modelo físico, lo que acota el ahorro posible. Con seis procesos se generaron las etiquetas mixtas de Llano Grande en 14~s y las de Los Santos norte en 16~s~\cite{artefactos2026}.

```

---

## 5. Conjunto de datos sintético

Reemplaza desde `\subsection{Conjunto de datos sintético}` hasta antes de `\subsection{Modelo sustituto}`.

```latex
\subsection{Conjunto de datos sintético}

El conjunto etiquetado corregido tiene 100\,000 pares de Llano Grande: 60\,541 de 1~km o más, calculados con el ITM, y 39\,459 más cortos, calculados con Bullington. El 19,8~\% tiene línea de vista. La pérdida mediana es de 138,5~dB, con percentiles 5 y 95 de 78,5 y 179,4~dB. La Tabla~\ref{tab:etiquetas} y la Fig.~\ref{fig:etiquetas} muestran la pérdida por distancia. En los enlaces de 1~km o más, el ITM da en mediana 13,2~dB más que Bullington. Las medianas son 126,9~dB entre 0,9 y 1~km y 140,2~dB entre 1 y 1,1~km. Los dos intervalos contienen enlaces distintos, calculados con Bullington e ITM, respectivamente. Variar $N_0$ en $\pm 10$ unidades cambió la pérdida en menos de 0,15~dB en el 95~\% de 300 enlaces de prueba.

En el 92,6~\% de los enlaces calculados con el ITM, el modelo emite el aviso~3 por una combinación de parámetros fuera de rango~\cite{hufford1982itm}. Prácticamente todos esos avisos se deben a que el horizonte de radio de alguna antena queda a menos del 10~\% de la distancia de horizonte sobre terreno liso; en el 46,0~\% de los enlaces, además, el ángulo de horizonte supera 0,2~rad. Los resultados por tramo se conservan junto con las etiquetas~\cite{artefactos2026}.

En los 2000 enlaces del contraste con SPLAT!, la diferencia absoluta media entre las dos implementaciones fue de 0,000174~dB y la máxima de 0,00221~dB. Los códigos de aviso coincidieron en todos los casos~\cite{artefactos2026}.

```

---

## 6. Modelo sustituto

Reemplaza desde `\subsection{Modelo sustituto}` hasta antes de `\subsection{Optimización}`.

```latex
\subsection{Modelo sustituto}

Con las etiquetas preliminares de Bullington y las alturas de la Tabla~\ref{tab:parametros}, un Gradient Boosting sin ajustar, con la configuración de~\cite{rojas2026recopilacion}, obtuvo un RMSE de 2,41~$\pm$~0,17~dB en la validación por cuadrantes, frente a 15,8~$\pm$~1,1~dB del modelo log-distancia. La Tabla~\ref{tab:sustituto} presenta la comparación con las etiquetas mixtas del estudio. Con ellas, el HGB obtuvo un RMSE de 3,18~dB y un MAE de 2,01~dB. El RMSE fue de 1,31~dB en los enlaces de Bullington y de 3,94~dB en los del ITM. En Los Santos norte fue de 3,54~dB~\cite{artefactos2026}. El error no se explica por el aviso~3: fue de 3,93~dB en los enlaces con aviso y de 4,17~dB en los que no lo tienen. Sin los descriptores del perfil, con solo distancia, desnivel y altura de antena, ningún modelo bajó de unos 20~dB, el error de log-distancia.

En la curva de aprendizaje, el RMSE medio pasó de 3,775~dB con 2000 pares de entrenamiento a 3,252~dB con 40\,000 y a 3,227~dB con todos los pares disponibles por pliegue (74\,156 a 76\,365). La última ampliación redujo el RMSE en 0,025~dB~\cite{artefactos2026}.

```

---

## 7. Optimización

Reemplaza desde `\subsection{Optimización}` hasta antes de las líneas de comentario `% ====` que preceden a `\section{Discusión}`.

```latex
\subsection{Optimización}

Con 5~dB de margen, el PSO alcanzó un 59,0~\% de cobertura media con SF7, frente al 51,5~\% de la selección manual y al 60,5~\% de la malla. Con SF12, los valores fueron 78,9~\% para el GA, 71,6~\% para la selección manual y 76,9~\% para la malla (Tabla~\ref{tab:ubicacion}). Al evaluar la misma malla de 100~m con el HGB en lugar de la referencia física se eligió la misma celda en cinco de los seis escenarios, con el 23~\% de la CPU equivalente (69,3~s frente a 301,6~s). La excepción fue SF12 con $M_{\text{seg}} = 0$~dB, donde la celda elegida por el HGB cubrió 4,6~pp menos; con ese umbral, de 154~dB, la decisión depende de enlaces largos, donde el sustituto tiene su mayor error. En las corridas de GA y PSO, la cobertura predicha por el HGB difirió de la reevaluada con la referencia física entre $-2{,}5$ y $+3{,}7$~pp, con una diferencia absoluta media de 1,3~pp~\cite{artefactos2026}.

Al aumentar $M_{\text{seg}}$ de 0 a 10~dB, la mayor cobertura media entre GA y PSO pasó de 67,3 a 52,6~\% con SF7 y de 81,1 a 72,0~\% con SF12 (Fig.~\ref{fig:sensibilidad}). La diferencia entre la mayor cobertura media de los dos algoritmos y la cobertura de la selección manual varió de 1,8 a 8,4~pp en los seis escenarios. La brecha respecto a la malla varió entre $-2{,}0$ y $+3{,}5$~pp. El costo medio de una corrida de ese algoritmo representó entre el 10,2 y el 14,3~\% de la CPU equivalente de la malla. Evaluar las 202\,500 celdas a 10~m requeriría 65\,610\,000 enlaces, con un costo proyectado de 8,4~h de CPU con el ITM y de 1,9~h con el sustituto~\cite{artefactos2026}.

Con SF12 y margen de 5~dB, la mejor corrida del GA situó el gateway en (509\,077~m~E, 1\,098\,961~m~N, CRTM05), a 2293~m de altitud y a 22~m del mejor emplazamiento de la malla de 100~m (Fig.~\ref{fig:mapacobertura}). Con la antena a 4~m se cubrieron 258 de los 324 dispositivos (79,6~\%). En esa celda, las otras cinco alturas ensayadas, de 6 a 30~m, dieron coberturas entre 76,9 y 77,5~\%~\cite{artefactos2026}.

En Los Santos norte, con 5~dB de margen y SF7, la mayor cobertura media de las metaheurísticas fue de 40,1~\% (GA), frente al 41,7~\% de la selección manual y al 37,7~\% de la malla de 100~m. Con SF12, los valores respectivos fueron 58,1~\% (PSO), 58,3~\% y 60,2~\%. Con la malla de 100~m, el HGB eligió la misma celda que la referencia física con SF7 y una celda con 1,9~pp menos de cobertura con SF12~\cite{artefactos2026}.

```

---

## 8. Discusión

Reemplaza desde `\section{Discusión}` hasta antes de `\section{Conclusiones}`.

```latex
\section{Discusión}
\label{sec:discusion}

A partir del relieve y de las pérdidas simuladas se entrenó un sustituto para buscar emplazamientos en Llano Grande. GA y PSO superaron en cobertura media a la selección manual en los seis escenarios. Una corrida del algoritmo con mayor cobertura media consumió entre el 10,2 y el 14,3~\% de la CPU equivalente de la malla de 100~m. En Los Santos norte, la selección manual superó a ambos algoritmos en cobertura media.

La resolución espacial ayuda a explicar por qué algunas corridas superaron la referencia de la malla. Con SF12 y 5~dB de margen, el mejor punto del GA quedó a 22~m del mejor punto de la malla y cubrió en la simulación nueve dispositivos más. La búsqueda a 10~m alcanzó puntos intermedios, aunque solo examinó una fracción de las celdas. La mejor ubicación de toda $\Omega$ sigue sin conocerse. Ese emplazamiento ofrece una alternativa concreta para la prueba de campo en el Living Lab.

El ahorro depende del costo por enlace y del número de celdas visitadas. Santana et al.\ también redujeron el tiempo de planificación al combinar un sustituto con un algoritmo genético para ubicar puntos de acceso 5G en edificios~\cite{santana2022indoor}. Aquí, predecir la pérdida de un enlace de al menos 1~km requirió cerca de la cuarta parte del tiempo del ITM. Esa razón se midió frente a \texttt{itmlogic}, escrita en Python sin compilar; frente a una implementación compilada del ITM, el ahorro sería menor. La estimación por corrida incluye la búsqueda y su comprobación final. Evaluar ambos algoritmos con diez semillas, como se hizo para cuantificar su variabilidad, exige sumar el costo de esas repeticiones.

La evidencia de que el sustituto sirve para decidir no depende solo de su RMSE: con la misma malla eligió la misma celda que la referencia física en cinco de seis escenarios de Llano Grande, y la única discrepancia ocurrió con el umbral que más depende de los enlaces largos. Las limitaciones de la validación espacial afectan tanto al error como a la comparación de ubicaciones. El HGB superó en 0,18~dB el criterio de RMSE del proyecto. Los mismos cuatro cuadrantes de Llano Grande sirvieron para ajustar el modelo y estimar ese error de desarrollo. En Los Santos norte, con un RMSE de 3,54~dB, la búsqueda perdió la ventaja en cobertura media. Una sola zona externa limita la generalización a otros relieves.

La simulación tiene también límites físicos. Las dos implementaciones del ITM dieron predicciones muy próximas y coincidieron en el aviso por parámetros fuera de rango que afectó al 92,6~\% de sus enlaces~\cite{hufford1982itm}. El sustituto aprende también esas predicciones. Además, el MDE representa el terreno desnudo. Rivera Guzmán et al.\ documentaron obstrucciones por casas, árboles y cultivos en enlaces LoRa de una zona agrícola andina~\cite{riveraguzman2022lora}. La cobertura efectiva en parcelas del Living Lab queda pendiente de comprobación.

```

---

## 9. Conclusiones

Reemplaza desde `\section{Conclusiones}` hasta antes de `\section*{Agradecimientos}`.

```latex
\section{Conclusiones}

En las condiciones simuladas de Llano Grande, la búsqueda guiada por el sustituto permitió ampliar la cobertura respecto a la selección manual con un costo por corrida inferior al de recorrer la malla de referencia. Con SF12 y 5~dB de margen, el GA alcanzó un 78,9~\% de cobertura media, frente al 71,6~\% de la selección manual. El sustituto reprodujo la decisión del modelo físico: con la misma malla eligió la misma ubicación en cinco de seis escenarios, con 4,4 veces menos tiempo por enlace. En Los Santos norte, los resultados respaldan conservar la alternativa manual al evaluar una zona nueva.

El siguiente paso es contrastar en el Living Lab la potencia recibida y la recepción de paquetes desde el emplazamiento propuesto y desde el de referencia manual. Para ajustar la simulación al uso agrícola, se propone delimitar el polígono específico de la zona de estudio dentro del recuadro, ubicar los dispositivos en cultivos y pastos identificados por el IGN e incorporar la atenuación por vegetación.

```
