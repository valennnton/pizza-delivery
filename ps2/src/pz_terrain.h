/* Terreno (heightmap) formato PZT1, generado por tools/convert_terrain.py. C puro. */
#ifndef PZ_TERRAIN_H
#define PZ_TERRAIN_H
#include <stdint.h>
#include <stddef.h>
typedef struct { int nx, nz; float x0, z0, dx, dz; const int16_t *h; /* 1/64 m */ } pz_terrain;
int  pz_terrain_load(pz_terrain *t, const void *blob, size_t size);
/* altura bilineal en (x,z). Devuelve 1 si el punto esta dentro del terreno, 0 si no (entonces *y = 0). */
int  pz_terrain_height(const pz_terrain *t, float x, float z, float *y);
#endif
