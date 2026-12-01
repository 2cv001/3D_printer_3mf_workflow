# Maillages dans un fil à part : FreeCAD reste vivant, « Abandonner » rend la
# main tout de suite, les essais trop longs de l'estimation sont abandonnés.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import MACRO, FIX, OUT_ROOT

import os, re, sys, shutil, math, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
import FreeCAD, Part
from PySide import QtGui, QtCore

S = OUT_ROOT
LOG = open(os.path.join(S, "test_background.txt"), "w", encoding="utf-8")


def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n")
    LOG.flush()


app = QtGui.QApplication.instance() or QtGui.QApplication([])
OUT = os.path.join(S, "out_background")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)

src = open(MACRO, encoding="utf-8").read()
src = re.sub(r"^run_macro\(\)\s*$", "pass", src, count=1, flags=re.M)


def load():
    ns = {"__file__": MACRO, "__name__": "macro_under_test"}
    exec(compile(src, MACRO, "exec"), ns)
    ns["get_user_language"] = lambda: "fr"
    ns["INI_FILE"] = os.path.join(OUT, "test.ini")
    return ns


ns = load()
FAILS = []


def expect(c, m):
    log(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


doc = FreeCAD.newDocument("B")
A = doc.addObject("Part::Feature", "A")
A.Shape = Part.makeSphere(50)
T = doc.addObject("Part::Feature", "T")
T.Shape = Part.makeTorus(40, 10)
doc.recompute()
doc.saveAs(os.path.join(OUT, "proj.FCStd"))
HEAVY = (0.002, math.radians(3))   # sphère : 250 000 triangles, environ 8 s

# 1) Pendant un maillage, la boucle Qt tourne (fenêtre vivante)
# (première fenêtre créée avant : le chargement des polices hors écran prend 1 s)
warm = ns["_progress_dialog"]("x", True)
warm.close()
ticks = []
timer = QtCore.QTimer()
timer.timeout.connect(lambda: ticks.append(time.perf_counter()))
timer.start(50)
t0 = time.perf_counter()
ns["mesh_selection"]([A], ["A"], 0.005, math.radians(3), progress_text="essai", expected_seconds=2)
dt = time.perf_counter() - t0
timer.stop()
gaps = [b - a for a, b in zip(ticks, ticks[1:])]
log(f"maillage {dt:.1f}s, {len(ticks)} tics, plus grand trou {max(gaps or [0]):.2f}s")
expect(len(ticks) >= dt / 0.05 * 0.5 and max(gaps or [9]) < 0.5, "FreeCAD reste vivant pendant le maillage")

# 2) « Abandonner » pendant un vrai maillage : la main revient tout de suite
seen = {}


def click_abandon():
    dlg = [w for w in QtGui.QApplication.topLevelWidgets()
           if isinstance(w, QtGui.QProgressDialog) and w.isVisible()]
    if not dlg:
        QtCore.QTimer.singleShot(100, click_abandon)
        return
    seen["text"] = dlg[0].labelText()
    dlg[0].grab().save(os.path.join(S, "progress_dialog.png"))
    QtCore.QTimer.singleShot(300, dlg[0].cancel)


QtCore.QTimer.singleShot(100, click_abandon)
t0 = time.perf_counter()
try:
    ns["mesh_selection"]([A], ["A"], *HEAVY, progress_text="Maillage de la sélection", expected_seconds=8)
    abandoned = False
except ns["MeshAbandoned"]:
    abandoned = True
dt = time.perf_counter() - t0
log(f"abandon après {dt:.1f}s ; texte : {seen.get('text')!r}")
expect(abandoned and dt < 3, f"« Abandonner » rend la main tout de suite ({dt:.1f}s)")
expect("écoulé" in seen.get("text", ""), "la fenêtre affiche le temps écoulé et prévu")
expect(len(ns["_background_threads"]()) == 1, "le maillage abandonné est suivi en arrière-plan")
t0 = time.perf_counter()
ns["wait_abandoned_meshes"]()
log(f"attente de la fin du maillage abandonné : {time.perf_counter() - t0:.1f}s")
expect(not ns["_background_threads"](), "on attend sa fin avant de mailler à nouveau")

# 3) Estimation : jamais beaucoup plus que ESTIMATE_MAX_SECONDS, même aux réglages extrêmes
limit = ns["ESTIMATE_MAX_SECONDS"] + ns["ESTIMATE_GRACE_SECONDS"] + 1.0
for obj, d, a in ((T, 0.01, 0.1), (A, 0.001, 0.2), (T, 0.005, 1), (A, 0.0001, 3)):
    ns["wait_abandoned_meshes"]()
    t0 = time.perf_counter()
    model = ns["build_mesh_cost_model"]([obj], d, math.radians(a))
    dt = time.perf_counter() - t0
    n, sec = model.estimate(d, math.radians(a)) if model else (0, 0)
    heavy = n > ns["HEAVY_MESH_TRIANGLES"] or sec > ns["HEAVY_MESH_SECONDS"]
    log(f"{obj.Name} d={d} {a}° : estimation en {dt:.1f}s, {n} tri {sec:.0f}s")
    expect(dt < limit and heavy, f"{obj.Name} d={d} {a}° : estimation en {dt:.1f}s, maillage lourd signalé")
ns["wait_abandoned_meshes"]()

# 4) Export abandonné : retour aux options, rien d'écrit
ns2 = load()
ns2["show_message"] = lambda t, m: None
ns2["ask_heavy_mesh_dialog"] = lambda n, s: True
base = os.path.join(OUT, "A")
ns2["prepare_environment"] = lambda: ({}, doc, [A], ["A"], base, base + ".3mf", base + ".old.3mf",
                                      os.path.exists(base + ".3mf"))
ns2["get_user_options"] = lambda *a: (False, "C:/x/QIDIStudio/QIDIStudio.exe", "", False,
                                      HEAVY[0], HEAVY[1], False, [])
QtCore.QTimer.singleShot(100, click_abandon)
result = ns2["export_replace_geometry"]()
expect(result == "restart" and not os.path.exists(base + ".3mf"),
       f"export abandonné : retour aux options, rien d'écrit ({result})")
ns2["wait_abandoned_meshes"]()

log("ÉCHECS :", FAILS if FAILS else "aucun")
