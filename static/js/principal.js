// =========================================================================
// principal.js - Lógica de la pantalla de asistencia diaria (con sesión)
// =========================================================================

const btnMarcarAsistencia = document.getElementById("btn-marcar-asistencia");
const divResultado = document.getElementById("resultado");
const tarjetaPerfil = document.getElementById("tarjeta-perfil");
const contenidoPerfil = document.getElementById("contenido-perfil");

const modalConfirmarEdicion = document.getElementById("modal-confirmar-edicion");
const modalEditar = document.getElementById("modal-editar");
const modalVencido = document.getElementById("modal-vencido");

let usuarioActual = null; // Guardamos el último usuario consultado en memoria.

btnMarcarAsistencia.addEventListener("click", async () => {
  divResultado.innerHTML = "";

  try {
    const respuesta = await fetch("/api/asistencia", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });

    if (respuesta.status === 401) {
      window.location.href = "/login";
      return;
    }

    const datos = await respuesta.json();

    if (!datos.ok) {
      mostrarAlerta(divResultado, datos.mensaje, "error");
      return;
    }

    usuarioActual = datos.usuario;

    if (datos.ya_registrado_hoy) {
      mostrarAlerta(
        divResultado,
        `Este usuario ya se registró el día de hoy (${datos.fecha})`,
        "aviso"
      );
    } else {
      mostrarAlerta(divResultado, datos.mensaje, "exito");
    }

    renderizarPerfil(usuarioActual, datos.membresia);

    if (datos.membresia.estado === "rojo") {
      modalVencido.classList.remove("oculto");
    }

  } catch (error) {
    mostrarAlerta(divResultado, "Error de conexión con el servidor.", "error");
    console.error(error);
  }
});

// Al cargar la pantalla, marcamos asistencia automáticamente (ya que el
// usuario llegó aquí habiendo iniciado sesión, no hace falta pedir número).
document.addEventListener("DOMContentLoaded", () => {
  btnMarcarAsistencia.click();
});

function mostrarAlerta(contenedor, mensaje, tipo) {
  const clase = tipo === "exito" ? "alerta-exito" : tipo === "aviso" ? "alerta-aviso" : "alerta-error";
  contenedor.innerHTML = `<div class="alerta ${clase}">${mensaje}</div>`;
}

function renderizarPerfil(usuario, membresia) {
  tarjetaPerfil.classList.remove("oculto");

  const porcentaje = Math.max(0, Math.min(100, (membresia.dias_restantes / 30) * 100));
  const textoDias = membresia.dias_restantes > 0
    ? `Te quedan ${membresia.dias_restantes} día(s)`
    : `Tu membresía venció hace ${Math.abs(membresia.dias_restantes)} día(s)`;

  contenidoPerfil.innerHTML = `
    <div class="dorsal-gigante">
      <div class="numero">#${usuario.numero_usuario}</div>
      <div class="etiqueta">${usuario.nombre} ${usuario.apellidos}</div>
    </div>

    <div class="medidor">
      <span class="etiqueta-estado ${membresia.estado}">
        ${membresia.estado === "verde" ? "Vigente" : membresia.estado === "amarillo" ? "Por vencer" : "Vencida"}
      </span>
      <div class="medidor-barra" style="margin-top:10px;">
        <div class="medidor-relleno ${membresia.estado}" style="width:${porcentaje}%;"></div>
      </div>
      <div class="medidor-texto">
        <span>${textoDias}</span>
        <span>Vence: ${usuario.fecha_vencimiento}</span>
      </div>
    </div>

    <div class="fila-botones">
      <button id="btn-editar-perfil" class="boton boton-secundario">Editar perfil</button>
    </div>
  `;

  document.getElementById("btn-editar-perfil").addEventListener("click", solicitarEdicion);
}

// --- Flujo de edición de perfil ---
async function solicitarEdicion() {
  try {
    const respuesta = await fetch("/api/perfil/solicitar-edicion", { method: "POST" });
    const datos = await respuesta.json();
    if (datos.ok) {
      modalConfirmarEdicion.classList.remove("oculto");
    } else {
      mostrarAlerta(divResultado, datos.mensaje, "error");
    }
  } catch (error) {
    console.error(error);
  }
}

document.getElementById("btn-confirmar-no").addEventListener("click", () => {
  modalConfirmarEdicion.classList.add("oculto");
});

document.getElementById("btn-confirmar-si").addEventListener("click", () => {
  modalConfirmarEdicion.classList.add("oculto");
  document.getElementById("edit_correo").value = usuarioActual.correo;
  document.getElementById("edit_telefono").value = usuarioActual.telefono;
  document.getElementById("edit_direccion").value = usuarioActual.direccion;
  modalEditar.classList.remove("oculto");
});

document.getElementById("btn-cancelar-editar").addEventListener("click", () => {
  modalEditar.classList.add("oculto");
});

document.getElementById("form-editar").addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const cuerpo = {
    correo: document.getElementById("edit_correo").value,
    telefono: document.getElementById("edit_telefono").value,
    direccion: document.getElementById("edit_direccion").value,
  };

  try {
    const respuesta = await fetch("/api/perfil/editar", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    const datos = await respuesta.json();

    modalEditar.classList.add("oculto");

    if (datos.ok) {
      usuarioActual = datos.usuario;
      mostrarAlerta(divResultado, "Perfil actualizado correctamente. Tus nuevos datos recibirán las notificaciones.", "exito");
      renderizarPerfil(usuarioActual, {
        dias_restantes: usuarioActual.dias_restantes,
        estado: usuarioActual.estado_membresia,
      });
    } else {
      mostrarAlerta(divResultado, datos.mensaje, "error");
    }
  } catch (error) {
    console.error(error);
  }
});

// --- Flujo de membresía vencida -> redirige a login de administrador ---
document.getElementById("btn-vencido-no").addEventListener("click", () => {
  modalVencido.classList.add("oculto");
});

document.getElementById("btn-vencido-si").addEventListener("click", () => {
  if (usuarioActual) {
    sessionStorage.setItem("usuario_a_cobrar", usuarioActual.numero_usuario);
  }
  window.location.href = "/admin";
});

// --- Cerrar sesión de usuario ---
document.getElementById("btn-logout-usuario").addEventListener("click", async () => {
  await fetch("/api/logout", { method: "POST" });
  window.location.href = "/login";
});
