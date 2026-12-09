// La web del mapa guardaba una copia para abrir sin conexión. La portada nueva no la necesita:
// este service worker borra esa copia, se da de baja y vuelve a cargar las pestañas abiertas,
// así quien ya tenía la web guardada ve la portada nueva y no el mapa viejo.

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    (async () => {
      for (const nombre of await caches.keys()) await caches.delete(nombre);
      await self.registration.unregister();
      for (const cliente of await self.clients.matchAll({ type: "window" })) cliente.navigate(cliente.url);
    })(),
  );
});
