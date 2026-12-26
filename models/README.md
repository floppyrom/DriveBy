# Models: the references the drives' code is checked against

The drives' work in two of the parts, as models in Python and as the 6502 code that is checked
against them. A model computes exactly what the drives compute, in the same integers, so a drive's
output can be compared byte for byte, in py65 and in x64sc.

| Folder | What |
| --- | --- |
| `jelly/` | the jelly creatures. `model.py`: the physics (position based dynamics of four rings of 8 points). `draw.py`: what a drawing drive sends and what the C64 makes of it; `rock.py` and `rocktab.py`: the characters where a jelly lies on the rock. `volcano.py`: the game that the C64 plays with them, and the whole picture. `phys.s`, `rend.s`: the drive code that `parts/jelly` includes. `check_phys.py`, `check_render.py`: that code in py65 against the models |
| `joystick/` | the joystick. `sprite.py`: the scene, rendered offline (the base; the stick as a sprite of surface normals). `joystick.py`: the live model, in multicolour pixels. `kernel.py`, `kernel.s`: the drives' kernels. `check_kernel.py`: the kernels in py65 against the model |

The other parts keep their model beside their code: `parts/flock/flock.py`, `parts/end/model.py`,
`parts/intro/sand/model.py`, `parts/film/fx.py`.

    python3 models/jelly/check_phys.py 120        # 120 frames x 4 blobs, every byte
    python3 models/jelly/check_render.py 200 1    # 200 pictures' units from the second drawing drive
    python3 models/joystick/check_kernel.py       # the kernels' packets (after models/joystick/sprite.py)
