# Malla facial en dos estilos, realista y estilizado, con las 52 formas ARKit (Decisión 95)

**Fecha:** 2026-12-05 · **Estado:** PROPUESTA. Solo la parte determinista está construida; ver §6.

> **Actualización (Decisión 96, 2026-12-05).** Mariano respondió: "hacelo vos con ejemplos fiables de internet; las
> expresiones, con mocap en Blender". Quedó hecho así:
>
> - **Fuente:** ICT-FaceKit, ICT Face Model Light (USC ICT, licencia **MIT**). Es un escaneo light-stage con topología
>   de 26 719 vértices y 53 expresiones escaneadas con nombres ARKit. Reemplaza a la grilla, que queda solo como Q0.
> - **Realista:** el neutro de ICT llevado a la altura de cabeza de Drillis.
> - **Estilizado:** el realista, deformado en las direcciones del esquema infantil (Glocker et al. 2009). Las magnitudes
>   son ASSUMED y te corresponde ajustarlas.
> - **Formas:** 51 de las 52 (falta `tongueOut`: no está en ICT ni en la salida de MediaPipe); 20 en Juego.
> - **Expresiones:** vienen de la captura facial (`ce-face-capture-1`, desde MediaPipe Face Landmarker), que se keyea en
>   Blender.
> - **RG-6 sobre la malla:** Juego PASS; Cine FAIL 51/52, registrado como xfail estricto.
> - Las GLB quedan fuera del repo. Ver `assets/anatomy/face/README.md` y la Decisión 96.
> - **Decisión 97:**
>   - `tongueOut` modelado a mano como PLACEHOLDER: Cine queda en 52/52 PASS;
>   - captura MediaPipe instalada (Apache 2.0);
>   - LOD1 de juego de 8 301 vértices: dos cabezas cuestan unos 1,4 ms en la GT 740M;
>   - las magnitudes del estilizado siguen siendo ASSUMED.
>
> Las §3 a §8 de abajo quedan como registro de la propuesta original.

**Pedido de Mariano:** "quiero los dos estilos para usar uno y tambien el otro en diferentes producciones".

**Reglas de este trabajo:**

- nada canónico cambia: ni datos, ni huellas, ni rig, ni gameplay;
- no hay descargas;
- no se inventan datos;
- cada medida lleva su procedencia.

## 1. La idea en una frase

Los dos estilos son **dos posiciones neutras de la misma malla**. Tienen los mismos vértices, en el mismo orden, con los
mismos triángulos y los mismos grupos. Se cumplen tres cosas:

- **las formas se transfieren:** una forma ARKit es un desplazamiento por vértice. Si se esculpe en un estilo, se puede
  copiar al otro como punto de partida;
- **el motor no se entera:** el rig facial (`domain/rigging/face.py`), los clips y el juego usan los nombres de las formas
  y los grupos de vértices, nunca el estilo;
- **cada producción elige su cabeza** cargando un manifiesto u otro: `proxy_face_base_realistic` o
  `proxy_face_base_stylized` hoy, y las mallas esculpidas mañana.

## 2. Contrato común a los dos estilos

| Parte del contrato | Qué fija | Dónde está |
|--------------------|----------|------------|
| Topología | Cantidad de vértices, orden y triángulos, idénticos entre estilos | `assets/anatomy/proxies/FACE_TOPOLOGY.json`; test `test_both_styles_share_the_topology` |
| Grupos de vértices | Nueve grupos exclusivos (`eye_l`, `eye_r`, `brow_l`, `brow_r`, `nose`, `mouth`, `jaw`, `cheek_l`, `cheek_r`), con los mismos índices en los dos estilos | `face_base.regions`; `FACE_TOPOLOGY.json` |
| Nombres de las formas | Las 52 de ARKit, con su ortografía exacta (`ARKIT_52`) | `domain/rigging/face.py` (contrato vigente) |
| Subconjunto de juego | Las 20 de `GAME_FACE_SHAPES`, aprobadas tras la medición en la GT 740M | Ídem |
| Marco | Z arriba, −Y adelante, metros, izquierda = +X | Invariante 2 de `AGENTS.md` |
| Manifiesto | Decisión 90: capa `skin`, `quality_level`, `licence_terms`, `template` | `domain/assets/manifest.py` |

**Regla para las mallas esculpidas.** Una cabeza nueva, de cualquier estilo, entra solo si cumple dos condiciones:

1. tiene **la misma topología que su par** del otro estilo: misma cantidad de vértices y mismos triángulos;
2. sus formas usan **exactamente** los nombres de `ARKIT_52`.

