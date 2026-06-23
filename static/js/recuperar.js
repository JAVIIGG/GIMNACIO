// =========================================================================
// recuperar.js - Lógica de recuperación de contraseña en 2 pasos
// =========================================================================

const formSolicitar = document.getElementById("form-solicitar");
const formConfirmar = document.getElementById("form-confirmar");
const pasoSolicitar = document.getElementById("paso-solicitar");
const pasoConfirmar = document.getElementById("paso-confirmar");
const resultadoSolicitar = document.getElementById("resultado-solicitar");
const resultadoConfirmar = document.getElementById("resultado-confirmar");

let usuarioIdRecuperacion = null;

formSolicitar.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const correo = document.getElementById("correo").value;

  try {
    const respuesta = await fetch("/api/recuperar/solicitar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ correo }),
    });
    const datos = await respuesta.json();

    resultadoSolicitar.innerHTML = `<div class="alerta alerta-exito">${datos.mensaje}</div>`;

    if (datos.usuario_id) {
      usuarioIdRecuperacion = datos.usuario_id;
      setTimeout(() => {
        pasoSolicitar.classList.add("oculto");
        pasoConfirmar.classList.remove("oculto");
      }, 1200);
    }
  } catch (error) {
    resultadoSolicitar.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});

formConfirmar.addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const cuerpo = {
    usuario_id: usuarioIdRecuperacion,
    codigo: document.getElementById("codigo").value.trim(),
    nueva_password: document.getElementById("nueva_password").value,
  };

  try {
    const respuesta = await fetch("/api/recuperar/confirmar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      resultadoConfirmar.innerHTML = `<div class="alerta alerta-exito">${datos.mensaje} Redirigiendo...</div>`;
      setTimeout(() => { window.location.href = "/login"; }, 1800);
    } else {
      resultadoConfirmar.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
    }
  } catch (error) {
    resultadoConfirmar.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});
