/* Cajas orientadas (OBB) para triggers y bloqueos. C puro (PC y PS2). */
#ifndef PZ_COLLIDE_H
#define PZ_COLLIDE_H
typedef struct {
    float c[3];          /* centro en mundo */
    float ax[9];         /* 3 ejes locales (filas) expresados en mundo */
    float h[3];          /* semi-extensiones */
    unsigned char trigger;   /* 1 = zona que dispara un script; 0 = bloqueo solido */
    unsigned char script;    /* PZ_SCRIPT_* (0 = ninguno) */
} pz_obb;

/* 1 si el punto p esta dentro de la caja (con margen 'pad' en metros) */
static inline int pz_obb_contains(const pz_obb *o, const float p[3], float pad)
{
    float d[3] = {p[0] - o->c[0], p[1] - o->c[1], p[2] - o->c[2]};
    for (int k = 0; k < 3; k++) {
        float t = d[0] * o->ax[k * 3] + d[1] * o->ax[k * 3 + 1] + d[2] * o->ax[k * 3 + 2];
        if (t < -(o->h[k] + pad) || t > (o->h[k] + pad)) return 0;
    }
    return 1;
}
/* En Unity, OnTriggerEnter salta cuando la CAPSULA del jugador (radio 0.4) toca la caja, no solo su centro. */
#define PZ_TRIGGER_PAD 0.35f
/* indice de la primera caja trigger tocada por el jugador en p (con margen 'pad'), o -1 */
static inline int pz_find_trigger(const pz_obb *boxes, int n, const float p[3], float pad)
{
    for (int i = 0; i < n; i++) if (boxes[i].trigger && pz_obb_contains(&boxes[i], p, pad)) return i;
    return -1;
}
#endif
