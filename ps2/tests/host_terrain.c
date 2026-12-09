/* gcc -O2 -Isrc tests/host_terrain.c src/pz_terrain.c -lm -o host_terrain && ./host_terrain */
#include "pz_terrain.h"
#include <stdio.h>
#include <stdlib.h>
static int fails = 0;
#define CHECK(c, ...) do { if (c) printf("ok: "); else { printf("FALLO: "); fails++; } printf(__VA_ARGS__); printf("\n"); } while (0)
static void *slurp(const char *f, long *n) { FILE *h = fopen(f, "rb"); if (!h) { perror(f); exit(1); } fseek(h, 0, SEEK_END); *n = ftell(h); fseek(h, 0, SEEK_SET); void *b = malloc(*n); if (fread(b, 1, *n, h) != (size_t)*n) exit(1); fclose(h); return b; }
int main(void)
{
    long n; pz_terrain t1, t2; float y;
    void *b1 = slurp("generated/level1_terrain.bin", &n); CHECK(pz_terrain_load(&t1, b1, n) == 0, "level1: carga (%dx%d muestras)", t1.nx, t1.nz);
    CHECK(pz_terrain_height(&t1, 101.39f, 7.57f, &y) && y == 0.0f, "level1: el punto de inicio (101.4, 7.6) esta sobre suelo plano y=%.2f", y);
    CHECK(pz_terrain_height(&t1, 100.0f, 90.0f, &y) && y == 0.0f, "level1: cerca de la casa el suelo es plano y=%.2f", y);
    CHECK(!pz_terrain_height(&t1, -5.0f, 10.0f, &y), "level1: fuera del terreno devuelve 'no hay terreno'");
    void *b2 = slurp("generated/level2_terrain.bin", &n); CHECK(pz_terrain_load(&t2, b2, n) == 0, "level2: carga (%dx%d muestras)", t2.nx, t2.nz);
    float c; pz_terrain_height(&t2, 100.0f, 100.0f, &c);
    CHECK(c < 0.5f, "level2: el centro del mapa es llano (y=%.2f)", c);
    float mx = 0; for (float x = 0; x <= 200; x += 5) { pz_terrain_height(&t2, x, 2.0f, &y); if (y > mx) mx = y; }
    CHECK(mx > 5.0f, "level2: el borde del mapa tiene colinas (altura maxima en z=2: %.1f m)", mx);
    printf(fails ? "RESULTADO: %d fallos\n" : "RESULTADO: todo ok\n", fails); return fails != 0;
}
