# Revisión del contrato del manifiesto de assets F0 (Decisión 61)

**Estado:** APROBADA por Mariano el 2026-12-03 ("Aprobar, bloquear licencias NC"): la Decisión 61 está **VIGENTE** con estos
ajustes (Decisión 90), y la piel pesada (§3.5) queda definida pero no vigente ·
**Fecha:** 2026-12-03 · Código: `src/character_engine/domain/assets/manifest.py` · Tests: `tests/unit/test_asset_manifest.py`,
`tests/unit/test_anatomy_proxies.py` · Propuesta original: `docs/architecture/ASSET_FITTING_PROPOSAL.md` §3, §5 y §8

## 1. Qué es y para qué sirve

Cada malla que se monta sobre el esqueleto canónico (un hueso, un músculo, un ligamento, la piel) entra con una **ficha JSON**:
el manifiesto. La ficha dice:

- qué es la malla;
- de dónde salió y con qué licencia;
- en qué unidades y ejes viene;
- a qué hueso canónico va pegada;
- qué puntos de la malla coinciden con qué puntos del esqueleto.

Antes de abrir Blender, el código lee la ficha y la **rechaza** si algo no cierra. Así, una malla sin licencia leída, con
un hueso que no existe o que no se puede orientar bien no llega nunca al personaje.

Para qué sirve, en concreto:

- **Que no entre nada de terceros sin licencia** (Decisión 46). Es la regla que ya aplicamos a cada descarga.
- **Que el archivo sea exactamente el revisado**, gracias al SHA-256 de sus bytes.
- **Que el ajuste sea reproducible**: unidades, ejes y puntos de anclaje están escritos, no se adivinan.
- **Que el esqueleto no se mueva por culpa de una malla** (Decisión 16): la malla se acomoda al esqueleto, nunca al revés.

Hoy hay **33 manifiestos reales**: los de los proxies de `assets/anatomy/proxies/` (7 huesos, 8 músculos y 18 ligamentos,
todos generados por el proyecto). Los 33 pasan el validador.

## 2. Los campos del contrato actual, con ejemplos reales

Los ejemplos salen de `proxy_tibialis_anterior_l.manifest.json` (músculo), `proxy_coccyx.manifest.json` (hueso) y
`proxy_knee_acl_l.manifest.json` (ligamento).

