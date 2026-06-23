// =========================================================================
// verificar.js - Lógica de verificación de cuenta con código SMS
// =========================================================================

const formVerificar = document.getElementById("form-verificar");
const divResultado = document.getElementById("resultado");
const btnReenviar = document.getElementById("btn-reenviar");

const usuarioId = sessionStorage.getItem("usuario_id_pendiente");

if (!usuarioId) {
  divResultado.innerHTML = `
    <div class="alerta alerta-aviso">
      No encontramos una verificación pendiente. Si ya tienes cuenta, ve a
      <a href="/login" style="color:inherit;text-decoration:underline;">iniciar sesión</a>.
    </div>
  `;
}

formVerificar.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const codigo = document.getElementById("codigo").value.trim();

  try {
    const respuesta = await fetch("/api/verificar-codigo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ usuario_id: usuarioId, codigo }),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      divResultado.innerHTML = `<div class="alerta alerta-exito">${datos.mensaje}</div>`;
      sessionStorage.removeItem("usuario_id_pendiente");
      setTimeout(() => { window.location.href = "/login"; }, 1800);
    } else {
      divResultado.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
    }
  } catch (error) {
    divResultado.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});

btnReenviar.addEventListener("click", async () => {
  btnReenviar.disabled = true;
  btnReenviar.textContent = "Enviando...";
  try {
    const respuesta = await fetch("/api/verificar-codigo/reenviar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ usuario_id: usuarioId }),
    });
    const datos = await respuesta.json();
    divResultado.innerHTML = `<div class="alerta ${datos.ok ? "alerta-exito" : "alerta-error"}">${datos.mensaje}</div>`;
  } catch (error) {
    console.error(error);
  } finally {
    btnReenviar.disabled = false;
    btnReenviar.textContent = "Reenviar código";
  }
});
