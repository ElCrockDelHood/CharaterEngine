# Propuesta: tolerancias del ajuste de assets por perfil y nivel de calidad

**Estado:** recomendación APLICADA por Mariano el 2026-12-05 (enmienda 5 a la Decisión 89): los objetivos de §3 y §4 están en
`QUALITY_TOLERANCES.md` como NO VIGENTES (FT-1 a FT-3), y el largo máximo de §2 ya se mide (`long_bone_fit.maximum_length`). No
cambia ningún umbral vigente: AN-1 (RMS ≤ 4 mm por hueso) y AN-3 (media ≤ 2,5 mm,
p95 ≤ 6 mm por par) siguen como están en la Decisión 89 · **Fecha:** 2026-12-03 · Todos los valores propuestos son
**ESTIMATE**: salen de la dispersión medida y de criterio de producción, no de una norma publicada · Datos: A19, A20 (ajuste
rehecho el 2026-11-25 sobre el esqueleto actual) y A22 (medición de A32, 2026-11-05), un solo sujeto de BodyParts3D 4.0
(1,72 m) · Relacionado: `QUALITY_TOLERANCES.md`, `ASSET_MANIFEST_CONTRACT_REVIEW.md` (Decisión 90)

## Cómo se ordena

Se usan los mismos ejes de la Decisión 89. Los niveles son los del manifiesto (Decisión 90):

| Nivel | Uso | Perfil |
|-------|-----|--------|
| Q0 | proxy | no aplica: los proxies se construyen sobre el esqueleto canónico y no se ajustan |
| Q1 | juego (Godot) | **Juego** |
| Q2 | trabajo en Blender | intermedio |
| Q3 | cine (render) | **Cine** |

Una sola regla de fondo: **el ajuste nunca mueve articulaciones canónicas** (Decisión 16). Las tolerancias miden cuánto se
deforma o se aparta el asset para calzar en el esqueleto, no al revés.

## 1. RMS de anclas por hueso (AN-1)

**Qué mide:** el error que queda entre las anclas del asset (centro de la cabeza femoral, epicóndilos, etc.) y sus objetivos
en el esqueleto, después del registro rígido con escala.

**Medido (12 lados de hueso, mm):** fémur 2,31 / 1,33 · tibia 3,68 / 2,99 · peroné 0,22 / 0,05 · húmero 3,12 / 2,91 · radio
3,08 / **3,99** · cúbito 1,04 / 0,63 (izquierdo / derecho). Mediana 2,6 mm.

| Nivel | Umbral propuesto | Pasan hoy | No pasan |
|-------|------------------|-----------|----------|
| Q1 juego | ≤ 4 mm (el vigente) | 12 de 12 | — (radio D a 0,01 mm del límite) |
| Q2 trabajo | ≤ 3 mm | 8 de 12 (la tibia D pasa por 0,01: 2,99) | tibia I (3,68), húmero I (3,12), radio I (3,08), radio D (3,99) |
| Q3 cine | ≤ 2 mm (el objetivo no vigente de AN-1) | 5 de 12 | fémur I, tibia I y D, húmero I y D, radio I y D |

**Riesgo:** el radio derecho pasa el límite vigente por **0,01 mm**, y una malla más fina o un redondeo distinto puede
hacerlo fallar. Antes de endurecer nada hace falta la medición con los epicóndilos canónicos medidos (§8.4 de la propuesta
de ajuste), porque hoy parte del error viene de objetivos derivados, no medidos.

## 2. Longitud frente a referencia poblacional (AN-2, objetivo no vigente)

**Qué mide:** el largo del hueso ajustado frente al largo esperado para la estatura, según la regresión de Trotter y Gleser
(1952), que es PROVEN.

**Medido:** −8,8 % a +12,6 % (fémur −5,0 / −5,1; tibia +12,1 / +12,6; peroné +8,2 / +8,6; húmero +2,0 / +2,2; radio −4,0 / −4,2;
cúbito −8,4 / −8,8). **No es comparable todavía.** Trotter mide el *largo máximo* del hueso, y el ajuste mide el largo a
lo largo del eje entre articulaciones, que es otra definición.

| Nivel | Umbral propuesto | Estado |
|-------|------------------|--------|
| Q1 juego | ≤ 5 % | se juzga recién cuando exista la medición de largo máximo |
| Q3 cine | ≤ 3 % | ídem |

Busscher et al. 2010 (CC BY-NC) queda **solo como contraste citado** para la columna. No es fuente de ningún umbral ni
valor, por su restricción no comercial.

## 3. Simetría espejo

Hay dos medidas distintas, y conviene separarlas:

- **La malla de referencia cruda** (AN-3, vigente): todos los huesos largos pasan. La p95 máxima es 5,87 mm (radio).
- **El asset ya ajustado**, izquierdo espejado contra derecho: el ajuste *agrega* asimetría, porque cada lado se escala y
  rota por separado.

