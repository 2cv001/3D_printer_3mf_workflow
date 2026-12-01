# Sauvegardes datées du 3MF : pas de nouvelle sauvegarde quand le contenu
# n'a pas changé (empreintes CRC du zip), même si l'archive est réécrite.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import MACRO, OUT_ROOT

import re, shutil, time, zipfile

LOG = open(os.path.join(OUT_ROOT, "test_backups.txt"), "w", encoding="utf-8")


def log(*a):
    LOG.write(" ".join(str(x) for x in a) + "\n")
    LOG.flush()


OUT = os.path.join(OUT_ROOT, "out_backups")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)

src = open(MACRO, encoding="utf-8").read()
src = re.sub(r"^run_macro\(\)\s*$", "pass", src, count=1, flags=re.M)
ns = {"__file__": MACRO, "__name__": "macro_under_test"}
exec(compile(src, MACRO, "exec"), ns)
FAILS = []


def expect(c, m):
    log(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


BASE = os.path.join(OUT, "Body")
FC = BASE + ".3mf"


def write_3mf(temperature, date=(2026, 1, 1, 0, 0, 0)):
    with zipfile.ZipFile(FC, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("3D/3dmodel.model", date), "<model>maillage</model>")
        z.writestr(zipfile.ZipInfo("Metadata/plate.config", date), f"temperature = {temperature}\n")


def backups():
    return sorted(f for f in os.listdir(OUT) if f.startswith("Body.old."))


def rotate():
    ns["rotate_old_backups"](BASE, 3)
    time.sleep(1.1)   # sauvegardes datées à la seconde


write_3mf(210)
rotate()
expect(len(backups()) == 1, f"première sauvegarde ({backups()})")

rotate()
expect(len(backups()) == 1, f"3MF inchangé : pas de nouvelle sauvegarde ({backups()})")

# Même contenu, archive réécrite avec d'autres dates internes
write_3mf(210, date=(2026, 6, 6, 6, 6, 6))
rotate()
expect(len(backups()) == 1, f"même contenu, autres dates internes : pas de sauvegarde ({backups()})")

# Une seule valeur changée, même taille de fichier
size_before = os.path.getsize(FC)
write_3mf(215)
expect(os.path.getsize(FC) == size_before, "valeur changée sans changer la taille du fichier")
rotate()
expect(len(backups()) == 2, f"valeur changée : nouvelle sauvegarde ({backups()})")

# Retour à un contenu déjà sauvegardé (même s'il n'est pas le plus récent)
write_3mf(210)
rotate()
expect(len(backups()) == 2, f"contenu déjà sauvegardé : pas de doublon ({backups()})")
first = os.path.join(OUT, backups()[0])
expect(ns["_list_backups"](BASE)[0] == first, "cette sauvegarde redevient la plus récente")

# Le maximum reste respecté
for t in (220, 225, 230):
    write_3mf(t)
    rotate()
expect(len(backups()) == 3, f"3 sauvegardes au plus ({backups()})")

# Fichier qui n'est pas une archive : toujours sauvegardé
open(FC, "w").write("pas un zip")
before = backups()
rotate()
expect(backups() != before, "fichier illisible comme zip : sauvegardé quand même")

log("ÉCHECS :", FAILS if FAILS else "aucun")
