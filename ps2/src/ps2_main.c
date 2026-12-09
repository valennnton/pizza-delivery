/* Pizza Delivery PS2 - paso 2: carga level1_world.bin y lo recorre en primera persona.
 *   Stick izq = mover | Stick der = mirar | Arriba/Abajo = +/- triangulos por cuadro | Start = reiniciar | Select = caminar <-> volar
 * ESTADO: sin compilar en PS2 (la logica de mundo/camara SI esta probada en PC: tests/host_render.c).
 * Si GitHub Actions marca errores de API de gsKit/PS2SDK, pegarlos y se corrigen. */
#include <kernel.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <sifrpc.h>
#include <loadfile.h>
#include <iopcontrol.h>
#include <sbv_patches.h>
#include <libpad.h>
#include <gsKit.h>
#include <dmaKit.h>
#include <gsToolkit.h>
#include "pz_world.h"
#include "pz_grid.h"
#include "level1_colliders.h"
#include "level1_spawn.h"

extern unsigned char sio2_start[], sio2_end[];
extern unsigned char pad_start[],  pad_end[];
extern unsigned char audsrv_start[], audsrv_end[];
extern unsigned char world_start[], world_end[];
extern unsigned char grid_start[], grid_end[];

#define SCREEN_W 512
#define SCREEN_H 448

static char padbuf[256] __attribute__((aligned(64)));
static GSGLOBAL *gs;

static void init_iop(void)
{
    SifInitRpc(0);
    SifIopReset("", 0);
    while (!SifIopSync()) {}
    SifInitRpc(0);
    sbv_patch_enable_lmb();
    sbv_patch_disable_prefix_check();
    SifExecModuleBuffer(sio2_start, sio2_end - sio2_start, 0, NULL, NULL);
    SifExecModuleBuffer(pad_start,  pad_end  - pad_start,  0, NULL, NULL);
    (void)audsrv_start; (void)audsrv_end;   /* audio: paso posterior */
}

static void init_gs(void)
{
    /* pool grande: cada triangulo gouraud 3D ocupa ~112 bytes de lista GIF */
    gs = gsKit_init_global_custom(2 * 1024 * 1024, 16 * 1024);
    gs->Mode = GS_MODE_NTSC;
    gs->Interlace = GS_INTERLACED;
    gs->Field = GS_FIELD;
    gs->Width = SCREEN_W;
    gs->Height = SCREEN_H;
    gs->PSM = GS_PSM_CT16;
    gs->PSMZ = GS_PSMZ_16S;
    gs->DoubleBuffering = GS_SETTING_ON;
    gs->ZBuffering = GS_SETTING_ON;
    dmaKit_init(D_CTRL_RELE_OFF, D_CTRL_MFD_OFF, D_CTRL_STS_UNSPEC,
                D_CTRL_STD_OFF, D_CTRL_RCYC_8, 1 << DMA_CHANNEL_GIF);
    dmaKit_chan_init(DMA_CHANNEL_GIF);
    gsKit_init_screen(gs);
    gsKit_set_test(gs, GS_ZTEST_ON);
    gsKit_mode_switch(gs, GS_ONESHOT);
}

