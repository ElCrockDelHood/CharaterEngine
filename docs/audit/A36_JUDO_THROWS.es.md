# A36 — Judo / jujutsu: agarre, desequilibrio, proyección, caída y ukemi

Estado: modelo ESTIMATE / ASSUMED; poses clave **PLACEHOLDER** (bloqueo). Aditivo y opcional (Decisión 87): no cambia
ningún movimiento, tabla, clip ni hash existente. Código: `domain/physics/judo.py`, `domain/animation/judo_clips.py`;
tests: `tests/unit/test_judo.py`; herramienta: `scripts/judo_contact_sheet.py`. Versión completa en inglés:
`A36_JUDO_THROWS.md` (las tablas son las mismas).

## Resumen

* **Kumikata**: un agarre es una mano de tori sobre un punto de uke (manga, solapa, cuello, cinturón, muñeca, nuca,
  cintura, axila), anclado a un hueso del rig de juego. No se modela fuerza de agarre: no se leyó ninguna.
* **Kuzushi**: centro de masa de uke contra los pies apoyados. Un impulso mueve el centro de masa y, como péndulo
  invertido, recorre una distancia antes de poder frenarse sin dar un paso. El margen es lo que queda hasta el borde del
  apoyo; en cero o menos, el equilibrio está roto. De pie: hacia adelante hacen falta 55,5 N·s, hacia atrás 12,7, de lado
  17,1. Un pie segado o barrido sale del apoyo, y por eso o-soto-gari, o-uchi-gari y de-ashi-barai pasan de 17–21 N·s a 0.
* **Caída**: `FallLanding` (A17) desde la altura de suelta de cada técnica (ASSUMED): seoi-nage 795 J, o-goshi y las
  segadas 640 J, de-ashi-barai 464 J.
* **Ukemi**: calidad = habilidad × (1 − fatiga), correcta desde 0,5 (regla ASSUMED). Con ukemi correcta la cabeza no toca.
  Las cargas de cabeza son las medidas (o-soto-gari 4573 → 679 rad/s²), nunca calculadas; donde no se leyó nada, `null`.
* **Poses clave**: siete por técnica (kumikata, kuzushi, tsukuri, kake, caída, aterrizaje, fin) para tori y uke. Las manos
  que agarran y la pierna que siega se colocan sobre el otro luchador con IK.

## Cuadros intermedios y horneado en Blender

Cada cuadro entre dos poses se resuelve, no solo se interpola: rotaciones y raíz con slerp por el arco corto, suavizado
(tiempo ASSUMED), y cada agarre que sigue en ambas poses se vuelve a resolver con IK en ese cuadro, así las manos no se
sueltan mientras los cuerpos se mueven. `python scripts/bake_judo_clips.py` hornea en Blender 3.6 dos armaduras
(`CE_TORI`, `CE_UKE`) con el cuerpo de bloques, una acción por técnica y luchador en cada cuadro, en
`builds/judo/judo_throws.blend`. Blender coincide con Python a 0,02 mm en todos los cuadros. También renderiza las poses
clave en vista lateral y de tres cuartos (`builds/judo/<técnica>_blender.png`). Límites: los pies apoyados no están
bloqueados (patinan unos centímetros entre poses) y el tiempo es simétrico. Cada técnica dura 1,0–1,3 s (ASSUMED). El
punto más rápido son los pies de uke al girar sobre tori en seoi-nage y o-goshi, 17,5 m/s; la patada más rápida medida
es 14,3 m/s (Vagner 2023).

## Que los cuerpos no se atraviesen

Pedido del dueño (2026-11-24). Medido sobre las cápsulas del cuerpo de bloques: antes, las poses clave se atravesaban
hasta 19 cm (o-goshi en el kake). Ahora:

* **Agarres en la superficie**: la mano se apoya sobre la manga o la solapa, no adentro (1 cm de gi permitido, ASSUMED).
* **Búsqueda de separación**: mientras algo entre más de 3 mm, prueba mover a uke entero, girar codo o rodilla sin
  soltar el agarre, inclinar un miembro libre, una mano, un pie o la cabeza, y después del kake soltar un agarre que ya
  patina. Se queda con lo que más baja el costo (atravesar pesa más que patinar; también cuentan los saltos entre
  cuadros y alejar a uke de donde va). Resultado aceptado: menos de 5 mm.
* **Cambios de autoría** donde la búsqueda sola no alcanzaba: caderas a 31 cm en las técnicas de cadera, brazo de
  cintura de o-goshi que entra en el tsukuri, poses intermedias de carga, barrido por afuera del tobillo.

| Técnica | Cuadros | Sobre 5 mm | Peor | Punto más rápido |
|---|---|---|---|---|
| Seoi-nage | 81 | 5 | 4,7 cm | 41,5 m/s |
| O-goshi | 81 | 4 | 3,9 cm | 31,5 m/s |
| O-soto-gari | 71 | 0 | 0,3 cm | 14,9 m/s |
| O-uchi-gari | 71 | 1 | 0,8 cm | 27,2 m/s |
| De-ashi-barai | 62 | 0 | 0,3 cm | 14,8 m/s |

