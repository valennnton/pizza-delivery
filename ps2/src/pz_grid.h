/* Rejilla de colision 2.5D (formato PZG1, generado por tools/convert_grid.py). C puro. */
#ifndef PZ_GRID_H
#define PZ_GRID_H
#include <stdint.h>
#include <stddef.h>
#define PZ_GRID_NL 3
#define PZ_STEP 0.55f         /* subida max entre celdas vecinas: escalon real 0.4 + 0.15 de margen para que una rampa de 45 grados
                                 (0.5 m de subida por celda de 0.5 m) sea transitable pese a la cuantizacion por celdas */
#define PZ_RADIUS 0.3f        /* radio usado en las pruebas (el real es 0.4; celda = 0.5 m) */
typedef struct { int16_t h[PZ_GRID_NL]; uint8_t flags, pad; } pz_gcell;   /* h en 1/32 m; 0x7FFF = sin piso; flags bit i = piso i bloqueado */
typedef struct { float cs, ox, oz; int nx, nz, nl; const pz_gcell *cells; } pz_grid;

int pz_grid_load(pz_grid *g, const void *blob, size_t size);
/* piso transitable mas alto con altura <= y+PZ_STEP en (x,z); devuelve 1 y escribe *fy, o 0 si no hay */
int pz_grid_floor(const pz_grid *g, float x, float z, float y, float *fy);
/* 1 si un jugador (radio PZ_RADIUS) puede estar de pie en (x,z) viniendo de altura y; *fy = altura del piso */
int pz_grid_can_stand(const pz_grid *g, float x, float z, float y, float *fy);
/* mueve (x,y,z) por (dx,dz) con deslizamiento sobre paredes; devuelve 1 si se movio algo */
int pz_grid_move(const pz_grid *g, float *x, float *y, float *z, float dx, float dz);
#endif
