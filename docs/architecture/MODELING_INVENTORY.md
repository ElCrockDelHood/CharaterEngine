# Inventario de modelado: qué falta, qué se modeló y qué queda como propuesta (Decisión 94)

**Fecha:** 2026-12-05 · Pedido de Mariano: "lo que tengas que modificar con modelado, hacelo" · **Reglas:**

- todo va como proxy generado por script determinista (`scripts/build_anatomy_proxies.py`), con manifiesto de la Decisión 90
  (`project-generated`, nivel Q0);
- cada medida tiene fuente o queda marcada PLACEHOLDER;
- **nada canónico cambia**: ni datos, ni huellas, ni rig, ni gameplay;
- no hay descargas nuevas.

## 1. Modelado ahora (19 piezas nuevas, `assets/anatomy/proxies/`)

| Pieza | Capa | Procedencia | De dónde sale cada medida |
|-------|------|-------------|---------------------------|
| Envolvente del torso | piel | ESTIMATE | ancho y profundidad de ANSUR II en entrepierna, nalga, cintura y pecho; medidas del pecho repetidas en la axila (PLACEHOLDER: ANSUR no da ancho ahí); circunferencia de la base del cuello en el supraesternal. Centro entre esternón y columna canónicos donde hay esternón; 4 cm delante de la columna por debajo (PLACEHOLDER). Sin hombros en Q0 |
| Envolvente del cuello | piel | ESTIMATE | circunferencias de la base del cuello y del cuello (ANSUR II), del supraesternal al mentón (0,87 H, PROVEN); centro 1,5 cm delante de las vértebras cervicales (PLACEHOLDER) |
| Bóveda craneana | piel | ESTIMATE | largo y ancho de cabeza (ANSUR II); alto mentón–vértice (PROVEN); elipsoide centrado entre FRONTAL y OCCIPITAL (A30). **La cara no queda cubierta** (nariz, mentón): ver §3 |
| Muslo, pierna, brazo y antebrazo (I/D) | piel | ESTIMATE | circunferencias de ANSUR II (muslo, sobre la rodilla, pantorrilla, tobillo, bíceps, antebrazo, muñeca) sobre el eje del hueso canónico. La altura de la pantorrilla y la del antebrazo son PLACEHOLDER. Bíceps y antebrazo se midieron **flexionados**: sobrestiman el brazo relajado |
| Oreja (I/D) | piel | ESTIMATE | largo, ancho y proyección de la oreja (ANSUR II) a la altura del tragion, pegada a la bóveda craneana; posición antero-posterior PLACEHOLDER. Piel y cartílago en una sola pieza |
| Ligamento rotuliano (I/D) | ligamento | PLACEHOLDER | vértice de la rótula → tuberosidad tibial (los dos desplazamientos son PLACEHOLDER); BodyParts3D no lo tiene |
| Tendón del cuádriceps (I/D) | tendón | PLACEHOLDER | inserción del catálogo `MUSCLES` (COXAL → PATELLA, topología PROVEN); geometría del fémur distal a la base de la rótula, PLACEHOLDER |
| Cintilla iliotibial (I/D) | fascia | PLACEHOLDER | cresta ilíaca lateral → tubérculo de Gerdy, PLACEHOLDER; BodyParts3D solo tiene el tensor de la fascia lata |

Las razones de ANSUR (hombres de 1,75–1,85 m, n = 1814) están fijadas en `domain/assets/envelope.py`.
`scripts/ansur_envelope_ratios.py --check` las recalcula desde el CSV, que queda fuera del repo, y hoy coinciden.

**Controles (tests):**

- el esqueleto del tronco queda **dentro** del torso: 80 de 80 puntos (vértebras, costillas, esternón, sacro, coxales);
- la bóveda craneana contiene todos los huesos del cráneo salvo la nariz, el mentón y la punta del FRONTAL. Es un hallazgo
  esperado en Q0 y está registrado;
