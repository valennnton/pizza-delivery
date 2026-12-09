#include "pz_world.h"
#include <stdlib.h>
#include <string.h>
#include <math.h>

int pz_world_load(pz_world *w, const void *blob, size_t size)
{
    const uint8_t *p = (const uint8_t *)blob;
    if (size < 24 || memcmp(p, "PZW1", 4) != 0) return -1;
    const uint32_t *h = (const uint32_t *)(p + 4);
    w->nTex = h[0]; w->nBatch = h[1]; w->nVerts = h[2]; w->nIdx = h[3];
    w->scale = *(const float *)(p + 20);
    size_t off = 24;
    w->tex = (const pz_tex *)(p + off);        off += (size_t)w->nTex * sizeof(pz_tex);
    w->batch = (const pz_batch *)(p + off);    off += (size_t)w->nBatch * sizeof(pz_batch);
    w->verts = (const pz_vert *)(p + off);     off += (size_t)w->nVerts * sizeof(pz_vert);
    w->idx = (const uint16_t *)(p + off);      off += (size_t)w->nIdx * 2;
    w->texdata = p + off;
    if (off > size) return -2;

    /* color medio de cada textura (para pintar color plano de momento) */
    uint8_t (*texavg)[3] = (uint8_t (*)[3])calloc(w->nTex ? w->nTex : 1, 3);
    for (uint32_t t = 0; t < w->nTex; t++) {
        const uint8_t *pal = w->texdata + w->tex[t].off;
        const uint8_t *ix = pal + 1024;
        uint32_t n = (uint32_t)w->tex[t].w * w->tex[t].h, s[3] = {0, 0, 0};
        for (uint32_t i = 0; i < n; i++) { const uint8_t *c = pal + ix[i] * 4; s[0] += c[0]; s[1] += c[1]; s[2] += c[2]; }
        if (n) for (int k = 0; k < 3; k++) texavg[t][k] = (uint8_t)(s[k] / n);
    }
    w->info = (pz_binfo *)calloc(w->nBatch ? w->nBatch : 1, sizeof(pz_binfo));
    if (!w->info) { free(texavg); return -3; }
    for (uint32_t b = 0; b < w->nBatch; b++) {
        const pz_batch *B = &w->batch[b];
        int16_t mn[3] = {32767, 32767, 32767}, mx[3] = {-32768, -32768, -32768};
        for (uint32_t i = 0; i < B->vertCount; i++) {
            const pz_vert *v = &w->verts[B->firstVert + i];
            int16_t c[3] = {v->x, v->y, v->z};
            for (int k = 0; k < 3; k++) { if (c[k] < mn[k]) mn[k] = c[k]; if (c[k] > mx[k]) mx[k] = c[k]; }
        }
        pz_binfo *I = &w->info[b];
        I->cx = (mn[0] + mx[0]) * 0.5f * w->scale; I->cy = (mn[1] + mx[1]) * 0.5f * w->scale; I->cz = (mn[2] + mx[2]) * 0.5f * w->scale;
        float dx = (mx[0] - mn[0]) * w->scale, dy = (mx[1] - mn[1]) * w->scale, dz = (mx[2] - mn[2]) * w->scale;
        I->radius = 0.5f * sqrtf(dx * dx + dy * dy + dz * dz);
        if (B->tex >= 0 && (uint32_t)B->tex < w->nTex) { I->r = texavg[B->tex][0]; I->g = texavg[B->tex][1]; I->b = texavg[B->tex][2]; }
        else { I->r = B->color & 255; I->g = (B->color >> 8) & 255; I->b = (B->color >> 16) & 255; }
    }
    free(texavg);
    return 0;
}

void pz_world_free(pz_world *w) { free(w->info); w->info = NULL; }

typedef struct { float d2; uint32_t b; } vis_t;
static int cmp_vis(const void *a, const void *b) { float x = ((const vis_t *)a)->d2, y = ((const vis_t *)b)->d2; return (x > y) - (x < y); }

typedef struct {
    const pz_view *v; float f, hx, hy; pz_tri_fn fn; void *user; pz_stats *st; const pz_binfo *I;
} draw_ctx;

/* proyecta y entrega un triangulo dado en coordenadas de camara (todas con z >= znear) */
static void emit_tri(draw_ctx *c, const float a[3], const float b[3], const float d[3])
{
    const float *Q[3] = {a, b, d}; float P[3][3], zsum = 0;
    for (int k = 0; k < 3; k++) {
        float zc = Q[k][2];
        P[k][0] = c->hx + c->f * Q[k][0] / zc; P[k][1] = c->hy - c->f * Q[k][1] / zc;
        P[k][2] = 65535.0f * c->v->znear / zc; zsum += zc;
    }
    float minx = P[0][0], maxx = minx, miny = P[0][1], maxy = miny;
    for (int k = 1; k < 3; k++) { if (P[k][0] < minx) minx = P[k][0]; if (P[k][0] > maxx) maxx = P[k][0]; if (P[k][1] < miny) miny = P[k][1]; if (P[k][1] > maxy) maxy = P[k][1]; }
    if (maxx < 0 || minx > c->v->width || maxy < 0 || miny > c->v->height) { c->st->tris_clipped++; return; }
    float area = (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1]);
    if (c->v->cull_sign * area <= 0) { c->st->tris_backface++; return; }
    float shade = 1.0f;
    if (c->v->fog) { shade = 1.0f - (zsum / 3.0f) / c->v->zfar; if (shade < 0.15f) shade = 0.15f; }
    uint32_t rgb = ((uint32_t)(c->I->r * shade) << 16) | ((uint32_t)(c->I->g * shade) << 8) | (uint32_t)(c->I->b * shade);
    c->fn(c->user, P[0], P[1], P[2], rgb);
    c->st->tris_drawn++;
}

