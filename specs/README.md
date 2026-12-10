# Especificaciones

Aquí se escribe **primero qué debe hacer** cada parte de Morlaco y después se programa (SDD, desarrollo guiado por
especificaciones). Cada requisito tiene un código (`GAR-01`) y una prueba que lo comprueba.

## Cómo se trabaja

1. Se añade o cambia el requisito en el archivo de su área.
2. Se escribe la prueba que lo comprueba.
3. Se programa hasta que la prueba pase.
4. Si el código y la especificación no coinciden, uno de los dos está mal: se corrige en el mismo cambio.

## Formato de cada archivo

Título, una frase con el propósito y una tabla: `| Código | Requisito | Prueba |`. El requisito dice qué pasa visto
desde fuera («si una fuente falla, las demás se publican igual»), no cómo está programado.

## Reglas del código

- **Inglés** en todo lo que es código: archivos, carpetas, clases, funciones, variables, comentarios, docstrings y
  nombres de pruebas. **Español** (o los dos idiomas) en lo que lee la gente: pantallas, páginas, mensajes de la
  línea de comandos, commits y documentos.
- **No se traduce el contrato público:** los archivos y campos de `datos/`, las claves de `estado.json`, las
  direcciones de las páginas (`web/datos.html`, `web/info/...`) y la clave `morlaco:idioma` del navegador.
- **Una clase, una tarea** (S). Lo que cambia por motivos distintos va en clases distintas.
- **Se añade sin tocar lo que hay** (O): una fuente nueva es una clase nueva que hereda de `Source`.
- **Toda fuente sirve donde se espera una `Source`** (L): mismas entradas, misma salida, mismos errores.
- **Contratos pequeños** (I): quien solo lee no recibe métodos de escritura.
- **Se depende de contratos, no de detalles** (D): la red, el reloj, el disco y git se reciben por el constructor,
  así las pruebas no los necesitan de verdad.
- Los cálculos sin estado (leer un texto, medir una distancia) son métodos estáticos o funciones puras del módulo de
  su clase: no se inventan objetos que no guardan nada.
