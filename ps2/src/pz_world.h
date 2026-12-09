/* Cargador del formato PZW1 (generado por tools/convert_scene.py) + dibujado por callback.
 * C puro: compila igual en PC (tests/host_render.c) y en PS2 (ps2_main.c). */
#ifndef PZ_WORLD_H
#define PZ_WORLD_H
#include <stdint.h>
#include <stddef.h>

typedef struct { int16_t x, y, z, u, v; } pz_vert;
typedef struct { uint16_t w, h; uint32_t off; } pz_tex;
typedef struct { int16_t tex; uint16_t pad; uint32_t firstVert, vertCount, firstIdx, idxCount, color; } pz_batch;
typedef struct { float cx, cy, cz, radius; uint8_t r, g, b; } pz_binfo;

typedef struct {
    float scale;
    uint32_t nTex, nBatch, nVerts, nIdx;
    const pz_tex *tex;
    const pz_batch *batch;
    const pz_vert *verts;
    const uint16_t *idx;
    const uint8_t *texdata;
    pz_binfo *info;          /* calculado al cargar: esfera envolvente + color medio por lote */
} pz_world;

typedef struct { float x, y, z, yaw, pitch; } pz_cam;

typedef struct { int batches_seen, batches_drawn, tris_drawn, tris_clipped, tris_backface; } pz_stats;

/* tri callback: a,b,c = {sx, sy, depth(1/z escalado 0..65535)}; rgb = 0xRRGGBB */
typedef void (*pz_tri_fn)(void *user, const float *a, const float *b, const float *c, uint32_t rgb);

typedef struct {
    int width, height;       /* viewport */
    float fov_deg;           /* campo de vision horizontal */
    float znear, zfar;
    int tri_budget;          /* maximo de triangulos por cuadro */
    int cull_sign;           /* +1/-1: cual orientacion de pantalla es "cara frontal" */
    int fog;                 /* 1 = oscurecer con la distancia */
} pz_view;

/* devuelve 0 si ok. 'info' se reserva con malloc. */
int  pz_world_load(pz_world *w, const void *blob, size_t size);
void pz_world_free(pz_world *w);
void pz_draw_world(const pz_world *w, const pz_cam *cam, const pz_view *v, pz_tri_fn fn, void *user, pz_stats *st);

#endif