void pz_draw_world(const pz_world *w, const pz_cam *cam, const pz_view *v, pz_tri_fn fn, void *user, pz_stats *st)
{
    pz_stats local; if (!st) st = &local; memset(st, 0, sizeof(*st));
    const float PI = 3.14159265f;
    float sy = sinf(cam->yaw), cy = cosf(cam->yaw), sp = sinf(cam->pitch), cp = cosf(cam->pitch);
    float F[3] = {cp * sy, sp, cp * cy}, R[3] = {cy, 0.0f, -sy}, U[3] = {-sp * sy, cp, -sp * cy};
    float tanh_ = tanf(v->fov_deg * 0.5f * PI / 180.0f);
    float tanv = tanh_ * (float)v->height / (float)v->width;
    draw_ctx ctx = { v, (v->width * 0.5f) / tanh_, v->width * 0.5f, v->height * 0.5f, fn, user, st, NULL };

    /* 1) cribar lotes: delante de la camara, dentro del campo de vision y de la distancia maxima */
    vis_t *vis = (vis_t *)malloc(sizeof(vis_t) * (w->nBatch ? w->nBatch : 1));
    int nv = 0;
    for (uint32_t b = 0; b < w->nBatch; b++) {
        const pz_binfo *I = &w->info[b]; st->batches_seen++;
        float dx = I->cx - cam->x, dy = I->cy - cam->y, dz = I->cz - cam->z;
        float zc = dx * F[0] + dy * F[1] + dz * F[2];
        float xc = dx * R[0] + dy * R[1] + dz * R[2];
        float yc = dx * U[0] + dy * U[1] + dz * U[2];
        float r = I->radius;
        if (zc + r < v->znear || zc - r > v->zfar) continue;
        if (fabsf(xc) > (zc + r) * tanh_ + r) continue;
        if (fabsf(yc) > (zc + r) * tanv + r) continue;
        vis[nv].d2 = dx * dx + dy * dy + dz * dz; vis[nv].b = b; nv++;
    }
    qsort(vis, nv, sizeof(vis_t), cmp_vis);   /* mas cercanos primero */

    /* 2) dibujar con presupuesto de triangulos; los que cruzan el plano cercano se recortan */
    for (int q = 0; q < nv && st->tris_drawn < v->tri_budget; q++) {
        const pz_batch *B = &w->batch[vis[q].b]; ctx.I = &w->info[vis[q].b];
        st->batches_drawn++;
        uint32_t base = B->firstVert;
        for (uint32_t t = 0; t + 2 < B->idxCount && st->tris_drawn < v->tri_budget; t += 3) {
            float C[3][3]; int nin = 0;
            for (int k = 0; k < 3; k++) {
                const pz_vert *V = &w->verts[base + w->idx[B->firstIdx + t + k]];
                float dx = V->x * w->scale - cam->x, dy = V->y * w->scale - cam->y, dz = V->z * w->scale - cam->z;
                C[k][0] = dx * R[0] + dy * R[1] + dz * R[2];
                C[k][1] = dx * U[0] + dy * U[1] + dz * U[2];
                C[k][2] = dx * F[0] + dy * F[1] + dz * F[2];
                if (C[k][2] >= v->znear) nin++;
            }
            if (nin == 3) { emit_tri(&ctx, C[0], C[1], C[2]); continue; }
            if (nin == 0) { st->tris_clipped++; continue; }
            /* recorte contra el plano z = znear (Sutherland-Hodgman): 3 vertices -> 3 o 4 */
            float O[4][3]; int n = 0;
            for (int k = 0; k < 3; k++) {
                const float *a = C[k], *b = C[(k + 1) % 3];
                int ain = a[2] >= v->znear, bin = b[2] >= v->znear;
                if (ain) { O[n][0] = a[0]; O[n][1] = a[1]; O[n][2] = a[2]; n++; }
                if (ain != bin) { float u = (v->znear - a[2]) / (b[2] - a[2]); O[n][0] = a[0] + (b[0] - a[0]) * u; O[n][1] = a[1] + (b[1] - a[1]) * u; O[n][2] = v->znear; n++; }
            }
            if (n >= 3) emit_tri(&ctx, O[0], O[1], O[2]);
            if (n == 4) emit_tri(&ctx, O[0], O[2], O[3]);
        }
    }
    free(vis);
}