| Hueso | Cruda: media / p95 (mm) | Ajustada: media / p95 (mm) |
|-------|-------------------------|----------------------------|
| Fémur | 1,91 / 5,46 | 2,26 / 5,61 |
| Tibia | 2,03 / 5,84 | **5,18 / 10,80** |
| Peroné | 1,82 / 5,24 | 2,44 / 5,77 |
| Húmero | 1,07 / 3,38 | 1,37 / 4,03 |
| Radio | 2,02 / 5,87 | 2,38 / 6,68 |
| Cúbito | 1,63 / 5,30 | 2,32 / 6,12 |

**Propuesta: una tolerancia nueva, "simetría del asset ajustado".**

| Nivel | Umbral propuesto | Pasan hoy | No pasan |
|-------|------------------|-----------|----------|
| Q1 juego | media ≤ 3 mm y p95 ≤ 8 mm | 5 de 6 | tibia (5,18 / 10,80) |
| Q3 cine | media ≤ 2,5 mm y p95 ≤ 6 mm (igual que AN-3) | 3 de 6 | tibia, radio (p95 6,68), cúbito (p95 6,12) |

La tibia falla por lo de la sección 4: sus dos lados se escalan un 19 % y se rotan distinto (roll 4,6° contra 3,0°).

## 4. Desviación de forma

**Qué mide:** cuánto hay que deformar el asset para que calce. Son tres indicadores, todos medidos en A20 y A22.

**4a. Escala del ajuste**, descontada la diferencia de estatura (×1,0468, de 1,72 m a 1,80 m):

| Hueso | Escala del ajuste | Descontada la estatura | Desvío |
|-------|-------------------|------------------------|--------|
| Fémur | 1,013 / 1,012 | 0,968 / 0,967 | −3 % |
| Tibia | 1,187 / 1,191 | 1,134 / 1,138 | **+14 %** |
| Peroné | 1,136 / 1,140 | 1,085 / 1,089 | +9 % |
| Húmero | 1,172 / 1,174 | 1,120 / 1,121 | **+12 %** |
| Radio | 1,079 / 1,078 | 1,031 / 1,030 | +3 % |
| Cúbito | 1,028 / 1,024 | 0,982 / 0,978 | −2 % |

**Lectura:** la tibia y el húmero del sujeto son proporcionalmente más cortos que los segmentos de Drillis y Contini que usa
el esqueleto canónico. Es una diferencia de proporciones del sujeto, no un error del ajuste. Igual importa: estirar un hueso
un 14 % deforma su forma, por ejemplo el grosor relativo de la diáfisis.

| Nivel | Umbral propuesto | Pasan hoy | No pasan |
|-------|------------------|-----------|----------|
| Q1 juego | desvío ≤ 10 % | 4 de 6 | tibia, húmero |
| Q3 cine | desvío ≤ 5 % | 3 de 6 | tibia, húmero, peroné |

**4b. Roll (giro sobre el eje del hueso):** es 0° en todos los huesos, salvo la tibia, que da 4,6° y 3,0°.

| Nivel | Umbral propuesto | Estado hoy |
|-------|------------------|------------|
| Q1 juego | ≤ 5° | pasan todos |
| Q3 cine | ≤ 2° | falla la tibia |

**4c. Ubicación por región en el esqueleto completo (A22):** la mediana del centroide al segmento va de 6 mm en el cráneo a
97 mm en la mano y 90 mm en el pie. La mano y el pie miden **la pose del sujeto, no un error** (A29). **No propongo umbral**
hasta tener una medida con la pose normalizada. Usarla hoy castigaría la postura del sujeto.

## 5. Qué asset real haría falta para validarlas

1. **Un segundo sujeto o un modelo estadístico de forma**, por hueso y con licencia que permita uso comercial. Con un solo
   sujeto no se distingue el error del ajuste de la anatomía individual. Haría falta para §1, §3 y §4: la tibia y el húmero,
   ¿son cortos en este sujeto o en la población? Toda descarga requiere tu OK, archivo por archivo (Decisión 46), y su
   manifiesto con `licence_terms` (Decisión 90).
2. **La medición de largo máximo** en el ajuste F2, para que §2 se pueda juzgar contra Trotter con la misma definición. Es
   código propio y no necesita ninguna descarga.
3. **Epicóndilos canónicos medidos**, para que §1 deje de usar objetivos derivados.
4. **Una medida de A22 con la pose normalizada** (A29), para poder fijar §4c.

## Recomendación

1. **Mantener el AN-1 vigente (≤ 4 mm) como umbral de Q1 juego**, y ver primero el margen del radio derecho. Si se confirma
   con epicóndilos medidos, adoptar Q2 ≤ 3 mm y Q3 ≤ 2 mm como objetivos.
2. **Agregar "simetría del asset ajustado"** (Q1: media ≤ 3 mm, p95 ≤ 8 mm; Q3: igual que AN-3) y **la escala descontada la
   estatura** (Q1 ≤ 10 %, Q3 ≤ 5 %) como objetivos **no vigentes**. Hoy la tibia y el húmero no los cumplirían, por una
   razón conocida: las proporciones del sujeto frente a Drillis.
3. **No fijar todavía** la longitud (§2) ni la ubicación por región (§4c): primero hace falta medirlas con la definición
   correcta.
4. El próximo paso útil es **la medición de largo máximo** (código propio, sin descargas). Lo siguiente es elegir con vos
   una fuente de un segundo sujeto, con licencia comercial.
