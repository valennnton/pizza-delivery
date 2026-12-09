#include "pz_terrain.h"
#include <string.h>
#include <math.h>
int pz_terrain_load(pz_terrain *t, const void *blob, size_t size)
{
    const uint8_t *p = (const uint8_t *)blob;
    if (size < 28 || memcmp(p, "PZT1", 4) != 0) return -1;
    t->nx = *(const int32_t *)(p + 4); t->nz = *(const int32_t *)(p + 8);
    t->x0 = *(const float *)(p + 12); t->z0 = *(const float *)(p + 16);
    t->dx = *(const float *)(p + 20); t->dz = *(const float *)(p + 24);
    if (size < 28 + (size_t)t->nx * t->nz * 2) return -2;
    t->h = (const int16_t *)(p + 28);
    return 0;
}
int pz_terrain_height(const pz_terrain *t, float x, float z, float *y)
{
    float u = (x - t->x0) / t->dx, v = (z - t->z0) / t->dz;
    *y = 0.0f;
    if (u < 0 || v < 0 || u > t->nx - 1 || v > t->nz - 1) return 0;
    int i = (int)floorf(u), j = (int)floorf(v);
    if (i > t->nx - 2) i = t->nx - 2;
    if (j > t->nz - 2) j = t->nz - 2;
    float fu = u - i, fv = v - j;
    const int16_t *a = t->h + j * t->nx + i, *b = a + t->nx;
    float h = (a[0] * (1 - fu) * (1 - fv) + a[1] * fu * (1 - fv) + b[0] * (1 - fu) * fv + b[1] * fu * fv) / 64.0f;
    *y = h; return 1;
}
