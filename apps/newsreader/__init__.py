from __main__ import *
init_display(bit_depth=4)
ampule.routes.clear()

_sp = []
for i in range(16):
    try: _sp.append(palette[i])
    except: _sp.append(0)

import code

for i in range(16):
    try: palette[i] = _sp[i]
    except: pass
init_display(bit_depth=4)
