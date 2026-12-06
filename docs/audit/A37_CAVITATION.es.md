# A37 — Cavitación: cavidad temporal de un proyectil y cavitación por tensión

Estado: ESTIMATE / ASSUMED, aditivo y opcional (Decisión 100). Código: `domain/materials/cavitation.py` (datos por
material), `domain/materials/organs.py` (materiales por órgano), `domain/physics/cavitation.py` (modelos),
`domain/physics/cavity_event.py` (evento animable `ce-cavity/1`), `scripts/cavity_events_demo.py` y
`runtime/blender/ce_cavity_event.py` (importador de Blender); tests: `tests/unit/test_cavitation.py` (20) y
`tests/unit/test_cavity_event.py` (12). Inglés: `A37_CAVITATION.md`. Por qué: el dueño pidió efectos de cavitación en todos los materiales donde sea físicamente
posible. No cambia nada existente: `catalog.py`, `cut.py`, `blunt.py`, `strike_model.py`, `head_kinematics.py`, la
tabla de gameplay y todos los resultados anteriores quedan igual.

**No se leyó ninguna fuente en esta pasada.** Las fórmulas salen de balances de energía y de incompresibilidad
(DERIVED); los parámetros de material son ASSUMED o ESTIMATE, con rango, y su único ancla es el tamaño típico de las
cavidades temporales en gelatina balística, recordado y no releído. El resultado es un orden de magnitud plausible,
no una predicción balística.

## Qué es "cavitación" acá

Se llaman así dos fenómenos distintos. Un material puede admitir uno, los dos o ninguno.

1. **Cavidad temporal.** Un proyectil rápido empuja el tejido hacia los costados; durante unos milisegundos se abre
   una cavidad mucho más ancha que el proyectil, que después se cierra. Necesita un material que fluya o se estire y
   vuelva: tejido blando hidratado y líquidos.
2. **Cavitación por tensión** (la cavitación propiamente dicha). La presión absoluta dentro de un líquido, o de un
   sólido blando lleno de agua, baja tanto que se abre un hueco. Necesita una fase líquida continua.

## Respuesta por material

`v*` es la velocidad a partir de la cual el tejido se daña más allá del canal del proyectil (esfera, `C_d` 0,45; entre
paréntesis para un filo o un puño, `C_d` 1). El umbral de tensión es la caída de presión que hace falta.

| Material | Cavidad temporal | `v*` (m/s) | Qué le pasa al estirarse | Cavitación por tensión (umbral) |
|---|---|---|---|---|
| Piel | sí | 116 (78) | se parte en estrella si se pasa | sí (≈ 930 kPa, muy rígida) |
| Grasa | sí | 35 (23) | moretón | sí (≈ 98 kPa) |
| Músculo | sí | 79 (53) | moretón: se abre entre fibras y vuelve | sí (≈ 137 kPa) |
| Tendón / fascia | arrastrado por el músculo | 65 (44) | se rompe con poco estiramiento | no |
| Cerebro | sí, encerrada por el cráneo | 16 (11) | se desgarra | sí (≈ 98 kPa) |
| Pulmón | sí, chica | 97 (65) | moretón | no |
| Órgano macizo (hígado, bazo, riñón) | sí | 24 (16) | se desgarra | sí (≈ 103 kPa) |
| Víscera hueca (intestino, vejiga) | sí | 45 (30) | moretón | sí si tiene líquido (≈ 112 kPa) |
| Sangre, líquido cefalorraquídeo | sí | no aplica | un líquido no se rompe: carga la pared que lo contiene | sí (≈ 95 kPa) |
| Hueso cortical | no | | | no |
| Acero | no | | | no |
| Paño de lana, chaleco acolchado | no | | | no |
| Aire | no | | | no |

Por qué no en los que no:

- **Hueso cortical.** Es un sólido mineralizado y frágil: se rompe con una deformación de pocos por ciento, así que no
  puede estirarse y volver, y no tiene fase líquida continua. Su resistencia está órdenes de magnitud por encima de
  cualquier tensión que aparece acá. La energía de un proyectil se va en fractura y en esquirlas (A33 las describe
  para golpes; para proyectiles no está modelado). La médula y el hueso esponjoso sí tienen líquido y pueden reventar
  un hueso largo por presión: no modelado.
- **Acero.** Es un metal cristalino: un agujero en acero es deformación plástica permanente, no una cavidad que se
  abre y se cierra. Recién se comporta como fluido por encima de 1 km/s aproximadamente, muy lejos de cualquier arma
  de este motor.
- **Paño y chaleco acolchado.** Son fibras secas y aire. No hay líquido que cavite ni material que fluya hacia los
  costados; solo frenan al proyectil.
