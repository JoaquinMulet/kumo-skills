import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LECTOR = Path(__file__).resolve().with_name("lector_deepseek.py")
PLAZO_SEGUNDOS = 60
RESPUESTA = "Respuesta inventada del lector falso, con largo suficiente para que cuente como una respuesta completa."

OPENCODE_FALSO = f"""
import json, os, sys
from pathlib import Path
proyecto = Path(os.environ.get("PWD") or os.getcwd()).resolve()
Path(os.environ["LECTOR_FALSO_REGISTRO"]).write_text(json.dumps({{
    "carpeta": str(Path.cwd().resolve()),
    "proyecto": str(proyecto),
    "documentos_del_proyecto": sorted(p.name for p in proyecto.iterdir()),
    "OLDPWD": os.environ.get("OLDPWD"),
    "credencial": os.environ.get("LECTOR_FALSO_CREDENCIAL"),
}}), encoding="utf-8")
print({RESPUESTA!r})
"""

FALLAS = []


def comprobar(nombre, condicion, detalle=""):
    print(("  pasa   " if condicion else "  FALLA  ") + nombre)
    if not condicion:
        FALLAS.append(nombre)
        if detalle:
            print(f"         {detalle}")


def instalar_opencode_falso(carpeta):
    carpeta.mkdir()
    programa = carpeta / "programa_falso.py"
    if os.name == "nt":
        programa.write_bytes(OPENCODE_FALSO.encode("utf-8"))
        lanzador = carpeta / "opencode.cmd"
        lanzador.write_bytes(b'@"%LECTOR_FALSO_PYTHON%" -I "%LECTOR_FALSO_PROGRAMA%"\r\n')
    else:
        lanzador = carpeta / "opencode"
        lanzador.write_bytes((f"#!{sys.executable}\n" + OPENCODE_FALSO).encode("utf-8"))
        lanzador.chmod(0o755)
    return programa


def correr_lector(raiz, variables_de_la_terminal):
    raiz.mkdir()
    terminal = raiz / "proyecto de la terminal"
    terminal.mkdir()
    (terminal / "ajeno.md").write_bytes(b"Archivo de otro proyecto.\n")
    programa = instalar_opencode_falso(raiz / "bin")
    documento = raiz / "seccion.md"
    documento.write_bytes("Sección inventada para la prueba.\n".encode("utf-8"))
    encargo = raiz / "encargo.md"
    encargo.write_bytes("Encargo inventado para la prueba.\n".encode("utf-8"))
    salida = raiz / "respuesta.md"
    registro = raiz / "registro.json"

    entorno = {k: v for k, v in os.environ.items() if k not in ("PWD", "OLDPWD")}
    entorno.update({v: str(terminal) for v in variables_de_la_terminal})
    entorno.update(
        PATH=str(raiz / "bin"),
        LECTOR_FALSO_PYTHON=sys.executable,
        LECTOR_FALSO_PROGRAMA=str(programa),
        LECTOR_FALSO_REGISTRO=str(registro),
        LECTOR_FALSO_CREDENCIAL="valor de prueba",
    )
    r = subprocess.run(
        [sys.executable, "-I", str(LECTOR), "--documento", str(documento), "--encargo", str(encargo), "--salida", str(salida)],
        cwd=terminal, env=entorno, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=PLAZO_SEGUNDOS,
    )
    visto = json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else {}
    respuesta = salida.read_text(encoding="utf-8").strip() if salida.exists() else ""
    return r, visto, respuesta


def probar(nombre, raiz, variables_de_la_terminal):
    print(nombre)
    r, visto, respuesta = correr_lector(raiz, variables_de_la_terminal)
    comprobar("el lector termina bien y guarda la respuesta", r.returncode == 0 and respuesta == RESPUESTA, f"codigo {r.returncode}. {r.stderr}")
    if not visto:
        comprobar("el opencode falso se ejecuta", False, r.stderr)
        return
    comprobar("OpenCode toma como proyecto la carpeta donde corre", visto["proyecto"] == visto["carpeta"], f"{visto['proyecto']} contra {visto['carpeta']}")
    comprobar("el proyecto tiene solo el documento", visto["documentos_del_proyecto"] == ["seccion.md"], str(visto["documentos_del_proyecto"]))
    comprobar("OLDPWD no llega a OpenCode", visto["OLDPWD"] is None, str(visto["OLDPWD"]))
    comprobar("las demás variables llegan a OpenCode", visto["credencial"] == "valor de prueba", str(visto["credencial"]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="probar lector ñ ") as carpeta:
        raiz = Path(carpeta)
        probar("Terminal con PWD y OLDPWD, como Git Bash", raiz / "con", ("PWD", "OLDPWD"))
        probar("Terminal sin PWD ni OLDPWD, como PowerShell", raiz / "sin", ())
    print(f"\n{len(FALLAS)} fallas" if FALLAS else "\nTodo pasa")
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
