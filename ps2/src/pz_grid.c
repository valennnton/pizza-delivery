#include "pz_grid.h"
#include <string.h>
#include <math.h>
int pz_grid_load(pz_grid *g, const void *blob, size_t size)
{
    const uint8_t *p = (const uint8_t *)blob;
    if (size < 28 || memcmp(p, "PZG1", 4) != 0) return -1;
    g->cs = *(const float *)(p + 4); g->ox = *(const float *)(p + 8); g->oz = *(const float *)(p + 12);
    g->nx = *(const int32_t *)(p + 16); g->nz = *(const int32_t *)(p + 20); g->nl = *(const int32_t *)(p + 24);
    if (g->nl != PZ_GRID_NL) return -2;
    if (size < 28 + (size_t)g->nx * g->nz * sizeof(pz_gcell)) return -3;
    g->cells = (const pz_gcell *)(p + 28);
    return 0;
}
int pz_grid_floor(const pz_grid *g, float x, float z, float y, float *fy)
{
    int i = (int)floorf((x - g->ox) / g->cs), j = (int)floorf((z - g->oz) / g->cs);
    if (i < 0 || j < 0 || i >= g->nx || j >= g->nz) return 0;
    const pz_gcell *c = &g->cells[j * g->nx + i];
    int found = 0; float best = 0;
    for (int l = 0; l < PZ_GRID_NL; l++) {
        if (c->h[l] == 0x7FFF || (c->flags >> l & 1)) continue;
        float h = c->h[l] / 32.0f;
        if (h <= y + PZ_STEP && (!found || h > best)) { best = h; found = 1; }
    }
    if (found) *fy = best;
    return found;
}
int pz_grid_can_stand(const pz_grid *g, float x, float z, float y, float *fy)
{
    static const float ox[5] = {0, PZ_RADIUS, -PZ_RADIUS, 0, 0}, oz[5] = {0, 0, 0, PZ_RADIUS, -PZ_RADIUS};
    float f0 = 0;
    for (int k = 0; k < 5; k++) {
        float f;
        if (!pz_grid_floor(g, x + ox[k], z + oz[k], y, &f)) return 0;
        if (k == 0) f0 = f;
    }
    *fy = f0; return 1;
}
int pz_grid_move(const pz_grid *g, float *x, float *y, float *z, float dx, float dz)
{
    float fy;
    if (pz_grid_can_stand(g, *x + dx, *z + dz, *y, &fy)) { *x += dx; *z += dz; *y = fy; return 1; }
    if (dx != 0 && pz_grid_can_stand(g, *x + dx, *z, *y, &fy)) { *x += dx; *y = fy; return 1; }   /* deslizar en X */
    if (dz != 0 && pz_grid_can_stand(g, *x, *z + dz, *y, &fy)) { *z += dz; *y = fy; return 1; }   /* deslizar en Z */
    return 0;
}
