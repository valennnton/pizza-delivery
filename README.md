# Pizza Delivery PS2 (esqueleto)

Estructura copiada del port de referencia (LucianoDoS/slendytubbies-ps2, MIT):

    ps2/Makefile     compila build/PIZZA.ELF con PS2SDK + gsKit
    ps2/src/         codigo C (por ahora solo ps2_main.c = hola mundo)
    ps2/generated/   (futuro) mundo convertido desde Unity: *.bin + headers
    tools/           lectores de Unity 3.5 y desensamblador IL (Python)
    build_ps2.sh     atajo para compilar

Pasos: 1) compilar y ver el triangulo en PCSX2 (Fast Boot). 2) conversores de assets. 3) menu. 4) casa.

## Compilar con GitHub (sin instalar nada)
1. Subir esta carpeta a un repo (recomendado: **privado**).
2. Pestaña **Actions** -> "Build PIZZA.ELF" se ejecuta sola en cada push.
3. Al terminar: abrir la ejecucion -> **Artifacts** -> `PIZZA-ELF` -> descargar `PIZZA.ELF`.
4. Probar en PCSX2 (Fast Boot) o en PS2 con Free McBoot (`mass:/PIZZA/PIZZA.ELF`).
Si el build falla, copiar el log rojo y pasarlo para corregir.

## Estado (paso 2): cargador de mundo
- `ps2/src/pz_world.[ch]`: lee los `.bin` (formato PZW1), esfera envolvente por lote, dibuja por callback con cribado y presupuesto de triangulos.
- `ps2/tests/host_render.c`: prueba en PC (sin PS2):
  `gcc -O2 -Isrc tests/host_render.c src/pz_world.c -lm -o host_render && ./host_render generated/level1_world.bin out.ppm`
- `ps2/generated/level1_spawn_view.png`: lo que se ve al aparecer el jugador (generado con esa prueba).
- Controles en PS2: stick izq mover, stick der mirar, Arriba/Abajo cambia triangulos por cuadro, Start reinicia.

## Decisiones de alcance
- **Particulas: eliminadas del port** (ParticleEmitter/Animator/Renderer de level1, level2 y level4). No se convierten ni se dibujan.

## Estado (paso 3): triggers y cajas de colision
- `tools/convert_colliders.py <uploads> level1 ps2/generated` -> `levelN_colliders.h` (cajas orientadas, trigger/solido, script asociado).
- `ps2/src/pz_collide.h`: prueba punto-en-caja (C puro).
- `ps2/tests/host_collide.c`: prueba en PC (`gcc -Isrc -Igenerated tests/host_collide.c -o host_collide && ./host_collide`).
- Pendiente: colision de paredes (MeshCollider -> rejilla 2D), SphereCollider/CapsuleCollider, y el controlador del jugador (altura 2.0, radio 0.4, escalon 0.4, pendiente 45 grados).

## Estado (pasos 4 y 5): colision, terreno y caminar
- **Rejilla de colision** `tools/convert_grid.py <uploads> level1 ps2/generated 0.25` con `PZ_CROP="60,125,0,106"` -> `level1_grid.bin` (PZG1, 0.25 m, hasta 3 pisos/celda, ~880 KB). Incluye el terreno como piso, mallas de colision y rampas finas (`StairFlat`). `src/pz_grid.[ch]`: `pz_grid_floor`, `pz_grid_can_stand`, `pz_grid_move` (radio 0.3 m, deslizamiento, pendiente 45 grados).
- **Terreno** `tools/convert_terrain.py` -> `levelN_terrain.bin` (PZT1, 129x129) + baldosas visibles dentro de `levelN_world.bin`. `src/pz_terrain.[ch]`: altura bilineal. level1 = suelo plano; level2/level4 = llano con colinas en el borde (hasta ~50 m).
- **Dibujado**: recorte contra el plano cercano (el suelo ya no desaparece bajo los pies). Vistas: `ps2/generated/level1_vistas_con_suelo.png`.
- **Bloqueos dinamicos** (`upstairBlocker`, `Cube` junto a la puerta, `Blocker*`): cajas solidas en `levelN_colliders.h` con `solid_on[]` en `ps2_main.c`; la historia las enciende/apaga.
- **Triggers**: `pz_find_trigger(..., PZ_TRIGGER_PAD)`; en Unity salta al tocar la capsula (radio 0.4), no el centro.
- `ps2_main.c`: Select alterna caminar/volar; en caminar usa la rejilla y las cajas solidas, e imprime "entro al trigger N (script S)".
- **Pruebas en PC** (`ps2/tests`): `host_collide`, `host_terrain`, `host_grid`, `host_walk`, `host_render`. `host_walk` simula caminar del inicio a cada trigger con camino que respeta el radio.

### Pendiente / conocido
1. **Piso de arriba**: la escalera sube y la mitad oeste se recorre, pero la mitad este (estante, voz de arriba, RoomCollider) no conecta aun. Causa sin determinar (ver `error_piso_arriba.png`).
2. **Texturas**: el cargador pinta color medio por lote; falta subir las texturas CLUT8 a la GS.
3. **Personajes/animaciones, audio, luces, menu, level2/level4 como juego** (level2: falta rejilla de colision).
4. **Rendimiento**: sin zonas ni 30 FPS medidos; presupuesto de triangulos manual (Arriba/Abajo).
5. Todo el codigo de PS2 esta **sin compilar** (solo revisado contra cabeceras de prueba). La logica comun esta probada en PC.
