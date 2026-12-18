#!/usr/bin/env python3
"""Prepare verified replacements on an isolated local Git branch; no commit or push."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description="Aplicar adaptación en una rama Git local nueva.")
parser.add_argument("repo", type=Path, help="Carpeta del repositorio Git original")
parser.add_argument("--branch", default="vercel", help="Nombre de la rama NUEVA")
args = parser.parse_args()
source = Path(__file__).resolve().parent
repo = args.repo.resolve()

def git(*cmd, check=True):
    result = subprocess.run(["git", "-C", str(repo), *cmd], check=check, text=True, capture_output=True)
    return result.stdout.strip() if check else result

def die(message):
    raise SystemExit(message)

if repo == source:
    die("Usá otra carpeta para el repo original, no la carpeta del ZIP.")
try:
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
except (OSError, subprocess.CalledProcessError):
    die("No se encontró un repositorio Git válido.")
if repo != root:
    die("Indicá la raíz del repositorio.")
if git("status", "--porcelain"):
    die("El repositorio tiene cambios locales. Guardalos antes de ejecutar el script.")
if git("check-ref-format", "--branch", args.branch, check=False).returncode:
    die("Nombre de rama inválido.")
if git("show-ref", "--verify", f"refs/heads/{args.branch}", check=False).returncode == 0:
    die("La rama local ya existe. Usá otro nombre con --branch.")
manifest = json.loads((source / "adaptacion-manifest.json").read_text(encoding="utf-8"))
errors = []
for path, expected in {**manifest["replacements"], **manifest["untrack"]}.items():
    result = git("rev-parse", "--verify", f"HEAD:{path}", check=False)
    actual = result.stdout.strip() if result.returncode == 0 else None
    if actual != expected:
        errors.append(path)
    if expected is None and (repo / path).exists():
        errors.append(path + " (archivo local existente)")
for path in manifest["replacements"]:
    if not (source / path).is_file():
        errors.append(path + " (falta en el ZIP)")
if errors:
    die("La revisión no coincide; no se modificó nada:\n" + "\n".join(errors))
git("switch", "-c", args.branch)
for path in manifest["replacements"]:
    dest = repo / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / path, dest)
    git("add", "--", path)
for path, sha in manifest["untrack"].items():
    if sha:
        git("rm", "--cached", "--", path)
print(f"Rama local '{args.branch}' preparada; main no se modificó.")
print("Revisá con git status y git diff --cached --stat. No se realizó commit ni push.")
