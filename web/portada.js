// Portada: los textos y las capturas en español o inglés, y el botón para contarle a un vecino.

import { etiquetaIdioma, idioma, idiomaInicial, t, usarIdioma } from "./textos.js";

const CLAVE_IDIOMA = "morlaco:idioma"; // la misma que la página de datos
const ENLACE = "https://nezusas.github.io/morlaco/web/";

function leer(clave) {
  try {
    return localStorage.getItem(clave);
  } catch {
    return null;
  }
}

function guardar(clave, valor) {
  try {
    localStorage.setItem(clave, valor);
  } catch {
    // Sin almacenamiento (modo privado, por ejemplo): no pasa nada.
  }
}

function aplicarTextos() {
  document.documentElement.lang = etiquetaIdioma();
  document.title = t("ptTituloPagina");
  for (const nodo of document.querySelectorAll("[data-t]")) nodo.textContent = t(nodo.dataset.t);
  for (const nodo of document.querySelectorAll("[data-t-aria-label]")) nodo.setAttribute("aria-label", t(nodo.dataset.tAriaLabel));
  for (const nodo of document.querySelectorAll("[data-t-alt]")) nodo.setAttribute("alt", t(nodo.dataset.tAlt));
  cambiarCapturas();
  const boton = document.getElementById("idioma");
  boton.lang = idioma() === "es" ? "en" : "es";
}

/**
 * Las capturas de la app, en el idioma de la página: las de inglés están en portada/en/ con el
 * mismo nombre. Solo se cambia la carpeta, así se respeta la versión de día o de noche.
 */
function cambiarCapturas() {
  const carpeta = idioma() === "en" ? "portada/en/" : "portada/";
  const ruta = (valor) => valor.replace(/^portada\/(en\/)?/, carpeta);
  for (const nodo of document.querySelectorAll('picture img[src^="portada/"]')) nodo.setAttribute("src", ruta(nodo.getAttribute("src")));
  for (const nodo of document.querySelectorAll('picture source[srcset^="portada/"]')) nodo.setAttribute("srcset", ruta(nodo.getAttribute("srcset")));
}

/** Comparte con el menú del teléfono; si no hay, copia el enlace; si tampoco, abre WhatsApp. */
async function compartir() {
  const texto = t("ptCompartirTexto");
  const aviso = document.querySelector(".aviso-copiado");
  if (navigator.share) {
    try {
      await navigator.share({ title: "Cuenca hoy", text: texto, url: ENLACE });
    } catch {
      // La persona cerró el menú: no hace falta avisar nada.
    }
    return;
  }
  try {
    await navigator.clipboard.writeText(`${texto} ${ENLACE}`);
    aviso.textContent = t("ptCopiado");
    setTimeout(() => (aviso.textContent = ""), 4000);
  } catch {
    window.open(`https://wa.me/?text=${encodeURIComponent(`${texto} ${ENLACE}`)}`, "_blank", "noopener");
  }
}

usarIdioma(idiomaInicial(leer(CLAVE_IDIOMA), navigator.languages));
if (idioma() !== "es") aplicarTextos();

const botonIdioma = document.getElementById("idioma");
botonIdioma.hidden = false;
botonIdioma.addEventListener("click", () => {
  usarIdioma(idioma() === "es" ? "en" : "es");
  guardar(CLAVE_IDIOMA, idioma());
  aplicarTextos();
});

for (const boton of document.querySelectorAll("[data-compartir]")) {
  boton.hidden = false;
  boton.addEventListener("click", compartir);
}
