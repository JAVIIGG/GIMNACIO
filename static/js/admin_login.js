// =========================================================================
// admin_login.js - Lógica del formulario de inicio de sesión del admin
// =========================================================================

const formLogin = document.getElementById("form-login");
const divResultado = document.getElementById("resultado");

formLogin.addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const cuerpo = {
    usuario: document.getElementById("usuario").value,
    password: document.getElementById("password").value,
  };

  try {
    const respuesta = await fetch("/api/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      window.location.href = "/admin/panel";
    } else {
      divResultado.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
    }
  } catch (error) {
    divResultado.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});
