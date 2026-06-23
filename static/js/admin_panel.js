// =========================================================================
// admin_panel.js - Lógica del panel de administrador
// =========================================================================

const cuerpoTabla = document.getElementById("cuerpo-tabla");
const conteoUsuarios = document.getElementById("conteo-usuarios");
const modalPago = document.getElementById("modal-pago");

let precios = null;
let numeroUsuarioEnCobro = null;

document.addEventListener("DOMContentLoaded", async () => {
  await cargarPrecios();
  await cargarUsuarios();

  // Si venimos del flujo "membresía vencida -> pagar" en la pantalla principal,
  // abrimos automáticamente el modal de cobro para ese usuario.
  const usuarioPendiente = sessionStorage.getItem("usuario_a_cobrar");
  if (usuarioPendiente) {
    sessionStorage.removeItem("usuario_a_cobrar");
    abrirModalPago(parseInt(usuarioPendiente, 10));
  }
});

async function cargarPrecios() {
  const respuesta = await fetch("/api/precios");
  const datos = await respuesta.json();
  if (datos.ok) precios = datos.precios;
}

async function cargarUsuarios() {
  try {
    const respuesta = await fetch("/api/admin/usuarios");
    const datos = await respuesta.json();

    if (!datos.ok) {
      // No autorizado -> regresar al login
      window.location.href = "/admin";
      return;
    }

    conteoUsuarios.textContent = datos.total;
    renderizarTabla(datos.usuarios);
  } catch (error) {
    cuerpoTabla.innerHTML = `<tr><td colspan="8">Error al cargar usuarios.</td></tr>`;
    console.error(error);
  }
}

function renderizarTabla(usuarios) {
  if (usuarios.length === 0) {
    cuerpoTabla.innerHTML = `<tr><td colspan="9" class="texto-tenue">Aún no hay usuarios registrados.</td></tr>`;
    return;
  }

  cuerpoTabla.innerHTML = usuarios.map((u) => {
    const etiquetaEstado = u.estado_membresia === "verde" ? "Vigente"
      : u.estado_membresia === "amarillo" ? "Por vencer" : "Vencida";

    return `
      <tr>
        <td>#${u.numero_usuario}</td>
        <td>${u.nombre} ${u.apellidos}</td>
        <td>${u.correo}</td>
        <td>${u.telefono}</td>
        <td>${u.dias_restantes}</td>
        <td><span class="etiqueta-estado ${u.estado_membresia}">${etiquetaEstado}</span></td>
        <td>${u.fecha_vencimiento}</td>
        <td><button class="boton boton-primario" style="padding:8px 14px; font-size:13px;" onclick="abrirModalPago(${u.numero_usuario})">Cobrar</button></td>
        <td><button class="boton boton-peligro" style="padding:8px 14px; font-size:13px;" onclick="eliminarUsuario(${u.numero_usuario})">Eliminar</button></td>
      </tr>
    `;
  }).join("");
}

async function eliminarUsuario(numeroUsuario) {
  const confirmado = window.confirm(
    `¿Seguro que quieres eliminar al usuario #${numeroUsuario}? Esta acción no se puede deshacer.`
  );
  if (!confirmado) return;

  try {
    const respuesta = await fetch(`/api/admin/usuarios/${numeroUsuario}`, { method: "DELETE" });
    const datos = await respuesta.json();
    if (datos.ok) {
      await cargarUsuarios();
    } else {
      alert(datos.mensaje);
    }
  } catch (error) {
    console.error(error);
    alert("Error de conexión con el servidor.");
  }
}

function abrirModalPago(numeroUsuario) {
  numeroUsuarioEnCobro = numeroUsuario;
  document.getElementById("pago-usuario-info").textContent = `Usuario #${numeroUsuario}`;
  document.getElementById("pago-tipo").value = "mensualidad";
  document.getElementById("pago-descuento").checked = false;
  document.getElementById("resultado-pago").innerHTML = "";
  actualizarMontoMostrado();
  modalPago.classList.remove("oculto");
}

function actualizarMontoMostrado() {
  if (!precios) return;
  const tipo = document.getElementById("pago-tipo").value;
  const conDescuento = document.getElementById("pago-descuento").checked;
  const monto = conDescuento ? precios[tipo].estudiante : precios[tipo].normal;
  document.getElementById("pago-monto").textContent = `$${monto} MXN`;
}

document.getElementById("pago-tipo").addEventListener("change", actualizarMontoMostrado);
document.getElementById("pago-descuento").addEventListener("change", actualizarMontoMostrado);

document.getElementById("btn-cancelar-pago").addEventListener("click", () => {
  modalPago.classList.add("oculto");
});

document.getElementById("btn-confirmar-pago").addEventListener("click", async () => {
  const tipo = document.getElementById("pago-tipo").value;
  const conDescuento = document.getElementById("pago-descuento").checked;
  const divResultadoPago = document.getElementById("resultado-pago");

  try {
    const respuesta = await fetch(`/api/admin/usuarios/${numeroUsuarioEnCobro}/pagar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tipo, descuento_estudiante: conDescuento }),
    });
    const datos = await respuesta.json();

    if (datos.ok) {
      divResultadoPago.innerHTML = `<div class="alerta alerta-exito">${datos.mensaje} Nueva fecha de vencimiento: ${datos.usuario.fecha_vencimiento}</div>`;
      await cargarUsuarios();
      setTimeout(() => modalPago.classList.add("oculto"), 1800);
    } else {
      divResultadoPago.innerHTML = `<div class="alerta alerta-error">${datos.mensaje}</div>`;
    }
  } catch (error) {
    divResultadoPago.innerHTML = `<div class="alerta alerta-error">Error de conexión con el servidor.</div>`;
    console.error(error);
  }
});

document.getElementById("btn-logout").addEventListener("click", async () => {
  await fetch("/api/admin/logout", { method: "POST" });
  window.location.href = "/admin";
});