- las orejas tocan la cabeza a la altura del tragion;
- las secciones llevan exactamente las medidas de ANSUR;
- todas las piezas son cerradas y con normales hacia afuera;
- los 52 manifiestos validan con el contrato vigente.

## 2. Ya existe como malla real (no hace falta proxy)

BodyParts3D 4.0, fuera del repo, CC BY 4.0 (Decisión 76), trae:

- el **tendón de Aquiles** (tendón calcáneo, I/D);
- el **supraespinoso** (I/D);
- el **tensor de la fascia lata**;
- la **mandíbula**;
- **402 músculos**.

Se ajustan con F2 cuando entren como assets con su manifiesto.

## 3. Queda como propuesta: necesita decisión o fuente

| Pieza | Por qué no se modeló | Propuesta | Costo estimado |
|-------|----------------------|-----------|----------------|
| **Malla facial con las 52 formas ARKit** (cierra la parte de malla de RG-6). **Hecho, Decisiones 95 a 97:** cabezas de ICT-FaceKit (MIT) en dos estilos con las 52 formas (`tongueOut` PLACEHOLDER a mano) y LOD1 de juego; expresiones por captura facial (MediaPipe instalado) (`assets/anatomy/face/README.md`) | Exige topología de cara (bucles en ojos y boca) y 52 deformaciones con nombre. Inventarlas sería falso: el test de RG-6 tiene que medir una cara real | Una cabeza base propia, modelada en Blender (o con licencia comercial), con las 52 formas esculpidas y su manifiesto Q2/Q3 | Alto: varios días de modelado y esculpido. Necesita tu decisión de estilo (realista o estilizado) |
| **Capa de grasa subcutánea** | No hay fuente de espesor: los pliegues cutáneos de NHANES no se adquirieron | Conseguir NHANES (pliegues tricipital y subescapular) o elegir otra fuente; después, una capa como la envolvente desplazada hacia adentro | Bajo con la fuente; la descarga necesita tu OK |
| **Dientes** | El esqueleto canónico no tiene dientes y BodyParts3D tampoco | Una pieza dental sin hueso canónico propio, anclada a MAXILLA y MANDIBLE, con medidas de una fuente odontológica | Medio; hace falta elegir la fuente |
| **Fascia toracolumbar** | Es una lámina y no un tubo; no hay geometría con fuente | Lámina entre las apófisis lumbares y la cresta ilíaca, cuando exista la capa de fascia con malla | Medio |
| **Hombros, manos y pies en la envolvente** | ANSUR da anchos, pero no la forma de la unión hombro–brazo, y las manos y los pies necesitan su propia topología | Extender la envolvente con el ancho biacromial y el bideltoideo (ANSUR), y mallas propias de mano y pie | Medio |
| **Capa "cartílago"** (orejas, nariz, costales) | El contrato no tiene esa capa; hoy la oreja va como piel | Agregar `cartilage` a la lista cerrada de capas (cambio de contrato, enmienda a la Decisión 90) | Bajo, pero necesita tu OK |
| **Piel pesada** (pesos por vértice) | Definida pero no vigente (Decisión 90) hasta la primera malla real de piel | Ponerla vigente con la primera envolvente modelada a mano y pesada | Depende de la malla |
| **Base del cuello y hombro** | Es una diferencia del esqueleto canónico, no del modelado (`NECK_BASE_SHOULDER_HEIGHT_PROPOSAL.md`) | Buscar una fuente poblacional de la columna cervical de pie | — |

## 4. Qué cambió en el repo

- `domain/assets/envelope.py`, nuevo: la envolvente de piel.
- `domain/assets/proxies.py`: las tres piezas nuevas, y las inserciones de músculos y tendones tomadas del catálogo.
- `scripts/ansur_envelope_ratios.py`, nuevo: recalcula las razones desde el CSV.
- `tests/unit/test_skin_envelope.py`, nuevo.
- Las 19 piezas nuevas (38 archivos) e `INDEX.json`. Las 33 anteriores quedaron byte a byte iguales.
