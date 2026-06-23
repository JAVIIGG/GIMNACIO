// =========================================================================
// registro.js - Lógica del formulario de alta de nuevos usuarios
// =========================================================================

const formRegistro = document.getElementById("form-registro");
const divResultado = document.getElementById("resultado");

formRegistro.addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const cuerpo = {
    nombre: document.getElementById("nombre").value,
    apellidos: document.getElementById("apellidos").value,
    correo: document.getElementById("correo").value,
    telefono: document.getElementById("telefono").value,
    direccion: document.getElementById("direccion").value,
    password: document.getElementById("password").value,
    es_estudiante: document.getElementById("es_estudiante").checked,
  };

  const botonSubmit = formRegistro.querySelector("button[type=submit]");
  botonSubmit.disabled = true;
  botonSubmit.textContent = "Registrando...";

  try {
    const respuesta = await fetch("/api/registro", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      divResultado.innerHTML = `
        <div class="alerta alerta-exito">
          ¡Registro exitoso! Tu número de usuario es <strong>#${datos.numero_usuario}</strong>.
          Te enviamos un código de verificación por SMS a tu teléfono.
        </div>
      `;
      formRegistro.reset();
      // Guardamos el usuario_id para que la pantalla de verificación sepa a quién validar.
      sessionStorage.setItem("usuario_id_pendiente", datos.usuario_id);
      setTimeout(() => { window.location.href = "/verificar"; }, 2000);
    } else {
      divResultado.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
      botonSubmit.disabled = false;
      botonSubmit.textContent = "Inscribirme";
    }
  } catch (error) {
    divResultado.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    botonSubmit.disabled = false;
    botonSubmit.textContent = "Inscribirme";
    console.error(error);
  }
});
