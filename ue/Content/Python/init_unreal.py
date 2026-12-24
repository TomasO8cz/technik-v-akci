"""Spouští se sama při startu editoru: hlídá ue/Saved/cmd/*.py a spouští je v editoru.

Díky tomu jdou skripty pouštět do už otevřeného editoru bez síťového rozhraní.
"""
import os
import traceback

import unreal

CMD_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "cmd")
_state = {"t": 0.0}


def _tick(dt):
    _state["t"] += dt
    if _state["t"] < 0.5:
        return
    _state["t"] = 0.0
    if not os.path.isdir(CMD_DIR):
        return
    for name in sorted(os.listdir(CMD_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(CMD_DIR, name)
        done = path + ".done"
        try:
            os.replace(path, done)
        except OSError:
            continue
        result = "OK"
        try:
            with open(done, encoding="utf-8") as f:
                code = f.read()
            exec(compile(code, name, "exec"), {"__name__": "__main__"})
        except Exception:
            result = traceback.format_exc()
            unreal.log_error(result)
        with open(path + ".log", "w", encoding="utf-8") as f:
            f.write(result)


unreal.register_slate_post_tick_callback(_tick)