Si las dos cabezas vienen de fuentes distintas, una se retopologiza sobre la otra antes de entrar (proyección o
*wrap*). No se aceptan dos topologías.

**Advertencia honesta.** La topología de hoy es una grilla de latitud y longitud: 866 vértices y 1728 triángulos. Sirve
para fijar el contrato y probar el circuito. **No alcanza para esculpir las 52 formas.** Una cara que parpadea y habla
necesita bucles concéntricos alrededor de ojos y boca, y una densidad mayor, del orden de miles de vértices. Por lo tanto:

- la primera malla esculpida **reemplaza** la topología de la grilla, en los dos estilos a la vez;
- `FACE_TOPOLOGY.json` se regenera desde esa malla;
- el contrato no cambia: misma topología para los dos estilos y los mismos nombres.

## 3. Opciones de fuente y licencia por estilo

No se descargó ni se compró nada. Las condiciones de licencia de terceros que figuran abajo son **a verificar** antes de
elegir; no se leyeron licencias para este documento. La compuerta de licencias de la Decisión 90 bloquea en el juego
todo asset no comercial o de uso interno, así que eso decide qué opciones sirven para el juego.

| Opción | Realista | Estilizado | Licencia | Comentario |
|--------|----------|------------|----------|------------|
| **A. Modelado propio** en Blender 3.6: una sola topología, esculpida dos veces | Sí | Sí | Del proyecto (`project-generated`); pasa la compuerta | Es la única opción que garantiza la misma topología sin retopología. Mariano es ilustrador: el estilizado puede salir de su cuaderno |
| B. Cabeza base de un generador paramétrico abierto (por ejemplo, la familia MakeHuman) | Sí | Parcial: el estilo se esculpe encima | A verificar: licencia de la malla base y de las formas | Habría que agregar las 52 formas o retopologizar |
| C. Cabeza comercial con las 52 formas ARKit ya hechas (*marketplace*) | Sí | Según el producto | Por producto: hay que leer si permite juego, cine y redistribución | Rápido, pero las dos cabezas casi nunca comparten topología: una se adapta sobre la otra |
| D. Modelos de investigación (por ejemplo, modelos faciales paramétricos académicos) | Sí | No | Suelen ser **no comerciales**: los bloquea la compuerta para el juego | Solo como referencia o para Q3 interno, si la licencia lo permite |
| E. Herramientas de humanos digitales atadas a un motor | Sí | No | A verificar: suelen restringir el uso fuera de su motor | Probablemente incompatibles con Godot y Blender; no se recomienda sin leer el EULA |

**Recomendación:** la opción **A**.

1. Primero se modela la topología con bucles de ojos y boca, una sola vez.
2. Después se esculpe el neutro realista, guiado por las medidas de ANSUR que ya están en `face_base.py`.
3. El estilizado sale del realista, deformado según los dibujos de Mariano.
4. Las 52 formas se esculpen sobre el realista y se transfieren al estilizado como punto de partida.

## 4. Niveles Q: Juego y Cine

| Nivel | Uso | Cara | Formas |
|-------|-----|------|--------|
| Q0 proxy | Gameplay, colisión, prueba del circuito | Las dos cabezas neutras de hoy (grilla) | Ninguna |
| Q1 **Juego** | Godot, GT 740M | Malla esculpida, densidad de juego (presupuesto de vértices a medir, A12) | Las 20 de `GAME_FACE_SHAPES` (≤ 20, RG-6 juego) |
| Q2 trabajo | Animación en Blender | Igual que Q3 sin subdivisión | Las 52 |
| Q3 **Cine** | Render | La misma malla con subdivisión | Las 52 (RG-6 cine) |

Q1 y Q3 de un mismo estilo comparten la topología base: Q3 la subdivide. Q1 lleva solo las 20 formas, que son un
subconjunto de las 52.

**Cada producción elige dos cosas por separado:** el estilo (realista o estilizado) y el nivel (Juego o Cine). Así salen
cuatro combinaciones, todas con el mismo rig y los mismos clips.

## 5. Cómo se mide RG-6 en cada estilo

Hoy RG-6 pasa **solo como contrato**: los 20 y 52 nombres existen en el código. La parte de malla no se mide porque no
hay ninguna cabeza con formas.

Medición propuesta, igual para los dos estilos:

1. **Conteo.** La malla trae exactamente las formas exigidas por su nivel: 20 en Juego y 52 en Cine. Los nombres son
   exactamente los de `GAME_FACE_SHAPES` o `ARKIT_52`; no puede haber formas sin nombre ni nombres de más.
