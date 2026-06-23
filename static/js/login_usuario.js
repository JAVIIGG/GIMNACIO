// =========================================================================
// login_usuario.js - Lógica de inicio de sesión de usuario (correo + password)
// =========================================================================

const formLogin = document.getElementById("form-login");
const divResultado = document.getElementById("resultado");

formLogin.addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const cuerpo = {
    correo: document.getElementById("correo").value,
    password: document.getElementById("password").value,
  };

  try {
    const respuesta = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      window.location.href = "/";
    } else if (datos.requiere_verificacion) {
      sessionStorage.setItem("usuario_id_pendiente", datos.usuario_id);
      divResultado.innerHTML = `<div class="alerta alerta-aviso">${datos.mensaje} Redirigiendo a verificación...</div>`;
      setTimeout(() => { window.location.href = "/verificar"; }, 1800);
    } else {
      divResultado.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
    }
  } catch (error) {
    divResultado.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});
