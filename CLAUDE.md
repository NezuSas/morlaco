# Morlaco

Página pública y gratuita para Cuenca: basura, cortes de luz y agua, farmacias de turno,
buses, calidad del aire, por calle. CLI en Python (`src/morlaco`, una clase por fuente en
`src/morlaco/sources/`) que escribe `datos/`, y una web estática (`web/`: la portada que invita a la app, datos abiertos, cartel) en
GitHub Pages. El README explica cada fuente.

La app Android «Cuenca Hoy» está en el repositorio privado `NezuSas/cuenca-hoy`, clonado dentro
de esta carpeta como `android/` (este repo lo ignora; al compilar copia `../datos`). Nada de la
app se sube aquí: este repositorio es público.

## Cómo probar

```
pip install -e ".[dev]"
python -m pytest -q
node --test "tests/web/*.test.mjs"
```

En un worktree, si `morlaco` está instalado desde otra carpeta: `PYTHONPATH=src python -m pytest -q`.
Las pruebas no tocan la red. Para bajar una fuente de verdad: `morlaco update <fuente>`.

## Reglas de código

- **Primero la especificación.** Lo que debe hacer cada parte está en `specs/` (reglas y formato en
  `specs/README.md`): se cambia el requisito, luego su prueba y al final el código.
- **El código va en inglés** (archivos, clases, funciones, variables, comentarios, pruebas), orientado a
  objetos y SOLID. En español queda lo que lee la gente y el contrato público: `datos/`, las claves de
  `estado.json` y las direcciones de las páginas.

## Reglas de datos

- **No inventar nada.** Cada dato sale de una fuente oficial o de una nota de prensa que cita
  a la empresa (ETAPA, Centro Sur, EMAC…), con su enlace.
- Un corte de agua sin confirmar se muestra «por confirmar» (desde `datos/agua/avisos.json`);
  en `datos/manual/agua.json` solo van cortes leídos y confirmados.
- Lo manual (`datos/manual/`) va en español e inglés y siempre con su fuente.
- Los cambios de datos a mano necesitan que una persona los apruebe. Si Oscar lo pide en el chat,
  esa es la aprobación y el cambio va directo a `main`, sin PR. Lo que corre solo (las skills
  `corte-de-agua` y `revisar-farmacias`, la revisión diaria) abre un PR para que una persona lo
  revise. Nunca escribir claves.
- GitHub Actions (`.github/workflows/update-data.yml`) actualiza los datos solo, abre un
  issue `corte-agua` por cada nota de corte de agua y mantiene el issue `revisar-datos`.
  Se queda así.
- Español simple en commits, PR e issues. Commits solo como NezuSas, sin líneas de atribución.

## Skills (`.claude/skills/`)

- `corte-de-agua`: pasa un issue `corte-agua` (o la URL de la nota) a `datos/manual/agua.json`
  y abre un PR.
- `revisar-farmacias`: revisa los cambios de farmacias de OpenStreetMap y abre un PR que sube
  `revisado` en `datos/manual/farmacias.json`.
- `revision-diaria`: para correr sola cada día en la PC de NEZU, en su carpeta
  `C:\Users\ocuen\Developer\Nezu\morlaco-diaria`: registra los cortes de agua
  pendientes, avisa de las fuentes caídas por más de 3 días y lanza la
  actualización si GitHub la atrasó más de 26 horas.