2. **Formas vivas.** Cada forma mueve algún vértice por encima de un umbral mínimo (a fijar), así no se cuentan formas
   vacías.
3. **Localidad.** Cada forma mueve sobre todo su grupo; por ejemplo, `eyeBlinkLeft` mueve `eye_l` y `brow_l`. El
   desplazamiento fuera de su grupo queda por debajo de un umbral (a fijar).
4. **Simetría.** Los pares izquierda/derecha (`eyeBlinkLeft` y `eyeBlinkRight`, etc.) son espejo uno del otro dentro de
   una tolerancia (a fijar). Es el mismo criterio que FT-1.
5. **Paridad entre estilos.** Los dos estilos tienen el mismo conjunto de formas y la misma topología. Si uno tiene una
   forma que el otro no, falla.

Los umbrales de 2, 3 y 4 **no se fijan hoy**: se medirán sobre la primera cabeza esculpida, como se hizo con AN-1. El
test de malla de RG-6 sigue saltado hasta entonces. Es un salto explícito, no silencioso.

## 6. Qué está construido hoy y qué falta esculpir

**Construido (Decisión 95, determinista, Q0):**

- `src/character_engine/domain/assets/face_base.py`: una grilla común y dos neutros.
  - **Realista** (ESTIMATE):
    - medidas de ANSUR II (hombres de 1,75–1,85 m, n = 1814): largo y ancho de cabeza, ancho bicigomático y distancia
      interpupilar, DERIVED;
    - alturas de mentón, ojos y vértice de Drillis y Contini, PROVEN;
    - profundidad de los ojos, nariz y mentón: PLACEHOLDER.
  - **Estilizado** (ASSUMED): los parámetros son una elección de estilo y **te corresponde fijarlos**. Hoy tiene:
    - ojos 12 % más separados y más grandes;
    - nariz más chica;
    - mentón más angosto;
    - cabeza 6 % más grande.
- Las dos piezas, `proxy_face_base_realistic` y `proxy_face_base_stylized` (OBJ + manifiesto de la Decisión 90, capa
  piel, Q0), y `FACE_TOPOLOGY.json` con la topología, los grupos y los nombres de formas.
- Comprobaciones en `tests/unit/test_face_base.py`:
  - misma topología en los dos estilos;
  - mallas cerradas y con normales hacia afuera;
  - medidas del realista según las fuentes;
  - grupos idénticos, exclusivos y no vacíos;
  - contrato de nombres declarado y **sin formas generadas**;
  - procedencia en los manifiestos.
- Las 52 piezas anteriores quedaron byte a byte iguales. Ahora son 54.

**No construido, a propósito:**

- **las 52 formas:** se esculpen, no se calculan. Inventarlas haría pasar RG-6 sobre geometría falsa;
- **la topología de producción** con bucles de ojos y boca;
- **las mallas Q1 y Q3**;
- **dientes, lengua y globos oculares** como piezas propias: los globos oculares los necesitan `eyeLook*`, y los dientes
  siguen pendientes en `MODELING_INVENTORY.md`.

## 7. Esfuerzo estimado

Son estimaciones propias, sin medir, para una persona en Blender 3.6.

| Paso | Esfuerzo |
|------|----------|
| Topología de producción con bucles de ojos y boca, una sola para los dos estilos | 2–4 días |
| Neutro realista, esculpido sobre las medidas de ANSUR | 1–3 días |
| Neutro estilizado a partir del realista, según los dibujos de Mariano | 1–3 días |
| 52 formas en el realista | 4–8 días |
| Las 52 transferidas al estilizado y corregidas | 2–5 días |
| Q1 de juego (reducción, 20 formas, prueba en la GT 740M) y Q3 (subdivisión) | 1–2 días por estilo |
| Medición de RG-6 sobre malla y fijación de umbrales | 1 día |

**Total:** del orden de **2 a 5 semanas** de modelado. Con la opción C el total baja, pero queda la retopología y la
lectura de licencias.

## 8. Decisiones que necesito de Mariano

1. **Fuente:**
   - la opción A, modelado propio (recomendada);
   - o B o C, con lectura de licencias antes de cualquier descarga.
2. **Quién esculpe:**
   - Mariano, sobre todo el estilizado, porque viene de su dibujo;
   - u otra persona.
3. **Parámetros del estilizado:**
   - los de hoy son un ejemplo (ASSUMED);
   - ¿hay dibujos del cuaderno que los fijen: proporción de ojos, nariz, mentón y tamaño de cabeza?
4. **Orden de trabajo:**
   - las 20 formas de juego primero en un estilo;
   - o las 52 completas.
