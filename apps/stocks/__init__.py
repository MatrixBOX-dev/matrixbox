from __main__ import *
init_display(bit_depth=5)
ampule.routes.clear()

_sp = []
for i in range(12):
    try: _sp.append(palette[i])
    except: _sp.append(0)

import code

for i in range(12):
    try: palette[i] = _sp[i]
    except: pass
init_display(bit_depth=4)