- **Aire.** Un gas no tiene fase líquida que romper.
- **Tendón, cavitación por tensión.** Su límite elástico de cavitación (`5E/6`, del orden de 1 GPa) está muy por
  encima de su resistencia a la tracción: las fibras se cortan mucho antes de que pueda abrirse un hueco.
- **Pulmón, cavitación por tensión.** Es una espuma llena de aire: si baja la presión, el gas que ya está se expande.
  Su baja densidad además hace chica la cavidad temporal, que es la razón física por la que el pulmón tolera mejor un
  balazo que el hígado.

El catálogo tiene un solo material `VISCERA` (mezcla de tórax dominada por pulmón). Como la cavitación depende de qué
hay realmente en la cavidad, se resuelve por región con los materiales de `organs.py`: cabeza = cerebro, tórax = pulmón, abdomen y pelvis =
víscera hueca (se puede forzar hígado con `viscera=SOLID_ORGAN`).

## Modelos

1. **Cavidad temporal** (`temporary_cavity_through`). El proyectil (masa `m`, área `A = π r_p²`, arrastre `C_d`)
   cruza la cápsula por capas a lo largo de un diámetro. En cada medio la fuerza que lo frena tiene la forma clásica
   de Poncelet, `F = A (½ ρ C_d v² + σ)`: el término de inercia tira el medio hacia los costados (esa es la energía
   de la cavidad temporal) y el término de resistencia `σ` aplasta el canal permanente (`crush_stress` del catálogo;
   para hueso 150 MPa ASSUMED). Por unidad de camino, la energía radial abre una cavidad de radio `R` contra
   `p_c = p_ambiente + cavity_strength`:

   `R = r_p · √(1 + C_d ρ v² / (2 p_c))`

   El tejido que estaba a un radio `r0` queda con un estiramiento circunferencial `λ = √(1 + (R² − r_p²) / r0²)`
   (incompresible). Supera el estiramiento de falla `λ_f` del medio dentro de `r_d = √((R² − r_p²) / (λ_f² − 1))`:
   ese anillo queda con moretón donde el tejido vuelve (músculo, pulmón) o desgarrado donde no (cerebro, hígado).
   La sección de la cavidad se promedia a lo largo del camino sobre ± su propio radio (regla ASSUMED), así una capa
   fina toma la cavidad de lo que la rodea. Una capa más fina que el proyectil es una *lámina*: su rotura se informa
   en su fila pero no cuenta como volumen de herida.
2. **Cavidad encerrada** (cráneo). El cerebro es casi incompresible y el cráneo es una caja rígida cerrada: la
   cavidad no puede abrirse y la energía radial comprime el contenido, `Δp = √(2 K E_r / V)`. El cráneo estalla si
   `Δp` supera `2 t σ_t / r`. Es una cota superior: los orificios y el foramen magno ventean y eso no está modelado.
3. **Cavitación por tensión** (`tension_threshold_pa`, `contrecoup`). Un líquido con núcleos cavita cuando la presión
   absoluta llega a su presión de vapor: una caída de `p_ambiente − p_v` (≈ 95 kPa a 37 °C). Un sólido blando suma
   su límite elástico `5E/6` (resultado de Gent y Lindley 1959 para un sólido neo-Hookeano, citado de memoria). En
   una cabeza con aceleración lineal `a`, la presión del contenido varía `ρ a L` a lo largo del golpe; del lado
   opuesto cae `f ρ a L` (`f` = 0,5 ASSUMED). `contrecoup` compara esa caída con el umbral. Es un aviso de *inicio
   posible*, no una probabilidad de lesión: el inicio real depende de los núcleos y de cuánto dura la tensión.

## Resultados

**Armas de mano.** Por debajo de 30 m/s (más rápido que cualquier filo o puño de las tablas de movimientos) no se pasa
el umbral de piel, músculo ni tendón. Donde se pasa (grasa, órganos) la zona es del orden del espesor de la hoja:
alrededor de una hoja de 4 mm, menos de 1 mm en grasa y menos de 4 mm en cerebro. Conclusión: los cortes y los golpes no necesitan cavitación y sus modelos
quedan como están; este modelo es para proyectiles. Tiene test.

**Bala de mosquete** (plomo, 17,5 mm, 31,8 g; 400 m/s = 2546 J cerca de la boca, 150 m/s = 358 J ya frenada):

