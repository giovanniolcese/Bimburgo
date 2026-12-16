#!/usr/bin/env python3
"""Comprueba los modelos de BIMburgo.

Uso:
  python3 scripts/validar.py                 # todos los modelos
  python3 scripts/validar.py ruta1 ruta2 ... # solo esas carpetas o archivos

Sale con error si algún modelo no cumple. Solo usa la biblioteca estándar.
"""
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
MAX_MB = 50
RC = re.compile(r"^([0-9A-Z]{14}|[0-9A-Z]{20}|[A-Z][A-Z0-9_-]{2,40})$")
CAMPOS = ["rc", "municipio", "autor", "fuentes", "historia", "desde", "hasta"]


def cabecera(ifc: pathlib.Path) -> str:
    with ifc.open("r", encoding="latin-1", errors="replace") as f:
        return f.read(20000)


def contiene(ifc: pathlib.Path, palabras):
    faltan = set(p.upper() for p in palabras)
    with ifc.open("r", encoding="latin-1", errors="replace") as f:
        for linea in f:
            u = linea.upper()
            for p in list(faltan):
                if p + "(" in u:
                    faltan.discard(p)
            if not faltan:
                break
    return faltan


def validar_carpeta(carpeta: pathlib.Path):
    errores, avisos = [], []
    rc = carpeta.name
    if not RC.match(rc):
        errores.append(f"el nombre de la carpeta «{rc}» no parece una referencia catastral")
    ifcs = sorted(carpeta.glob("*.ifc"))
    if len(ifcs) != 1:
        errores.append(f"debe haber exactamente un IFC y hay {len(ifcs)}")
    for ifc in ifcs:
        if ifc.stem != rc:
            errores.append(f"el IFC debe llamarse {rc}.ifc (es {ifc.name})")
        mb = ifc.stat().st_size / 1e6
        if mb > MAX_MB:
            errores.append(f"{ifc.name} ocupa {mb:.1f}MB (máximo {MAX_MB}MB)")
        cab = cabecera(ifc)
        if not cab.startswith("ISO-10303-21"):
            errores.append(f"{ifc.name} no es un IFC en formato STEP")
            continue
        esquema = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", cab)
        if not esquema or not esquema.group(1).upper().startswith("IFC4X3"):
            errores.append(f"{ifc.name}: esquema {esquema.group(1) if esquema else '?'}; debe ser IFC4X3")
        faltan = contiene(ifc, ["IFCSITE", "IFCBUILDINGSTOREY", "IFCMAPCONVERSION", "IFCPROJECTEDCRS"])
        for f in sorted(faltan):
            errores.append(f"{ifc.name}: falta {f}" + (" (georreferencia)" if "MAP" in f or "CRS" in f else ""))
        sin = contiene(ifc, ["IFCWINDOW"])
        if not sin:  # tiene ventanas: deben abrir hueco
            if contiene(ifc, ["IFCRELFILLSELEMENT"]):
                errores.append(f"{ifc.name}: hay IfcWindow sin IfcRelFillsElement (las ventanas deben abrir hueco en el muro)")
    ficha = carpeta / "ficha.json"
    if not ficha.exists():
        errores.append("falta ficha.json")
    else:
        try:
            d = json.loads(ficha.read_text(encoding="utf-8"))
        except Exception as e:
            errores.append(f"ficha.json no es JSON válido: {e}")
            d = {}
        for c in CAMPOS:
            if c not in d:
                errores.append(f"ficha.json: falta «{c}»")
        if d.get("rc") and d["rc"] != rc:
            errores.append(f"ficha.json: rc «{d['rc']}» no coincide con la carpeta «{rc}»")
        autor = d.get("autor") or {}
        if not (autor.get("nombre") if isinstance(autor, dict) else autor):
            errores.append("ficha.json: falta el nombre del autor")
        if not d.get("fuentes"):
            errores.append("ficha.json: falta la lista de fuentes")
        if d.get("hasta") and not d.get("desde"):
            avisos.append("ficha.json: tiene año de demolición pero no de construcción")
    otros = [p.name for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() not in (".ifc", ".json", ".txt", ".md")]
    if otros:
        errores.append("archivos no permitidos: " + ", ".join(otros))
    return errores, avisos


def carpetas(args):
    if not args:
        return sorted(p for p in RAIZ.glob("municipios/*/modelos/*") if p.is_dir())
    res = set()
    for a in args:
        p = (RAIZ / a).resolve() if not pathlib.Path(a).is_absolute() else pathlib.Path(a)
        partes = p.relative_to(RAIZ).parts if p.is_relative_to(RAIZ) else ()
        if len(partes) >= 4 and partes[0] == "municipios" and partes[2] == "modelos":
            c = RAIZ.joinpath(*partes[:4])
            if c.is_dir():
                res.add(c)
    return sorted(res)


def main():
    lista = carpetas(sys.argv[1:])
    if not lista:
        print("No hay modelos que comprobar.")
        return 0
    mal = 0
    for c in lista:
        errores, avisos = validar_carpeta(c)
        nombre = c.relative_to(RAIZ)
        if errores:
            mal += 1
            print(f"✗ {nombre}")
            for e in errores:
                print(f"    - {e}")
        else:
            print(f"✓ {nombre}")
        for a in avisos:
            print(f"    · {a}")
    print(f"\n{len(lista) - mal} correctos, {mal} con errores.")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
