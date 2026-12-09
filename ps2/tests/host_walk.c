/* Simula a un jugador real: para cada trigger de level1, busca un camino por la rejilla (BFS con radio del jugador)
 * desde el punto de inicio hasta cualquier lugar donde el jugador quede DENTRO de la caja del trigger, lo recorre
 * con pz_grid_move (radio + deslizamiento) y comprueba que al final el trigger se dispara.
 * gcc -O2 -Isrc -Igenerated tests/host_walk.c src/pz_grid.c -lm -o host_walk && ./host_walk generated/level1_grid.bin */
#include "pz_grid.h"
#include "level1_colliders.h"
#include "level1_spawn.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
static pz_grid G;
static int cell_of(float x, float z) { return (int)floorf((z - G.oz) / G.cs) * G.nx + (int)floorf((x - G.ox) / G.cs); }
static int layer_at(int c, float y) { int best = -1; float bd = 1e9f; for (int l = 0; l < PZ_GRID_NL; l++) { if (G.cells[c].h[l] == 0x7FFF || (G.cells[c].flags >> l & 1)) continue; float d = fabsf(G.cells[c].h[l] / 32.0f - y); if (d < bd) { bd = d; best = l; } } return best; }
static int inside(const pz_obb *o, float x, float z, float h) { float p[3] = {x, h + 1.0f, z}; return pz_obb_contains(o, p, PZ_TRIGGER_PAD); }
static int find_path(float sx, float sz, float sy, const pz_obb *goal, int *path, int maxp)
{
    int N = G.nx * G.nz * PZ_GRID_NL; int *par = malloc(sizeof(int) * N), *q = malloc(sizeof(int) * N), qh = 0, qt = 0;
    for (int i = 0; i < N; i++) par[i] = -2;
    int sc = cell_of(sx, sz), sl = layer_at(sc, sy); if (sl < 0) { free(par); free(q); return -1; }
    q[qt++] = sc * PZ_GRID_NL + sl; par[q[0]] = -1; int found = -1;
    while (qh < qt && found < 0) {
        int n = q[qh++], c = n / PZ_GRID_NL, l = n % PZ_GRID_NL, ci = c % G.nx, cj = c / G.nx; float h = G.cells[c].h[l] / 32.0f;
        for (int dj = -1; dj <= 1 && found < 0; dj++) for (int di = -1; di <= 1 && found < 0; di++) {
            if (!di && !dj) continue; int ni = ci + di, nj = cj + dj; if (ni < 0 || nj < 0 || ni >= G.nx || nj >= G.nz) continue; int nc = nj * G.nx + ni;
            for (int nl = 0; nl < PZ_GRID_NL; nl++) {
                const pz_gcell *C = &G.cells[nc]; float hh = C->h[nl] / 32.0f;
                if (C->h[nl] == 0x7FFF || (C->flags >> nl & 1) || fabsf(hh - h) > PZ_STEP) continue;
                float wx = G.ox + (ni + 0.5f) * G.cs, wz = G.oz + (nj + 0.5f) * G.cs, fy;
                if (!pz_grid_can_stand(&G, wx, wz, hh, &fy) || fabsf(fy - hh) > 0.02f) continue;   /* radio del jugador */
                int id = nc * PZ_GRID_NL + nl; if (par[id] != -2) continue; par[id] = n; q[qt++] = id;
                if (inside(goal, wx, wz, hh)) { found = id; break; }
            }
        }
    }
    int len = 0; if (found >= 0) { static int tmp[200000]; int k = 0; for (int n = found; n != -1 && k < 200000; n = par[n]) tmp[k++] = n; for (int i = k - 1; i >= 0 && len < maxp; i--) path[len++] = tmp[i]; }
    free(par); free(q); return found >= 0 ? len : -1;
}
int main(int argc, char **argv)
{
    FILE *f = fopen(argc > 1 ? argv[1] : "generated/level1_grid.bin", "rb"); if (!f) { perror("open"); return 1; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET); void *b = malloc(n); if (fread(b, 1, n, f) != (size_t)n) return 1; fclose(f);
    if (pz_grid_load(&G, b, n)) { puts("error de carga"); return 1; }
    static int path[200000]; int must_fail = 0, must = 0;
    printf("recorrido a pie desde el punto de inicio (%.1f, %.1f) hasta cada trigger de level1:\n", L1_SPAWN_X, L1_SPAWN_Z);
    for (int t = 0; t < LEVEL1_NBOXES; t++) {
        const pz_obb *B = &level1_boxes[t]; if (!B->trigger) continue;
        int in_grid = B->c[0] >= G.ox && B->c[0] < G.ox + G.nx * G.cs && B->c[2] >= G.oz && B->c[2] < G.oz + G.nz * G.cs;
        int upstairs = B->c[1] >= 3.0f;
        printf("  trigger %2d (script %2d) en (%5.1f,%4.1f,%5.1f) %s: ", t, B->script, B->c[0], B->c[1], B->c[2], upstairs ? "[arriba]" : "[abajo] ");
        if (!in_grid) { printf("fuera de la rejilla\n"); continue; }
        float x = L1_SPAWN_X, z = L1_SPAWN_Z, y = 0; pz_grid_floor(&G, x, z, 0.5f, &y);
        int len = find_path(x, z, y, B, path, 200000);
        if (!upstairs) must++;
        if (len < 0) { printf("%s\n", upstairs ? "PENDIENTE (sin camino; falta resolver el piso de arriba)" : "SIN CAMINO"); if (!upstairs) must_fail++; continue; }
        int stuck = -1;
        for (int i = 1; i < len && stuck < 0; i++) {
            int c = path[i] / PZ_GRID_NL; float wx = G.ox + (c % G.nx + 0.5f) * G.cs, wz = G.oz + (c / G.nx + 0.5f) * G.cs;
            for (int k = 0; k < 40; k++) { float dx = wx - x, dz = wz - z, dd = sqrtf(dx * dx + dz * dz); if (dd < 0.06f) break; if (!pz_grid_move(&G, &x, &y, &z, dx / dd * 0.05f, dz / dd * 0.05f)) { stuck = i; break; } }
        }
        float p[3] = {x, y + 1.0f, z}; int fired = pz_find_trigger(level1_boxes, LEVEL1_NBOXES, p, PZ_TRIGGER_PAD);
        if (stuck >= 0) { printf("TRABADO en (%.1f,%.1f) tras %d de %d nodos\n", x, z, stuck, len); if (!upstairs) must_fail++; }
        else printf("camino de %.0f m, llega a (%.1f,%.1f) y=%.2f -> dispara trigger %d%s\n", len * G.cs, x, z, y, fired, fired == t ? " (el correcto)" : (fired >= 0 ? " (otro, solapado)" : " (NINGUNO)"));
        if (!stuck && fired < 0 && !upstairs) must_fail++;
    }
    printf(must_fail ? "RESULTADO: %d de %d triggers de planta baja fallaron\n" : "RESULTADO: los %d triggers de planta baja funcionan a pie\n", must_fail ? must_fail : must, must); return must_fail != 0;
}