/* callback de dibujo: un triangulo ya proyectado a pantalla */
static void draw_tri(void *user, const float *a, const float *b, const float *c, uint32_t rgb)
{
    (void)user;
    u64 col = GS_SETREG_RGBAQ((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255, 0x80, 0x00);
    gsKit_prim_triangle_gouraud_3d(gs,
        a[0], a[1], (int)a[2],
        b[0], b[1], (int)b[2],
        c[0], c[1], (int)c[2],
        col, col, col);
}

static float dead(int v)   /* stick 0..255 -> -1..1 con zona muerta */
{
    float f = ((int)v - 128) / 128.0f;
    if (f > -0.2f && f < 0.2f) return 0.0f;
    return f;
}

int main(void)
{
    init_iop();
    padInit(0);
    padPortOpen(0, 0, padbuf);
    while (padGetState(0, 0) != PAD_STATE_STABLE) {}
    padSetMainMode(0, 0, PAD_MMODE_DUALSHOCK, PAD_MMODE_LOCK);   /* activa sticks analogicos */

    init_gs();

    pz_world world;
    int r = pz_world_load(&world, world_start, (size_t)(world_end - world_start));
    printf("PIZZA: pz_world_load = %d (%u lotes, %u vertices)\n", r, world.nBatch, world.nVerts);

    pz_grid grid;
    r = pz_grid_load(&grid, grid_start, (size_t)(grid_end - grid_start));
    printf("PIZZA: pz_grid_load = %d (%dx%d celdas de %.2f m)\n", r, grid.nx, grid.nz, grid.cs);

    pz_cam cam = { L1_SPAWN_X, L1_SPAWN_Y, L1_SPAWN_Z, L1_SPAWN_YAW, 0.0f };
    pz_view view = { SCREEN_W, SCREEN_H, 75.0f, 0.3f, 120.0f, 6000, 1, 1 };
    const float dt = 1.0f / 30.0f;              /* paso fijo; con temporizador real en la fase de optimizacion */
    const float EYE_H = 1.9f;                   /* altura de ojos sobre el piso (capsula de 2.0 m, camara a +0.91 del centro) */
    float feet_y = 0.0f; pz_grid_floor(&grid, cam.x, cam.z, 0.5f, &feet_y);
    cam.y = feet_y + EYE_H;
    int walk = 1, last_trig = -1;
    static unsigned char solid_on[LEVEL1_NBOXES];     /* cajas solidas activas (la historia las enciende/apaga) */
    for (int i = 0; i < LEVEL1_NBOXES; i++) solid_on[i] = 1;
    unsigned prev_btn = 0; int frame = 0;
    struct padButtonStatus pad;

    for (;;) {
        if (padGetState(0, 0) == PAD_STATE_STABLE && padRead(0, 0, &pad)) {
            float mx = dead(pad.ljoy_h), mz = -dead(pad.ljoy_v);
            float lx = dead(pad.rjoy_h), ly = -dead(pad.rjoy_v);
            cam.yaw   += lx * 2.0f * dt;
            cam.pitch += ly * 1.5f * dt;
            if (cam.pitch > 1.2f) cam.pitch = 1.2f;
            if (cam.pitch < -1.2f) cam.pitch = -1.2f;
            float speed = 4.0f * dt;
            float sy = sinf(cam.yaw), cy = cosf(cam.yaw);
            float dx = (sy * mz + cy * mx) * speed;    /* adelante = (sin yaw, cos yaw) en el plano XZ */
            float dz = (cy * mz - sy * mx) * speed;
            if (!walk) { cam.x += dx; cam.z += dz; }
            else if (dx != 0.0f || dz != 0.0f) {
                float x = cam.x, z = cam.z, fy = feet_y;
                if (pz_grid_move(&grid, &x, &fy, &z, dx, dz)) {
                    /* cajas solidas (bloqueos de la historia): si el nuevo punto cae dentro de una, se cancela el paso */
                    float p[3] = { x, fy + 1.0f, z }; int blocked = 0;
                    for (int i = 0; i < LEVEL1_NBOXES; i++)
                        if (solid_on[i] && !level1_boxes[i].trigger && pz_obb_contains(&level1_boxes[i], p, PZ_RADIUS)) { blocked = 1; break; }
                    if (!blocked) { cam.x = x; cam.z = z; feet_y = fy; }
                }
            }
            if (walk) cam.y += ((feet_y + EYE_H) - cam.y) * 0.35f;   /* suaviza subir/bajar escalones */

            unsigned btn = 0xffff ^ pad.btns, pressed = btn & ~prev_btn; prev_btn = btn;
            if (pressed & PAD_UP)   { view.tri_budget += 1000; printf("PIZZA: presupuesto %d\n", view.tri_budget); }
            if (pressed & PAD_DOWN) { view.tri_budget -= 1000; if (view.tri_budget < 1000) view.tri_budget = 1000; printf("PIZZA: presupuesto %d\n", view.tri_budget); }
            if (pressed & PAD_SELECT) { walk = !walk; printf("PIZZA: modo %s\n", walk ? "caminar" : "volar"); if (walk) { pz_grid_floor(&grid, cam.x, cam.z, cam.y - EYE_H + 0.5f, &feet_y); } }
            if (pressed & PAD_START) { cam.x = L1_SPAWN_X; cam.z = L1_SPAWN_Z; cam.yaw = L1_SPAWN_YAW; cam.pitch = 0; pz_grid_floor(&grid, cam.x, cam.z, 0.5f, &feet_y); cam.y = feet_y + EYE_H; }
        }
        /* triggers: avisar al entrar en una zona (la logica de la historia se engancha aqui) */
        { float p[3] = { cam.x, (walk ? feet_y : cam.y - EYE_H) + 1.0f, cam.z };
          int t = pz_find_trigger(level1_boxes, LEVEL1_NBOXES, p, PZ_TRIGGER_PAD);
          if (t != last_trig) { if (t >= 0) printf("PIZZA: entro al trigger %d (script %d)\n", t, level1_boxes[t].script); last_trig = t; } }

        gsKit_clear(gs, GS_SETREG_RGBAQ(0x0A, 0x0A, 0x14, 0x80, 0x00));
        pz_stats st;
        pz_draw_world(&world, &cam, &view, draw_tri, NULL, &st);
        gsKit_queue_exec(gs);
        gsKit_sync_flip(gs);

        if ((++frame % 120) == 0)
            printf("PIZZA: pos %.1f %.1f %.1f | lotes %d/%d | tris %d (recortados %d, traseras %d)\n",
                   cam.x, cam.y, cam.z, st.batches_drawn, st.batches_seen, st.tris_drawn, st.tris_clipped, st.tris_backface);
    }
    return 0;
}
