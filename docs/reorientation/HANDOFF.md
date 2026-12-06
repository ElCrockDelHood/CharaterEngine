# Traspaso — Character Engine (estado al 2026-11-05)

Documento de arranque para cualquier hilo nuevo. Leer **solo esto** primero; el resto se consulta bajo demanda.

## 1. Dónde está todo

- Todo lo exclusivo de CE vive en `C:\DEV\Proyectos\CharacterEngine` (desde 2026-12-06): `repo\` (este repo, remoto
  `github.com/ElCrockDelHood/CharaterEngine`), `ramas\` (worktrees), `assets\` (descargas externas y `References\`),
  `toolsace_capture_venv` y `archivo\` (respaldos, bundle de todas las ramas, log de movimientos). El código
  encuentra `assets\` con `src/character_engine/infrastructure/paths.py`.
- **Todo está en `main`** (A13–A32, Decisiones 54–78; mezcla por fast-forward del 2026-11-05, autorizada por el dueño). Los
  hilos nuevos y los existentes parten de `main`: `git pull origin main`.
- Herramientas en `C:\DEV\Tools`: Blender 3.6.23 (referencia), Godot 4.7.2 (tests), UPBGE 0.50 (opcional).
- Tests: `.venv\Scripts\python.exe scripts\test.py`, `scripts\lint.py`, `scripts\engine_tests.py blender godot`
  (logs en `logs/`). Último estado (2026-11-05): pytest todo verde, lint OK, Blender y Godot en verde (Godot 60/60).
- Decisiones: `docs/reorientation/DECISION_LOG.md` (última: **97**; siguiente libre: **98**).
  Índice de auditorías: `docs/audit/INDEX.md`.
- Referencias externas (fuera del repo, nunca se commitean): `assets/anatomy/README.md`.

## 2. Qué se hizo desde el 28/10 (en la rama)

| Tema | Auditoría / Decisión |
|------|----------------------|
| Pie reconstruido con largo con fuente | A13 / 54 |
| Masa efectiva, modelo de golpe, cinemática de cabeza, strikers por movimiento (opt-in) | A14–A17 / 58–60 |
| Biblioteca de reacciones D1 (esquema 6), arena souls-like, batch export / retarget, material sample 2 | 55–57 y commits de producto |
| Ajuste de assets: manifiesto F0, registro F1, ajuste F2 en Blender | 61, 63, 64, 66 (A19, A20, A22) |
| BodyParts3D: mapeo de huesos; publicación bajo CC BY 4.0 con atribución (`NOTICE`) | A18 / 62, 76 |
| Proxies de lo que falta en BodyParts3D (músculos, ligamentos, cóccix, huesecillos) | A25 / 69 |
| Correcciones del esqueleto canónico: peroné lateral, centros de cadera 180,2 mm, cintura escapular (hombros 406,8 mm, clavícula SC→AC, escápula AC→AI), clavícula bajo el esternón, columna (curva y alturas), tórax, cráneo | A21, A23, A24, A26–A28, A30 / 65, 67, 68, 70–74 |
| Ratios de ancho y largo de cabeza desde ANSUR II | A31 / 75 |
| Diagnóstico de brazos, piernas, manos y pies: no mover articulaciones | A29 |
| Pivote de la mandíbula en la ATM, mentón conservado | A32 / 78 |
| Licencias: `NOTICE`, BodyParts3D bajo CC BY 4.0 con atribución, código del proyecto bajo MIT | 76, 77 |

## 3. Reglas que siguen vigentes

- Spec antes que código; no inventar datos: todo valor lleva su procedencia (PROVEN / DERIVED / ESTIMATE / …).
- Datos canónicos con huella (Decisión 52): cada cambio necesita el OK del dueño, un script determinista,
  una Decisión nueva y la huella actualizada en el mismo commit.
- Si un cambio altera el gameplay o un replay de Godot, se para y se reporta antes del commit.
- Descargas solo con OK, archivo por archivo, guardadas fuera del repo con su hash y antivirus (Decisión 46).

## 4. Pendientes reales

**Del dueño**

1. `feature/audio-p0`: 4 commits que todavía no están en `main` (worktree `CharaterEngine-audio-p0`). El dueño quiere una sola
   rama al final: decidir si se mezcla (renumerando su Decisión a la siguiente libre) o se descarta.
2. Tolerancias del ajuste de assets: AN-1 ≤ 4 mm vigente (radio D a 0,01 mm del límite); simetría del asset ajustado, desvío de forma y roll como objetivos no vigentes (FT-1 a FT-3, un solo sujeto); largo máximo medido (AN-2: 6 / 12 dentro de 5 %). Falta un segundo sujeto o modelo estadístico de forma con licencia comercial (descarga con OK).
3. ~~Contrato del manifiesto de assets~~: VIGENTE con ajustes (Decisión 90, 2026-12-03). La compuerta de licencias bloquea assets no comerciales o internos en builds de juego; se engancha a la importación real de mallas en F2.
4. Opcional: escribir al licenciante de BodyParts3D para cerrar la discrepancia con las cabeceras CC BY-SA 2.1 JP de los OBJ
   (hoy declarada en `NOTICE`, Decisión 76).
5. Historial: el `LICENSE` anterior, con un dato personal, sigue en commits viejos. No se reescribe salvo pedido explícito.

**Anatomía** (cada cambio de datos canónicos necesita el OK del dueño y una Decisión)

6. ~~Pivote de la mandíbula en la ATM~~: hecho (A32, Decisión 78). Queda el deslizamiento del cóndilo, para el trabajo de cara.
7. Altura del hombro y base del cuello: diagnosticado, NO mover todavía (`docs/architecture/NECK_BASE_SHOULDER_HEIGHT_PROPOSAL.md`): diferencia ósea o de postura del sujeto BP3D, no de piel; hace falta una fuente poblacional de la columna cervical de pie y la lectura del dueño de Drillis 0,818 H.
8. Costillas con fuente poblacional; curvas de la columna con una referencia Cobb que permita uso comercial.
9. Mallas reales para reemplazar los proxies de `assets/anatomy/proxies/` (A25; 54 piezas desde la Decisión 95, con envolvente de piel Q0 desde ANSUR II). Pendientes que necesitan decisión: malla facial con las 52 formas ARKit, grasa (sin fuente), dientes, capa de cartílago (`docs/architecture/MODELING_INVENTORY.md`).
   Malla facial en dos estilos (Decisiones 95 a 97):
   - cabezas desde ICT-FaceKit (MIT), realista y estilizada, con la misma topología y las 52 formas ARKit (`tongueOut`
     es PLACEHOLDER modelado a mano);
   - LOD1 de juego con 8 301 vértices: dos cabezas cuestan unos 1,4 ms en la GT 740M. La arena debe usar LOD1;
   - captura facial instalada (`scripts/face_capture.py`, MediaPipe Apache 2.0, venv propio);
   - las GLB quedan fuera del repo y se regeneran con `scripts/build_face_heads.py`;
   - pendiente: tunear el estilizado (magnitudes ASSUMED) y reemplazar `tongueOut` por una forma esculpida.
   Pantalla de créditos (Decisión 97): es la primera escena del proyecto Godot (5 s con cuenta atrás) y después abre
   `ce/credits/next_scene`. Para agregar una fuente: NOTICE + `domain/assets/credits.py` + `scripts/build_credits.py`; el
   test falla si falta alguna.

**De otros hilos**

10. Variante F del pie (talón→bola, ANSUR II): con el hilo de animación, junto con el contacto del pie (A29).

**Arena de judo en Godot** (Decisiones 91 y 92, mezclada en `main` el 2026-12-03 desde `motion/judo-locomotion-q0`)

- Estado: acercamiento (pasos tsugi/ayumi, medios pasos, giros 22.5/45/90, brazos vivos con IK) → lucha de agarre
  provisional → guardia (W/A/S/D kuzushi, F tirón, U ukemi, 1–5 técnica, X soltar) → las 5 técnicas del hilo de judo →
  uke en el suelo → reinicio. Uke es una IA con semilla (N cambia la semilla, F1 IA contra IA). PF-1 Q0 3.88 / 4.49 ms.
- Lanzar: `& $env:CE_GODOT --path runtime/godot res://judo_arena.tscn` (desde la raíz del repo); `-- --showcase --seed 2`
  muestra las 5 técnicas en orden. Rebakear: `python scripts/bake_judo_locomotion.py`, `python scripts/bake_judo_throws_godot.py`
  (~25 min en la PC del dueño).