| Zona | Velocidad | Deja en el cuerpo | Sale | Cavidad temporal (radio) | Moretón / desgarro (radio) | Nota |
|---|---|---|---|---|---|---|
| Cabeza | 400 m/s | 1557 J | sí | 9,5 cm (más ancha que el cráneo) | desgarro en todo el cerebro | el cráneo estalla: 50 MPa contra 16 MPa |
| Cabeza | 150 m/s | 358 J | no, queda en el hueso opuesto | 2,9 cm | desgarro 4,1 cm | el cráneo aguanta: 11 MPa |
| Tórax | 400 m/s | 1641 J | sí | 7,2 cm | moretón 4,9 cm | pulmón: moretón, no desgarro |
| Abdomen (intestino) | 400 m/s | 1497 J | sí | 9,4 cm | moretón 6,9 cm | |
| Abdomen (hígado) | 400 m/s | | sí | | desgarro 11,5 cm | el órgano entero |
| Muslo | 400 m/s | 1952 J | sí | 5,9 cm | moretón 3,4 cm | |
| Muslo | 150 m/s | 358 J | no, queda en el fémur | 3,2 cm | moretón 1,8 cm | |
| Antebrazo | 400 m/s | 1176 J | sí | 5,3 cm | moretón 3,0 cm | la cavidad es más ancha que el antebrazo: lo revienta |

Todas pasan por `assess_wound` sin cambios como `Wound(GUNSHOT)`: profundidad = camino bajo la piel, ancho = canal más
la zona desgarrada, energía = lo que el proyectil deja en el cuerpo.

**Golpes a la cabeza** (fuerza pico de `strike_model.py`, aceleración de `head_kinematics.py`). La cavitación por
contragolpe empezaría recién a unos 145 g en este cráneo:

| Golpe | Aceleración lineal | Prob. de conmoción (A16) | Índice de cavitación (1 = inicio posible) |
|---|---|---|---|
| Jab (1,5 kg, 6 m/s) | 40 g | 7 % | 0,28 |
| Recto fuerte (2,9 kg, 9,1 m/s) | 77 g | 76 % | 0,53 |
| Patada (5 kg, 12 m/s) | 119 g | 99 % | 0,82 |
| Bastón (1 kg, 25 m/s) | 142 g | 99 % | 0,98 |

Un nocaut normal ocurre muy por debajo del umbral de cavitación: la conmoción la explica la rotación (A16), no la
cavitación. Queda disponible como aviso para golpes extremos.

## De la simulación a Blender y al runtime: evento `ce-cavity/1`

El objetivo del dueño es simular con materiales en vez de diseñar o generar por procedimiento, y llevar esa simulación a
Blender para cinematografía y al runtime para el gameplay. `cavity_event.py` convierte el resultado en datos
reproducibles, con el mismo estilo que `ce-fracture/1`:

- **Dónde:** punto de entrada y un marco local (`z` hacia adentro por la trayectoria, `y` por el eje del segmento,
  `x` lateral), en coordenadas canónicas.
- **Qué:** un anillo cada 5 mm de camino con capa, medio, velocidad del proyectil, radio del canal permanente, radio
  máximo de la cavidad, radio de la zona dañada y si es moretón o desgarro. `summary` trae energías, salida,
  estallido del cráneo o del segmento y el ancho de herida.
- **Cuándo:** `arrival_s` (cuándo llega el proyectil, `t = ∫ ds / v`) y `duration_s` de cada anillo. El anillo se abre
  y se cierra en medio seno, `R(τ) = r_p + (R − r_p) · sin(π τ / T)`, y queda en el canal permanente. `T = 2 t_R` con
  `t_R = 0,915 · R · √(ρ / p_c)`, el tiempo de colapso de Rayleigh (resultado esférico citado de memoria, usado acá
  para una cavidad cilíndrica: orden de magnitud, ASSUMED). Da de 3 a 16 ms para la bala de mosquete. La cavidad real
  pulsa varias veces con amplitud decreciente: se modela un solo pulso.

`frames(evento, fps, slow_motion)` devuelve la reproducción muestreada, un cuadro por fotograma. A 24 fps en tiempo real
toda la cavidad dura menos de un fotograma, así que se reproduce en cámara lenta (200× por defecto, cerca de un
segundo y medio).

**Cómo usarlo**

1. `python scripts/cavity_events_demo.py` escribe en `builds/cavity_events/` ocho eventos (cabeza, tórax, abdomen con
   intestino y con hígado, muslo, antebrazo; a 400 y 150 m/s), sus cuadros (`ce-cavity-frames/1`) y
   `organ_materials.json`.
2. `blender -b --factory-startup --python runtime/blender/ce_cavity_event.py -- --input <evento.json> --out
   <escena.blend> [--slow 200] [--preview <imagen.png>]` arma la escena: `ce_cavity` (la pared de la cavidad, una
   shape key por fotograma), `ce_injury_zone_*` (la zona dañada, un material por tipo), `ce_projectile` (la bala
   animada, oculta al salir) y el vacío `ce_cavity_event` en el punto de entrada, padre de todo y con el resumen en
   propiedades. Blender no calcula física: evalúa la misma fórmula del pulso que `radius_at`.
3. Godot lee el mismo JSON. Todavía no hay reproductor en GDScript: el contrato y los cuadros ya están.

Probado con Blender 5.3 sin interfaz (módulo `bpy`): la escena se arma, la animación abre y cierra la cavidad y el
render de prueba sale. No se probó en Blender 3.6 ni con la interfaz.

