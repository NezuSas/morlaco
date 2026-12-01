"""Lista las fuentes de Morlaco que llevan más de N días sin un dato bueno.

Uso: python .claude/skills/revision-diaria/fuentes_caidas.py [estado.json] [días]

Lee `datos/estado.json` (por defecto el de `origin/main`, con `git show`, para no depender de
la carpeta de trabajo) y, para cada fuente con `ok: false`, mira la fecha de su último dato
bueno (`actualizado`). Si pasa de N días (3 por defecto), la imprime como JSON, una por línea.
No imprime nada si todo está bien.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def leer_estado(ruta: str | None) -> dict:
    if ruta:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    salida = subprocess.run(
        ["git", "show", "origin/main:datos/estado.json"],
        check=True,
        capture_output=True,
    ).stdout
    return json.loads(salida.decode("utf-8"))


def caidas(estado: dict, dias: float, ahora: datetime) -> list[dict]:
    resultado = []
    for nombre, entrada in sorted(estado.items()):
        if not isinstance(entrada, dict) or entrada.get("ok", True):
            continue
        texto = entrada.get("actualizado")
        bueno = datetime.fromisoformat(texto) if texto else None
        sin_dato = (ahora - bueno).total_seconds() / 86400 if bueno else None
        if sin_dato is None or sin_dato > dias:
            resultado.append(
                {
                    "fuente": nombre,
                    "ultimo_dato_bueno": texto,
                    "dias_sin_dato": round(sin_dato, 1) if sin_dato is not None else None,
                    "ultimo_intento": entrada.get("ultimo_intento"),
                    "error": entrada.get("error"),
                }
            )
    return resultado


def main() -> int:
    ruta = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None
    dias = float(sys.argv[2]) if len(sys.argv) > 2 else 3
    sys.stdout.reconfigure(encoding="utf-8")
    for fila in caidas(leer_estado(ruta), dias, datetime.now(timezone.utc)):
        print(json.dumps(fila, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
