# A38 — Onda de presión detrás de una pared que aguanta: contusión pulmonar sin costilla rota

Estado: ESTIMATE / ASSUMED, aditivo y opcional (Decisión 101). Código: `domain/materials/acoustics.py` (velocidad del
sonido e impedancia por medio), `domain/physics/pressure_wave.py` (modelo y evento reproducible
`ce-pressure-wave/1`), `scripts/pressure_wave_demo.py`, `runtime/blender/ce_pressure_wave.py` (importador de Blender);
pruebas: `tests/unit/test_pressure_wave.py` (14). Original en inglés: `A38_PRESSURE_WAVE.md`. Por qué: A37 dejó la
propagación de ondas como no aplicada y el dueño pidió seguir. No cambia nada de lo que existe: `catalog.py`,
`strike_model.py`, `blunt.py`, la tabla de gameplay y todos los resultados anteriores quedan como están.

**No se leyó ninguna fuente en esta pasada.** Las fórmulas son cerradas y DERIVED (cantidad de movimiento, relación
de pistón, ecuación de Wood, Boussinesq). Las velocidades del sonido son valores de manual recordados, las bandas de
lesión son un criterio de explosiones recordado de memoria (Axelsson & Yelverton 1996) y el criterio viscoso también
(Viano & Lau 1988): todo ASSUMED hasta que alguien los lea. El resultado es un orden de magnitud creíble y un orden
correcto entre golpes, no una predicción clínica.

## Un hallazgo sobre el sistema de materiales

El catálogo no puede dar una velocidad del sonido. Con sus coeficientes de Poisson (0,45 a 0,49) el módulo
volumétrico `E / (3 (1 − 2ν))` del músculo da unos 0,8 MPa y la velocidad del sonido 28 m/s; la real ronda los
1580 m/s. El tejido blando es agua en un armazón blando: su rigidez volumétrica es la del agua y un Poisson escrito
con dos decimales no puede expresarla. Por eso la velocidad del sonido es una columna propia
(`materials/acoustics.py`), con la misma clave de medios que A37 usa para los materiales del catálogo y los órganos.
Una prueba lo deja registrado (`test_catalogue_elastic_constants_cannot_give_the_sound_speed`).

| Medio | Velocidad del sonido (m/s) | Impedancia `ρc` (MPa·s/m) | Procedencia |
|---|---|---|---|
| Piel, grasa, músculo, tendón | 1600, 1450, 1580, 1700 | 1,76; 1,33; 1,67; 1,90 | ESTIMATE (recordado) |
| Hueso cortical | 3500 | 6,65 | ESTIMATE (recordado) |
| Cerebro, órgano sólido, víscera hueca, sangre, LCR | 1550, 1570, 1500, 1575, 1510 | entre 1,5 y 1,7 | ESTIMATE (recordado) |
| **Pulmón** | **26** (rango 20 a 45) | **0,0077** | DERIVED de entradas ESTIMATE (ecuación de Wood) |
| Paño de lana, acolchado | 340 (100 a 353) | 0,44; 0,085 | ASSUMED (aire entre las fibras) |
| Acero | 5900 | 46 | ESTIMATE (manual, recordado) |
| Aire | 353 | 0,0004 | ESTIMATE (manual) |

El pulmón es el único material del cuerpo que es lento: una espuma llena de gas, con la compresibilidad de su aire y
la inercia de su tejido. Todo lo que sigue sale de ese número.

## Qué régimen

| Magnitud | Valor para un golpe al tórax |
|---|---|
| Cruce de la pared (5,8 cm de piel, grasa, músculo y costilla) | 34 µs |
| Duración de la carga del golpe, `π √(μ / k)` | 9 a 22 ms |
| Cruce del pulmón (14,5 cm) | 5,6 ms |
| Cruce del cerebro o del intestino | unos 0,1 ms |

* La pared se cruza cientos de veces más rápido de lo que dura el golpe, así que se mueve como una sola pieza, un
  **pistón**. Para armas de mano no se modela ninguna onda dentro de la pared, y es lo correcto.
* Cerebro, hígado e intestino lleno de líquido también son mucho más rápidos que el golpe: no llevan onda, se
  comprimen y se aceleran enteros (`regime = "quasi_static"`, sin presión de onda y sin evento). La cabeza ya tiene
  el chequeo de contragolpe de A37 para eso.
* El pulmón tarda más o menos lo que dura el golpe: lleva una **onda** (`regime = "wave"`). El lado cercano se
  comprime antes de que el lado lejano se entere.

## Modelo

1. La carga se abre a 45° a través de la pared (ASSUMED): se mueve un parche de radio
   `a = r_contacto + espesor de pared`, de masa `m_w = π a² Σ ρ t` (unos 2 kg para un puño sobre el pecho desnudo).
   Una placa de acero es rígida y se mueve en al menos 10 cm de radio (ASSUMED).
2. El golpeador y el parche se mueven juntos: `u = m v / (m + m_w)`. Es una cota superior, un puño es más blando.
3. Un pistón a velocidad `u` empuja un frente de velocidad `U` y presión `p = ρ U u`. En una espuma con gas el frente
   se empina, `U = c (g + √(1 + g²))`, `g = (γ + 1) u / (4 c)` (choque de pistón de gas perfecto, ASSUMED que vale
   para la espuma). `p` se limita a lo que el golpe puede entregar, `F / π a²`.