**Pendiente:** en seoi-nage y o-goshi uke todavía entra 4–5 cm en tori en 4–5 cuadros de la carga, y hay cuadros con
una mano o un pie a 27–42 m/s. El paso siguiente es un resolvedor que mueva los dos cuerpos juntos cuadro a cuadro con
las restricciones, o más poses intermedias de autor en la carga.

## Jigotai, poses intermedias, agarres, codos y rodillas, y kesa-gatame

Pedidos del dueño (2026-11-25 y 2026-11-27):
* **Jigotai** en toda postura de pie: pelvis 10 cm más baja (0,855 m), pies a 0,53 m.
* **Poses intermedias** nuevas de entrada y ejecución en las cinco técnicas.
* **Agarres con nombre** (sode, eri, ushiro_eri, obi, waki, kubi), exportados por cuadro, con la mano en puño; el agarre
  ya no se suelta para esquivar.
* **Codos y rodillas** solo se doblan hacia su lado (giro del húmero ±90°, del fémur ±50°, ASSUMED).
* **Final**: tori se arrodilla junto a uke y entra en **kesa-gatame**; la última fase de cada clip es `osaekomi`.

| Técnica | Cuadros | Se atraviesan (>5 mm) | Peor | Codo/rodilla fuera de rango | Peor |
|---|---|---|---|---|---|
| Seoi-nage | 107 | 13 | 8,2 cm | 12 | 33° |
| O-goshi | 107 | 14 | 6,8 cm | 19 | 25° |
| O-soto-gari | 97 | 4 | 2,3 cm | 0 | 0° |
| O-uchi-gari | 97 | 4 | 1,7 cm | 17 | 49° |
| De-ashi-barai | 91 | 2 | 1,3 cm | 0 | 0° |

**Pendiente**: tsukuri y kake de las técnicas de cadera, el paso a kesa-gatame, la rodilla que engancha en o-uchi-gari, la
mano de solapa a 4 cm en el kumikata a 0,78 m, y que la cadera de tori levante a uke (hoy las de cadera necesitan el tirón
de 60 N·s). Siguiente: forcejeo de agarres y kuzushi como movimiento propio.

## Correcciones pedidas desde la arena de Godot (2026-11-27)

* **Uke corrido de costado**: el costo de alejarlo se medía contra un cuadro que ya venía corrido y crecía cuadro a cuadro;
  ahora se mide contra la posición interpolada.
* **Agarres en la caída**: un agarre que patina solo se suelta con uke en el suelo; en la caída tori sigue con la manga.
* **Velocidad**: cada técnica dura 1,5 veces más, y la entrada y la ejecución otra vez 1,5.
* **Probado y apagado**: suavizar los saltos los bajó a menos de 15 m/s pero volvió a cruzar los cuerpos (hasta 20 cm);
  correcciones más chicas, sin arrastre, o castigar más los saltos, cambiaron un problema por el otro. El paso siguiente es
  resolver la trayectoria entera de cada técnica de una vez.

| Técnica | Cuadros | Se atraviesan (>5 mm) | Peor | Codo/rodilla fuera | Peor | Punto más rápido |
|---|---|---|---|---|---|---|
| Seoi-nage | 181 | 17 | 9,6 cm | 31 | 34° | 27,9 m/s |
| O-goshi | 181 | 24 | 5,3 cm | 32 | 20° | 31,4 m/s |
| O-soto-gari | 160 | 3 | 3,9 cm | 0 | 0° | 21,7 m/s |
| O-uchi-gari | 160 | 5 | 2,1 cm | 22 | 51° | 21,0 m/s |
| De-ashi-barai | 148 | 3 | 5,8 cm | 1 | 4° | 14,9 m/s |

## Referencias y su límite

Se leyeron las descripciones de las cinco técnicas en Wikipedia, cada una con una sola ilustración. Se encontraron, sin
usarlas como fuente de cuadros: un documento de Nage-no-Kata con secuencias de fotos numeradas, los videos de técnica del
Kodokan y un seoi-nage animado en Wikimedia Commons. No se descargó nada.

**Las poses se escribieron a partir de descripciones y se revisaron en la hoja de secuencia; no se calcaron de una
secuencia de fotos.** No se encontró una secuencia libre y completa de cada una de estas cinco técnicas. Ese es hoy el
principal límite de calidad.

## Límites y próximos pasos

Solo bloqueo: sin poses de manos, sin gi, sin torsión del tronco. La mano de tori queda 15–47 cm corta
en el aterrizaje de algunas técnicas. Todavía no se reproduce en Godot, y la tabla de gameplay no tiene
movimientos de judo. Sigue: revisión del dueño de las hojas, una secuencia de fotos o video por técnica para calcar las
poses, bloqueo de pies y reproducción en Godot.
