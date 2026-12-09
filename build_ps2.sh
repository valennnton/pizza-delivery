#!/bin/bash
# Compila PIZZA.ELF. Requiere ps2dev (ej: imagen docker "ps2dev/ps2dev" o tools/setup_ps2dev del repo de referencia)
export PS2DEV=${PS2DEV:-/usr/local/ps2dev}
export PS2SDK=${PS2SDK:-$PS2DEV/ps2sdk}
export GSKIT=${GSKIT:-$PS2DEV/gsKit}
export PATH=$PATH:$PS2DEV/bin:$PS2DEV/ee/bin:$PS2DEV/iop/bin:$PS2DEV/dvp/bin:$PS2SDK/bin
cd "$(dirname "$0")/ps2" && make clean && make
