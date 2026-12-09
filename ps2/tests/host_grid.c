/* Prueba en PC: gcc -O2 -Isrc tests/host_grid.c src/pz_grid.c -lm -o host_grid && ./host_grid generated/level1_grid.bin */
#include "pz_grid.h"
#include "level1_colliders.h"
#include "level1_spawn.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
static pz_grid G; static int fails = 0;
#define CHECK(c, ...) do { if (c) printf("ok: "); else { printf("FALLO: "); fails++; } printf(__VA_ARGS__); printf("\n"); } while (0)
static int cell_of(float x, float z) { int i = (int)floorf((x - G.ox) / G.cs), j = (int)floorf((z - G.oz) / G.cs); return j * G.nx + i; }
/* BFS sobre (celda,piso): vecinos 8-dir, sin bloqueo, |dh| <= escalon */
static unsigned char *bfs(int start_cell, int start_layer, int *count)
{
    int N = G.nx * G.nz; unsigned char *vis = calloc(N * PZ_GRID_NL, 1); int *q = malloc(sizeof(int) * N * PZ_GRID_NL), qh = 0, qt = 0;
    q[qt++] = start_cell * PZ_GRID_NL + start_layer; vis[q[0]] = 1;
    while (qh < qt) {
        int n = q[qh++], c = n / PZ_GRID_NL, l = n % PZ_GRID_NL, ci = c % G.nx, cj = c / G.nx; float h = G.cells[c].h[l] / 32.0f;
        for (int dj = -1; dj <= 1; dj++) for (int di = -1; di <= 1; di++) {
            if (!di && !dj) continue; int ni = ci + di, nj = cj + dj; if (ni < 0 || nj < 0 || ni >= G.nx || nj >= G.nz) continue;
            int nc = nj * G.nx + ni;
            for (int nl = 0; nl < PZ_GRID_NL; nl++) {
                const pz_gcell *C = &G.cells[nc]; if (C->h[nl] == 0x7FFF || (C->flags >> nl & 1)) continue;
                if (fabsf(C->h[nl] / 32.0f - h) > PZ_STEP) continue;
                int id = nc * PZ_GRID_NL + nl; if (vis[id]) continue; vis[id] = 1; q[qt++] = id;
            }
        }
    }
    free(q); *count = qt; return vis;
}
static int reach(const unsigned char *vis, float x, float z, float ymin, float ymax, float *hy)
{   /* hay alguna celda alcanzable en un radio de 1 m de (x,z) con altura entre ymin y ymax? */
    for (float dz = -1; dz <= 1; dz += 0.5f) for (float dx = -1; dx <= 1; dx += 0.5f) {
        int i = (int)floorf((x + dx - G.ox) / G.cs), j = (int)floorf((z + dz - G.oz) / G.cs); if (i < 0 || j < 0 || i >= G.nx || j >= G.nz) continue;
        int c = j * G.nx + i;
        for (int l = 0; l < PZ_GRID_NL; l++) if (vis[c * PZ_GRID_NL + l]) { float h = G.cells[c].h[l] / 32.0f; if (h >= ymin && h <= ymax) { *hy = h; return 1; } }
    }
    return 0;
}
int main(int argc, char **argv)
{
    FILE *f = fopen(argc > 1 ? argv[1] : "generated/level1_grid.bin", "rb"); if (!f) { perror("open"); return 1; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET); void *blob = malloc(n); if (fread(blob, 1, n, f) != (size_t)n) return 1; fclose(f);
    CHECK(pz_grid_load(&G, blob, n) == 0, "carga de la rejilla (%dx%d celdas de %.2f m)", G.nx, G.nz, G.cs);
    /* semilla: el punto de inicio del jugador (camino, afuera de la casa) */
    float fy; int ok = pz_grid_floor(&G, L1_SPAWN_X, L1_SPAWN_Z, 0.5f, &fy);
    CHECK(ok, "hay piso transitable en el punto de inicio (%.1f, %.1f) a altura %.2f", L1_SPAWN_X, L1_SPAWN_Z, fy);
    int cnt; int layer0 = 0; { const pz_gcell *c = &G.cells[cell_of(L1_SPAWN_X, L1_SPAWN_Z)]; for (int l = 0; l < PZ_GRID_NL; l++) if (c->h[l] != 0x7FFF && fabsf(c->h[l] / 32.0f - fy) < 0.01f) layer0 = l; }
    unsigned char *vis = bfs(cell_of(L1_SPAWN_X, L1_SPAWN_Z), layer0, &cnt);
    printf("zona alcanzable a pie desde el punto de inicio: %d celdas (%.0f m2)\n", cnt, cnt * G.cs * G.cs);
    { float hh; CHECK(reach(vis, 91.5f, 91.7f, -0.5f, 2.0f, &hh), "se puede caminar desde el punto de inicio hasta el vestibulo de la casa"); }
    /* para cada trigger: existe una celda alcanzable donde el jugador (ojos a +1.0 m del piso) este dentro de la caja? */
    printf("--- alcanzabilidad de los triggers de level1 desde el punto de inicio:\n");
    int g_total = 0, g_ok = 0;   /* planta baja dentro de la rejilla: DEBE ser alcanzable */
    for (int t = 0; t < LEVEL1_NBOXES; t++) {
        if (!level1_boxes[t].trigger) continue;
        const float *c = level1_boxes[t].c;
        int inside = c[0] >= G.ox && c[0] < G.ox + G.nx * G.cs && c[2] >= G.oz && c[2] < G.oz + G.nz * G.cs;
        int upstairs = c[1] >= 3.0f;
        int hit = 0; float hx = 0, hy = 0, hz = 0;
        if (inside) for (int cc = 0; cc < G.nx * G.nz && !hit; cc++) for (int l = 0; l < PZ_GRID_NL; l++) {
            if (!vis[cc * PZ_GRID_NL + l]) continue; float h = G.cells[cc].h[l] / 32.0f;
            float p[3] = {G.ox + (cc % G.nx + 0.5f) * G.cs, h + 1.0f, G.oz + (cc / G.nx + 0.5f) * G.cs};
            if (pz_obb_contains(&level1_boxes[t], p, PZ_TRIGGER_PAD)) { hit = 1; hx = p[0]; hy = h; hz = p[2]; break; }
        }
        printf("  trigger %2d  centro (%.1f, %.1f, %.1f)  script %2d  %s  -> ", t, c[0], c[1], c[2], level1_boxes[t].script, !inside ? "[fuera de la rejilla: falta terreno]" : upstairs ? "[piso de arriba]" : "[planta baja]");
        if (hit) printf("ALCANZABLE (x=%.1f z=%.1f piso y=%.2f)\n", hx, hz, hy); else printf(upstairs && inside ? "PENDIENTE (no conecta aun)\n" : "no alcanzable\n");
        if (inside && !upstairs) { g_total++; g_ok += hit; }
    }
    CHECK(g_ok == g_total, "todos los triggers de la planta baja son alcanzables a pie (%d de %d)", g_ok, g_total);
    float hmax = -1e9; for (int c = 0; c < G.nx * G.nz; c++) for (int l = 0; l < PZ_GRID_NL; l++) if (vis[c * PZ_GRID_NL + l] && G.cells[c].h[l] / 32.0f > hmax) hmax = G.cells[c].h[l] / 32.0f;
    CHECK(hmax > 4.0f, "la escalera conecta con el piso de arriba (altura maxima alcanzable %.2f m)", hmax);
    /* movimiento: caminar en linea recta no debe atravesar celdas bloqueadas */
    float x = 91.5f, y = fy, z = 91.7f; int moved = 0, steps = 0;
    for (int i = 0; i < 200; i++) { steps++; if (pz_grid_move(&G, &x, &y, &z, 0.05f, 0.0f)) moved++; }
    int cc = cell_of(x, z), blocked = 0; for (int l = 0; l < PZ_GRID_NL; l++) if (G.cells[cc].h[l] != 0x7FFF && (G.cells[cc].flags >> l & 1) && fabsf(G.cells[cc].h[l] / 32.0f - y) < 0.01f) blocked = 1;
    CHECK(!blocked, "caminar 10 m hacia +X: se movio %d/%d pasos y termino en celda libre (%.1f,%.1f)", moved, steps, x, z);
    CHECK(moved > 0 && moved < steps, "choca con una pared en algun momento (no atraviesa todo)");
    printf(fails ? "RESULTADO: %d fallos\n" : "RESULTADO: todo ok\n", fails); return fails != 0;
}
