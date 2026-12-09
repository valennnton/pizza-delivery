/* Prueba en PC: carga un .bin PZW1 y dibuja un cuadro a PPM con un z-buffer simple.
 * gcc -O2 -Isrc tests/host_render.c src/pz_world.c -lm -o host_render
 * ./host_render generated/level1_world.bin out.ppm [x y z yaw_deg pitch_deg] */
#include "pz_world.h"
#include "../generated/level1_spawn.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define W 512
#define H 448
static uint8_t img[H][W][3]; static float zb[H][W];
static void tri(void *u, const float *a, const float *b, const float *c, uint32_t rgb)
{
    (void)u;
    float minx = fminf(a[0], fminf(b[0], c[0])), maxx = fmaxf(a[0], fmaxf(b[0], c[0]));
    float miny = fminf(a[1], fminf(b[1], c[1])), maxy = fmaxf(a[1], fmaxf(b[1], c[1]));
    int x0 = fmaxf(0, floorf(minx)), x1 = fminf(W - 1, ceilf(maxx)), y0 = fmaxf(0, floorf(miny)), y1 = fminf(H - 1, ceilf(maxy));
    float d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
    if (fabsf(d) < 1e-9f) return;
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
        float px = x + 0.5f, py = y + 0.5f;
        float l0 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d;
        float l1 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d;
        float l2 = 1 - l0 - l1;
        if (l0 < 0 || l1 < 0 || l2 < 0) continue;
        float z = l0 * a[2] + l1 * b[2] + l2 * c[2];
        if (z <= zb[y][x]) continue;
        zb[y][x] = z; img[y][x][0] = rgb >> 16; img[y][x][1] = rgb >> 8; img[y][x][2] = rgb;
    }
}
int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "uso: %s world.bin out.ppm [x y z yaw pitch]\n", argv[0]); return 1; }
    FILE *f = fopen(argv[1], "rb"); if (!f) { perror("open"); return 1; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    void *blob = aligned_alloc(128, (n + 127) & ~127L); if (fread(blob, 1, n, f) != (size_t)n) return 1; fclose(f);
    pz_world w; int r = pz_world_load(&w, blob, n); if (r) { fprintf(stderr, "load error %d\n", r); return 1; }
    printf("mundo: %u texturas, %u lotes, %u vertices, %u indices, escala %g\n", w.nTex, w.nBatch, w.nVerts, w.nIdx, w.scale);
    pz_cam cam = {L1_SPAWN_X, L1_SPAWN_Y, L1_SPAWN_Z, L1_SPAWN_YAW, 0};
    if (argc >= 8) { cam.x = atof(argv[3]); cam.y = atof(argv[4]); cam.z = atof(argv[5]); cam.yaw = atof(argv[6]) * 3.14159265f / 180; cam.pitch = atof(argv[7]) * 3.14159265f / 180; }
    pz_view v = {W, H, 75.0f, 0.3f, 120.0f, 100000, argc >= 9 ? atoi(argv[8]) : 1, 1};
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { img[y][x][0] = 25; img[y][x][1] = 25; img[y][x][2] = 40; zb[y][x] = 0; }
    pz_stats st; pz_draw_world(&w, &cam, &v, tri, NULL, &st);
    printf("lotes vistos %d, dibujados %d | triangulos dibujados %d, recortados %d, caras traseras %d\n", st.batches_seen, st.batches_drawn, st.tris_drawn, st.tris_clipped, st.tris_backface);
    FILE *o = fopen(argv[2], "wb"); fprintf(o, "P6\n%d %d\n255\n", W, H); fwrite(img, 1, sizeof img, o); fclose(o);
    pz_world_free(&w); return 0;
}