11. Abiertos, del hilo de judo: `kumikata_fight` (reemplaza la lucha provisional), la cadera de tori levantando a uke, la
    solapa a 0,78 m, saltos de mano en sus datos (en pantalla se suavizan y se cuentan; 7 quedan visibles).
12. Abiertos, de la arena: el cierre del enganche (≤ 5 cm) se hace con un blend de 0,15 s que desliza los pies de uke; el
    acercamiento sigue por clips discretos.

**Verificación**: CI de GitHub en verde (lint y tests en Ubuntu y Windows, Python 3.10 y 3.11; export glTF). UPBGE no se corrió en estos cambios. `scripts/export_souls_clips.py --check` compara texto exacto: es válido en Windows, donde se genera el archivo, pero en Linux puede avisar "STALE" por los últimos dígitos.

**Cerrado, no reabrir sin motivo**: manos y pies NO se mueven (A29); licencias de publicación y del código (Decisiones 76, 77).
Umbrales de calidad (Decisión 89): los 8 vigentes pasan (2026-11-26); AN-3 con la excepción INFERIOR_NASAL_CONCHA (solo
BodyParts3D 4.0), **aprobada por Mariano el 2026-11-26**. Reporte: `python scripts/quality_report.py`.
`LICENSE` lleva solo el nombre del dueño; el dato personal anterior ya no está en el árbol de la rama (Decisión 77).