| Campo | Qué es | Ejemplo real | Qué valida hoy |
|-------|--------|--------------|----------------|
| `asset_id` | Nombre único del asset | `proxy_tibialis_anterior_l` | minúsculas, dígitos, `_` o `-` |
| `file` | Archivo de la malla, sin carpetas | `proxy_tibialis_anterior_l.obj` | sin `/`, `\` ni `..`; extensión `.glb`, `.gltf`, `.obj` o `.ply` |
| `sha256` | Huella de los bytes del archivo | `b295bfef…5b36b08` | 64 hexadecimales; `verify_sha256` lo compara con el archivo |
| `layer` | Capa de tejido | `muscle` (también `bone`, `ligament`) | una de `bone`, `muscle`, `tendon`, `ligament`, `fascia`, `fat`, `skin` |
| `parts[].mesh` | Nombre de la malla dentro del archivo | `proxy_tibialis_anterior_l` | no vacío |
| `parts[].canonical_bone` | Hueso canónico, sin lado | `TIBIA` | existe entre los 208 nodos para el lado pedido |
| `parts[].side` | Lado | `L` (también `R`, `mirror`, `midline`; el cóccix es `midline`) | uno de los cuatro |
| `parts[].anchors` | Puntos de la malla que coinciden con puntos del esqueleto | origen (0,0667, 0, 0,4453), inserción, ecuador | 3 finitos; sin repetir; en `bone`, **al menos 3 y no alineados** (fija posición, giro y *roll*) |
| `attachments` | Origen e inserción de un músculo o tendón | `TIBIALIS_ANTERIOR`: `TIBIA` → `CUNEIFORM_MEDIAL` | obligatorio en `muscle` y `tendon`; tiene que coincidir con el catálogo `MUSCLES` |
| `source_units` | Unidades del archivo | `m` | `m`, `cm` o `mm` |
| `up`, `forward` | Ejes del archivo | `+Z`, `-Y` | ejes válidos y perpendiculares |
| `licence` | Licencia leída en la fuente | `Character Engine project-generated proxy (no third-party geometry)` | texto real: rechaza `…`, `?`, `tbd`, `pending`, etc. |
| `author` | Autor | `Character Engine, scripts/build_anatomy_proxies.py` | texto real |
| `origin_url` | De dónde salió | `scripts/build_anatomy_proxies.py (domain/assets/proxies.py)` | texto real |
| `provenance` | Procedencia de la pieza | `ESTIMATE` (músculos); `PLACEHOLDER` (los 25 restantes) | uno de PROVEN, DERIVED, ESTIMATE, ASSUMED, PLACEHOLDER, UNKNOWN, USER_INPUT |
| `note` | Comentario libre | `MUSCLES catalogue attachments and radius (ESTIMATE); absent from BodyParts3D IS-A` | **no se valida**: el validador ignora los campos que no conoce |

## 3. Lo que aprendimos desde que se propuso, y los ajustes que propongo

1. **La capa `ligament` ya existe** (A25, Decisión 69): los 18 ligamentos proxy la usan.
   - **Problema:** un ligamento une **dos huesos**, y el contrato no lo puede decir. El cruzado anterior de la rodilla está
     anclado solo a `FEMUR`, aunque se inserta en la tibia.
   - **Propuesta:** en `ligament`, `attachments` obligatorio con `origin_bone` e `insertion_bone`. Los dos tienen que existir
     y ser distintos. No hace falta catálogo de músculos.
2. **Restricción de licencia estructurada.** Hoy `licence` es texto libre: sirve para leerla, pero el código no puede impedir
   que un asset CC BY-NC entre a una build comercial. **Propuesta:** un campo obligatorio `licence_terms` con:
   - `id`: identificador SPDX cuando exista (`CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-NC-4.0`, `CC0-1.0`), o `project-generated`
     o `proprietary-internal`;
   - `commercial_use`: `true` / `false`;
   - `attribution_required`: `true` / `false`, con el texto exacto de la atribución cuando sea `true` (va a `NOTICE`);
   - `share_alike`: `true` / `false`;
   - `internal_only`: `true` / `false`.
   El validador cruzaría `id` con los indicadores, por ejemplo NC ⇒ `commercial_use: false`. Una build comercial rechazaría
   todo asset con `commercial_use: false` o `internal_only: true`. Es lo que la Decisión 62 tuvo que resolver a mano con
   BodyParts3D.
3. **Nivel de calidad del asset** (Decisión 89 y §6 de la propuesta). **Propuesta:** campo `quality_level`: `Q0` proxy,
   `Q1` juego, `Q2` trabajo, `Q3` cine. Un mismo hueso puede tener un manifiesto por nivel; el perfil elige cuál cargar.
   Los 33 proxies serían `Q0`.
4. **Procedencia por pieza.** Hoy `provenance` es una sola por archivo, y un asset puede mezclar piezas medidas con piezas
   estimadas. **Propuesta:** `provenance` opcional también en cada `parts[]`, que hereda la del archivo si falta. Los mismos
   valores de siempre.
5. **Piel, grasa y fascia.** El contrato asume que cada malla va pegada a **un** hueso. Eso sirve para huesos, músculos y
   ligamentos, pero no para una piel que cubre todo el cuerpo. **Propuesta:** un modo `binding: "skinned"` para `skin`,
   `fat` y `fascia`:
   - la malla trae pesos por vértice hacia huesos canónicos en lugar de `canonical_bone`;
   - se exigen anclas de referencia en el cuerpo (por ejemplo vértice de la cabeza, ombligo, maléolos) para el ajuste global;
   - se validan los pesos con lo de RG-5: como máximo 4 influencias en juego y 8 en cine, y suma 1 ± 1e-4.
   Lo dejo propuesto, pero sin implementar hasta que haya una malla real.
6. **Cuerpo femenino y niños.** Hoy el manifiesto no dice para qué cuerpo se hizo el asset. Los nombres de hueso son los
   mismos en todas las plantillas, así que un fémur de adulto pasaría el validador sobre un niño.
   **Propuesta:** campo `template`, por ejemplo `human_male_adult`, `human_female_adult` o `human_child_5y`, y la estatura
   de referencia en metros. El ajuste escala hacia la estatura del personaje, y el validador avisa si la plantilla no
   coincide.
7. **Las tolerancias del manifiesto quedaron viejas.** `manifest.py` guarda tolerancias propias (RMS 2 mm, simetría 1 mm,
   largo 1 %), todas sin aprobar. Mientras tanto, la Decisión 89 dejó **vigentes** AN-1 (RMS ≤ 4 mm por hueso; 2 mm queda
   como objetivo) y AN-3 (media ≤ 2,5 mm y p95 ≤ 6 mm por par). **Propuesta:** borrar las tolerancias de `manifest.py` y
   leer las de `domain/quality/tolerances.py`, para que haya una sola fuente.
8. **Campos libres.** `note` no está en el contrato y hoy se acepta sin validar. **Propuesta:** aceptar `note` como campo
   opcional documentado, y rechazar cualquier otro campo desconocido, para atrapar errores de tipeo como `licnece`.

## 4. Qué valida hoy `validate_manifest` y qué falta

**Valida hoy:**

- presencia de los 12 campos obligatorios;
- formato de `asset_id`, `file` (sin carpetas y con extensión conocida) y `sha256`;
- capa, unidades y ejes, con `up` y `forward` perpendiculares;
- que licencia, autor y origen tengan texto real y no un "pendiente";
- que la procedencia sea un valor conocido;
- que el hueso canónico exista entre los 208 nodos según el lado, y que el nombre no traiga `_L` o `_R`;
- que las anclas sean números finitos y no se repitan;
- que una pieza rígida tenga al menos 3 anclas no alineadas;
- inserciones de músculos y tendones contra el catálogo `MUSCLES`.

Además, `verify_sha256` compara la huella con el archivo. No modifica la ficha y nunca lanza error con una entrada rota.

**Falta validar (con o sin los ajustes de arriba):**

| Falta | Por qué importa | En la propuesta |
|-------|-----------------|-----------------|
| Inserciones de ligamentos | hoy un ligamento no dice a qué segundo hueso va | §3.1 |
| Restricción de licencia | que un asset NC o "uso interno" no llegue a un producto comercial | §3.2 |
| Nivel de calidad | elegir el asset correcto por perfil y hardware | §3.3 |
| Plantilla y estatura | que un hueso de adulto no se use en un niño sin avisar | §3.6 |
| Nombres de landmark contra una lista cerrada | la lista no existe todavía (§8.4 de la propuesta) | sigue pendiente |
| Pesos de piel y grasa | no hay malla pesada todavía | §3.5, cuando la haya |
| Campos desconocidos | errores de tipeo pasan en silencio | §3.8 |
| Que el archivo abra y tenga las mallas nombradas | hoy se confía en el nombre; Blender lo vería recién en F2 | prueba de carga en el addon, F2 |

## 5. Riesgos y preguntas abiertas para decidir

1. **Lista cerrada de landmarks.** Los proxies usan nombres propios (`..._origin`, `..._insertion`, `..._equator`). Para assets
   reales hace falta una lista por hueso con fuente: ¿la armamos desde BodyParts3D y la nomenclatura anatómica, o se
   amplía `domain/anatomy/landmarks` a medida que entra cada asset?
2. **Licencia de las mallas BodyParts3D**, si algún día entran mallas además de valores. Con §3.2, sus manifiestos dirían
   CC BY 4.0 con atribución obligatoria; la discrepancia con las cabeceras CC BY-SA 2.1 JP (Decisión 76) obligaría a marcar
   `share_alike: true` mientras no la aclare el licenciante.
3. **¿Bloquear o solo avisar** cuando un asset NC o de uso interno se carga en una build comercial? Propongo **bloquear** en la
   exportación del juego y **avisar** en el trabajo de Blender.
4. **Compatibilidad:** los 33 manifiestos actuales tendrían que regenerarse con los campos nuevos (`licence_terms`,
   `quality_level`, `template` y las inserciones de ligamentos). Es automático, porque los genera
   `scripts/build_anatomy_proxies.py`. Cambian solo los archivos `.manifest.json`: las mallas `.obj` y sus SHA-256 quedan
   iguales, e `INDEX.json` no guarda huellas.
5. **Alcance:** propongo aprobar ahora §3.1, 3.2, 3.3, 3.4, 3.6, 3.7 y 3.8, y dejar §3.5 (piel pesada) **definido pero no
   vigente** hasta la primera malla real de piel.

## 6. Qué cambiaría en código y tests si se aprueba

- **`manifest.py`:**
  - campos nuevos: `licence_terms`, `quality_level`, `template` con la estatura, `provenance` por pieza y `attachments`
    para `ligament`;
  - lista de campos permitidos;
  - las tolerancias pasan a leerse de `domain/quality`;
  - `ManifestReport.status` pasa de `PROPOSED` a `IN_FORCE`.
- **`scripts/build_anatomy_proxies.py`:** genera los campos nuevos. Los 33 proxies quedan `Q0`, `project-generated`, con uso
  comercial permitido y `template: human_male_adult` 1,80 m, y los ligamentos con sus dos huesos.
- **Exportación del juego:** un chequeo que rechace un asset sin uso comercial. Es pequeño y está en el addon y el exportador.
- **Tests:**
  - un caso por campo nuevo, válido e inválido;
  - un ligamento sin segundo hueso, que tiene que ser rechazado;
  - un asset CC BY-NC en una build comercial, que tiene que ser rechazado;
  - los 33 proxies regenerados, que tienen que validar;
  - las tolerancias leídas de `domain/quality`.
- **Documentos:** la Decisión 61 pasa a **VIGENTE con ajustes** (enmienda con fecha y tus palabras); se actualizan la
  propuesta §3, el README de `assets/anatomy/manifests/` y el changelog.
- **Lo que no cambia:** datos canónicos, huellas, el rig, gameplay y replays.

## Recomendación

Aprobar el contrato con los ajustes §3.1–3.4 y §3.6–3.8, y dejar §3.5 (piel pesada) definido pero no vigente. El más importante
es **§3.2, la licencia estructurada**: es lo que protege un producto comercial de un asset NC, y hoy depende de que alguien
lea un texto. Con tu OK, lo implemento en un commit con tests, regenero los 33 proxies y paso la Decisión 61 a VIGENTE.
