# Précision et tolérance angulaire propres à chaque projet : fichier ini dans
# le dossier du projet FreeCAD, une section par fichier .FCStd.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import MACRO, OUT_ROOT

import re, math, shutil

LOG = open(os.path.join(OUT_ROOT, "test_project_settings.txt"), "w", encoding="utf-8")


def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n")
    LOG.flush()


OUT = os.path.join(OUT_ROOT, "out_project_settings")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(os.path.join(OUT, "projet"))
INI = os.path.join(OUT, "general.ini")
open(INI, "w", encoding="utf-8").write(
    "[Settings]\nlinear_deflection = 0.35\nangular_deflection_deg = 40.0\n")

src = open(MACRO, encoding="utf-8").read()
src = re.sub(r"^run_macro\(\)\s*$", "pass", src, count=1, flags=re.M)
ns = {"__file__": MACRO, "__name__": "macro_under_test"}
exec(compile(src, MACRO, "exec"), ns)
ns["INI_FILE"] = INI
FAILS = []


def expect(c, m):
    log(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


A = os.path.join(OUT, "projet", "pièce A.FCStd")
B = os.path.join(OUT, "projet", "pièce B.FCStd")
INI_A = os.path.join(OUT, "projet", "pièce A.ini")
INI_B = os.path.join(OUT, "projet", "pièce B.ini")

# La fenêtre est remplacée : on note les réglages proposés, on renvoie ceux « saisis »
seen = {}
typed = {}


def fake_dialog(slicer, linear, angular, ignore, *a):
    seen["linear"], seen["angular"] = linear, angular
    return (False, slicer, "", False, typed["linear"], typed["angular"], ignore, [])


ns["ask_user_options"] = fake_dialog


def options(project_file, linear, angular_deg):
    typed["linear"], typed["angular"] = linear, math.radians(angular_deg)
    cfg = ns["load_config"]()
    ns["get_user_options"](cfg, os.path.join(OUT, "projet", "x.3mf"), [], [], project_file)
    return seen["linear"], math.degrees(seen["angular"])


# 1) Projet sans réglages : ceux du ini général
lin, ang = options(A, 0.05, 10)
expect(abs(lin - 0.35) < 1e-9 and abs(ang - 40) < 1e-6, f"A sans réglages : ini général proposé ({lin}, {ang:.2f})")
expect(os.path.exists(INI_A), "ini du projet créé à côté du projet, du même nom")

# 2) Le projet A retrouve ses réglages
lin, ang = options(A, 0.05, 10)
expect(abs(lin - 0.05) < 1e-9 and abs(ang - 10) < 1e-6, f"A retrouve ses réglages ({lin}, {ang:.2f})")

# 3) B, dans le même dossier, n'a pas encore de réglages : derniers réglages (ini général)
lin, ang = options(B, 0.2, 30)
expect(abs(lin - 0.05) < 1e-9 and abs(ang - 10) < 1e-6, f"B sans réglages : derniers réglages ({lin}, {ang:.2f})")

# 4) A garde les siens après le passage de B
lin, ang = options(A, 0.05, 10)
expect(abs(lin - 0.05) < 1e-9 and abs(ang - 10) < 1e-6, f"A garde ses réglages après B ({lin}, {ang:.2f})")
lin, ang = options(B, 0.2, 30)
expect(abs(lin - 0.2) < 1e-9 and abs(ang - 30) < 1e-6, f"B retrouve les siens ({lin}, {ang:.2f})")

txt_a = open(INI_A, encoding="utf-8").read()
txt_b = open(INI_B, encoding="utf-8").read()
log(txt_a)
log(txt_b)
expect("linear_deflection = 0.05" in txt_a and "linear_deflection = 0.2" in txt_b,
       "un ini par projet (pièce A.ini, pièce B.ini)")

# 5) Sans fichier de projet : rien n'est écrit, pas d'erreur
expect(ns["load_project_settings"](None) == {} and ns["save_project_settings"](None, 1, 1) is None,
       "sans fichier de projet : ignoré")

log("ÉCHECS :", FAILS if FAILS else "aucun")