## Materiales por órgano (`organs.py`)

Cerebro, pulmón, órgano macizo, víscera hueca, sangre y líquido cefalorraquídeo, con parámetros mecánicos (con rango)
y aspecto OpenPBR para el render, y el mismo volcado JSON que `material_table`. Están al lado del catálogo y no
adentro: `MATERIALS` va incluido en los resultados de las muestras de material, y agregarle entradas cambiaría su
`sha256` registrado. La cavitación lee densidad y módulo de ahí. `bulk_density_kg_m3` da la densidad aparente de una
prenda (densidad superficial / espesor).

## Constantes

| Constante | Valor | Rango | Estado |
|---|---|---|---|
| Presión atmosférica | 101 325 Pa | | definición |
| Presión de vapor del agua a 37 °C | 6280 Pa | | de manual, sin registrar |
| Módulo de compresibilidad del agua | 2,2 GPa | | de manual, sin registrar |
| Densidad del plomo | 11 340 kg/m³ | | de manual, sin registrar |
| `C_d` de una esfera | 0,45 | 0,3–0,6 | ASSUMED |
| Tensión de penetración del hueso | 150 MPa | 100–200 MPa | ASSUMED |
| Resistencia a la tracción del hueso | 80 MPa | 50–150 MPa | ASSUMED |
| Fracción neutra del contragolpe `f` | 0,5 | 0,5–1,0 | ASSUMED |
| Bala de mosquete: diámetro, velocidad | 17,5 mm, 400 m/s | 16,5–18,5 mm, 300–450 m/s | ASSUMED |
| `cavity_strength` y `failure_stretch` por medio | ver `cavitation_table()` | con rango | ASSUMED |
| Densidad y módulo de cerebro, pulmón, órganos, sangre | ver `cavitation_table()` | con rango | ESTIMATE |

## Lo que no está modelado

Giro, deformación y fragmentación del proyectil (multiplican `C_d · A`); esquirlas de hueso por proyectil; trayectorias
oblicuas; la onda de presión que va delante del proyectil; los ciclos de colapso y reexpansión de la cavidad;
explosiones; el desprendimiento en las interfases con aire (pulmón, gas intestinal); cavitación en articulaciones;
placa de acero (se rechaza a propósito, igual que en `blunt.py`). El radio de desgarro en el cerebro es el de campo
libre recortado al cráneo: como la cavidad está encerrada, es una cota superior.

## Correcciones y mejoras al sistema de materiales

Aplicado (2026-11-15, sin mover ningún resultado anterior):

1. **`VISCERA` por órgano.** Hecho en `organs.py`: cerebro, pulmón, órgano macizo, víscera hueca, sangre y líquido
   cefalorraquídeo, con mecánica y aspecto. Antes el cerebro usaba la mezcla de tórax dominada por pulmón
   (600 kg/m³, mal por un factor 1,7). Los modelos anteriores (`blunt.py`, `cut.py`) siguen usando `VISCERA`.
2. **Densidad del paño.** `CLOTH_WOOL` guarda la densidad de la fibra (1300 kg/m³): el saco de 3 mm de la muestra 2
   tiene en realidad unos 117 kg/m³, 11 veces menos. `bulk_density_kg_m3` da la aparente y el modelo de cavitación
   la usa. El valor del catálogo no se tocó.
3. **Tensión del hueso.** El catálogo tiene `crush_strain` de hueso sin `crush_stress`. El modelo de cavitación usa
   su propia tensión de penetración (150 MPa, ASSUMED). El catálogo no se tocó.

No aplicado, y por qué:

- **Cambiar los valores dentro de `catalog.py`** (puntos 1 a 3 en el catálogo mismo): `material_table()` va incluida
  en los resultados de las muestras y cambia su `sha256` registrado. Hay que regenerarlos en la PC del dueño con la
  suite completa. Es un paso de una decisión, no de física.
- **Que `blunt.py` y `cut.py` usen los órganos:** mueve las heridas de cabeza y abdomen y la referencia de Godot
  (`strike_physics.json`). Mismo motivo.
- **Propiedades dinámicas** (rigidez según la velocidad de deformación): no hay valores con fuente y todavía ningún
  modelo las consume. Agregarlas ahora sería un parámetro muerto.
- **Propagación de ondas** (velocidad del sonido por material, para la contusión pulmonar cuando la costilla aguanta):
  es un modelo nuevo, no una corrección. Hecho después como A38 (`A38_PRESSURE_WAVE.es.md`, Decisión 101).
- **Corazón y grandes vasos como volúmenes aparte:** necesita geometría, no solo materiales.
- **Registrar los valores de manual** en `source_registry`: necesita las citas leídas, y en esta pasada no se leyó
  ninguna fuente.
