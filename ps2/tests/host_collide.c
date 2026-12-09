/* Prueba en PC: gcc -Isrc -Igenerated tests/host_collide.c -o host_collide && ./host_collide */
#include <stdio.h>
#include <string.h>
#include "level1_colliders.h"
#include "level2_colliders.h"
#include "level1_spawn.h"
static int fails = 0;
#define CHECK(c, msg) do { if (!(c)) { printf("FALLO: %s\n", msg); fails++; } else printf("ok: %s\n", msg); } while (0)
int main(void)
{
    /* 1) cada trigger debe contener su propio centro */
    int nt = 0, self_ok = 1;
    for (int i = 0; i < LEVEL1_NBOXES; i++) if (level1_boxes[i].trigger) { nt++; if (!pz_obb_contains(&level1_boxes[i], level1_boxes[i].c, 0.0f)) self_ok = 0; }
    printf("level1: %d cajas, %d triggers\n", LEVEL1_NBOXES, nt);
    CHECK(self_ok, "cada trigger contiene su centro");
    /* 2) el punto de inicio del jugador no debe disparar nada */
    float sp[3] = {L1_SPAWN_X, L1_SPAWN_Y, L1_SPAWN_Z};
    CHECK(pz_find_trigger(level1_boxes, LEVEL1_NBOXES, sp, 0.0f) < 0, "el punto de inicio no dispara triggers");
    /* 3) el centro del trigger 'phone' (81.1, 1.1, 89.8) debe disparar attendPhone */
    float ph[3] = {81.1f, 1.1f, 89.8f};
    int i = pz_find_trigger(level1_boxes, LEVEL1_NBOXES, ph, 0.0f);
    CHECK(i >= 0 && level1_boxes[i].script == PZ_SCRIPT_ATTENDPHONE, "estar junto al telefono dispara attendPhone");
    /* 4) la mesa donde se deja la pizza */
    float tb[3] = {95.6f, 0.9f, 94.3f};
    i = pz_find_trigger(level1_boxes, LEVEL1_NBOXES, tb, 0.0f);
    CHECK(i >= 0 && level1_boxes[i].script == PZ_SCRIPT_PLACEPIZZA, "la mesa dispara PlacePizza");
    /* 5) level2: llegada a la pila de pizzas = fin */
    float pz[3] = {162.8f, 2.6f, 179.4f};
    i = pz_find_trigger(level2_boxes, LEVEL2_NBOXES, pz, 0.0f);
    CHECK(i >= 0 && level2_boxes[i].script == PZ_SCRIPT_PIZZAPILE, "level2: la pila de pizzas dispara el final");
    printf(fails ? "RESULTADO: %d fallos\n" : "RESULTADO: todo ok\n", fails);
    return fails != 0;
}
