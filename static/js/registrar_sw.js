// =========================================================================
// registrar_sw.js - Registra el Service Worker para que la app sea
// instalable como PWA. Se incluye en todas las páginas.
// =========================================================================

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").then(
      (registro) => console.log("Service Worker registrado:", registro.scope),
      (error) => console.log("Error al registrar Service Worker:", error)
    );
  });
}