4. Bajo el parche la presión cae con la profundidad como bajo un disco cargado sobre un semiespacio elástico
   (Boussinesq): `p(z) = p₀ (1 − (z / √(a² + z²))³)`. No se agrega amortiguamiento del material porque el proyecto no
   conoce ninguno.
5. Bandas de lesión: las velocidades de pared 3,6; 7,5 y 12,8 m/s (traza, moderada, extensa; investigación de
   explosiones, de memoria) pasan a 30, 69 y 132 kPa en el pulmón con el paso 3. `contused` usa la banda del medio y
   se informa una probabilidad, igual que `strike_model` con la fractura. Las zonas son medios elipsoides bajo el
   parche, tan profundos como la presión se mantenga por encima de cada banda.
6. Se informa al lado: el criterio viscoso `VC = u · x / D` (límite cerca de 1 m/s) y los coeficientes de interfaz.

## Resultados (golpeadores de ejemplo ASSUMED; `scripts/pressure_wave_demo.py`)

| Golpe al tórax | Pared (m/s) | Presión en pulmón (kPa) | Grado | P(contusión) | Profundidad de contusión (cm) | VC (m/s) |
|---|---|---|---|---|---|---|
| Empujón, 20 kg a 2 m/s | 1,8 | 14 | ninguno | 0,00 | – | 0,09 |
| Puñetazo, 2,9 kg a 9,1 m/s | 5,4 | 47 | traza | 0,22 | – | 0,72 |
| Patada, 8 kg a 9 m/s | 6,9 | 63 | traza | 0,42 | – | 1,31 |
| Maza, 1,5 kg a 20 m/s | 10,9 | 108 | contusión | 0,80 | 7,9 | 2,41 |
| La misma maza sobre un gambesón de 2 cm | 8,2 | 77 | contusión | 0,56 | 5,2 | 1,83 |
| Puñetazo a la cabeza o al abdomen | – | – | sin onda (cuasiestático) | – | – | – |

Lectura: un empujón lento y pesado no le hace nada al pulmón por más energía que tenga; un puñetazo puede dejar una
traza; un arma liviana y rápida contunde el pulmón varios centímetros; el acolchado ayuda porque hace el parche que
se mueve más ancho y más pesado.

Nota sobre "cuando la costilla aguanta": con la tabla actual de `strike_model` el puñetazo, la patada y la maza de
arriba rompen costilla (punto medio 3,3 kN), así que en este motor la onda suele venir junto con una fractura. La
onda se calcula en los dos casos y el resultado lleva la marca `fractured`; en el modelo las dos lesiones son
independientes.

## Pulsos cortos, y por qué el pulmón los sobrevive

Del músculo o del hueso al pulmón la impedancia cae entre 200 y 900 veces. Un pulso más corto que el cruce de la
pared (una explosión, una bala frenada por una placa) transmite el 0,4 % de su presión a través de la pared desnuda
del tórax y el 99,8 % vuelve a la pared como tracción: es el mecanismo de desprendimiento (spalling) de las lesiones
por explosión en las interfaces con aire. El modelo informa los dos coeficientes (`short_pulse_transmission`,
`interface_reflection`) y la marca `lumped_valid`, y ahí se detiene: el desprendimiento no se modela, y los números
de pistón no son de fiar cuando `lumped_valid` es False. La duración de la carga de una bala sobre una placa tampoco
es `π √(μ / k)`, así que ese caso necesita su propio modelo antes de afirmar nada.

## Evento `ce-pressure-wave/1`

Misma convención de ejes que `ce-fracture/1` y `ce-cavity/1`: origen en el punto de contacto sobre la superficie más
externa, `z` hacia adentro, `y` a lo largo del segmento, `x` lateral; metros, segundos, ejes canónicos.

* `content_start_m`: `z` de la cara interna de la pared. `patch_radius_m`: radio del parche que se mueve.
* `samples[]`: `z_m` (profundidad dentro del contenido), `arrival_s`, `peak_pressure_pa`, `grade`. La presión en una
  muestra es un medio seno de duración `pulse_duration_s` a partir de su llegada (`pressure_at`).
* `zones[]`: `grade`, `threshold_pa`, `depth_m`, `radius_m`, `volume_m3`.
* `summary`: velocidad de pared, velocidad del frente, Mach del pistón, presión, bandas, probabilidad, grado,
  `fractured`, VC.
* `ce-pressure-wave-frames/1`: reproducción muestreada (profundidad del frente y presión por muestra, por cuadro).

`runtime/blender/ce_pressure_wave.py` arma el parche de pared, el frente que avanza y un medio elipsoide que crece por
cada grado. Probado sin interfaz y solo en Blender 5.3. Un reproductor en Godot necesita solo `samples`, `zones` y el
medio seno.

## No modelado

Corazón y grandes vasos (commotio cordis); reflexiones dentro del pulmón y en el mediastino; los dos pulmones como
cuerpos separados (la cápsula tiene una sola cavidad); fase de la respiración; gas en el intestino (haría que el
abdomen también lleve onda); amortiguamiento del parénquima; blandura del golpeador; desprendimiento; onda dentro de
la pared; golpes oblicuos.

## Para verificar leyendo (el dueño o una pasada con fuentes)

Axelsson & Yelverton 1996 (bandas de velocidad de pared); Viano & Lau 1988 (límite de VC); velocidad del sonido
medida en pulmón a baja frecuencia; la apertura a 45°. Hasta entonces todos los umbrales de acá son ASSUMED.
