# Sistema de Asistencia para Gimnasio

Sistema completo en Python (Flask) con hilos (threading) para envío de
SMS/correos en segundo plano, base de datos SQLite, y API REST para
registrar asistencia diaria, dar de alta usuarios, editar perfiles y
cobrar mensualidades/anualidades desde un panel de administrador.

---

## 1. Estructura de carpetas

Esta es la estructura completa. Si la vas a armar tú mismo en VS Code,
crea exactamente estas carpetas y archivos (vacíos primero, el contenido
de cada uno está más abajo / ya viene en el ZIP que te entregué):

```
gimnasio_app/
│
├── app.py                  ← Aplicación Flask principal (todas las rutas/API)
├── models.py                ← Modelos de base de datos (Usuario, Administrador, Pago)
├── sms_service.py            ← Envío de SMS por Twilio (con hilos)
├── email_service.py          ← Envío de correos (con hilos)
├── requirements.txt           ← Lista de librerías a instalar
├── Procfile                  ← Necesario para subir a hosting en la nube
├── .env.example               ← Plantilla de variables de entorno
├── .env                      ← TÚ LO CREAS (copia de .env.example con tus datos reales)
├── .gitignore
│
├── templates/                ← Páginas HTML (Flask las sirve desde aquí)
│   ├── index.html             (pantalla principal: marcar asistencia)
│   ├── registro.html           (formulario de alta de usuario)
│   ├── admin_login.html         (login del administrador)
│   └── admin_panel.html         (panel con lista de usuarios y cobros)
│
├── static/
│   ├── css/
│   │   └── estilos.css          (todos los estilos visuales)
│   └── js/
│       ├── principal.js          (lógica de la pantalla de asistencia)
│       ├── registro.js           (lógica del formulario de registro)
│       ├── admin_login.js         (lógica del login)
│       └── admin_panel.js         (lógica del panel admin y cobros)
│
└── instance/
    └── gimnasio.db              (se crea solo, aquí vive tu base de datos SQLite)
```

### Cómo crear esto en VS Code paso a paso

1. Abre VS Code → `Archivo > Abrir carpeta` → crea una carpeta nueva llamada `gimnasio_app`.
2. Dentro de ella, usa el panel de "Explorer" para crear las subcarpetas `templates/`, `static/css/`, `static/js/` e `instance/` (clic derecho → "Nueva carpeta").
3. Crea cada archivo con el nombre exacto mostrado arriba (clic derecho sobre la carpeta → "Nuevo archivo").
4. Copia el contenido de cada archivo que te entregué dentro del archivo correspondiente.

---

## 2. Librerías a instalar

Necesitas **Python 3.10 o superior** instalado. Verifica con:

```bash
python --version
```

### Paso A: crear un entorno virtual (recomendado, mantiene tu proyecto limpio)

```bash
cd gimnasio_app
python -m venv venv
```

Activarlo:
- **Windows (PowerShell):** `venv\Scripts\Activate.ps1`
- **Windows (cmd):** `venv\Scripts\activate.bat`
- **Mac/Linux:** `source venv/bin/activate`

Sabrás que está activo porque tu terminal mostrará `(venv)` al inicio de la línea.

### Paso B: instalar las librerías

Con el entorno activado:

```bash
pip install -r requirements.txt
```

Esto instala:
| Librería | Para qué sirve |
|---|---|
| `Flask` | El framework web/servidor |
| `Flask-SQLAlchemy` | Para hablar con la base de datos sin escribir SQL a mano |
| `python-dotenv` | Para leer el archivo `.env` con tus contraseñas/API keys |
| `twilio` | Para enviar SMS reales al teléfono de los usuarios |
| `gunicorn` | Servidor de producción (lo usa el hosting en la nube) |
| `Werkzeug` | Utilidades de seguridad (hash de contraseñas del admin) |

---

## 3. Configurar tus variables de entorno (.env)

1. Copia el archivo `.env.example` y renómbralo a `.env`.
2. Ábrelo y rellena tus datos reales:

```env
SECRET_KEY=una-clave-larga-y-aleatoria-que-tu-invventes

ADMIN_USUARIO_DEFAULT=admin
ADMIN_PASSWORD_DEFAULT=pon-una-contraseña-segura-aqui

TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+14155551234

EMAIL_REMITENTE=tugym@gmail.com
EMAIL_PASSWORD=contraseña-de-aplicacion-de-gmail
```

### Cómo conseguir tus credenciales de Twilio (para SMS reales)

1. Entra a [twilio.com](https://www.twilio.com/try-twilio) y crea una cuenta gratuita (te dan crédito de prueba).
2. En el Dashboard verás tu **Account SID** y **Auth Token** — cópialos al `.env`.
3. Ve a **Phone Numbers → Buy a number** y compra/activa un número con capacidad SMS (en cuenta de prueba es gratis un número).
4. Copia ese número (formato `+1XXXXXXXXXX`) en `TWILIO_PHONE_NUMBER`.
5. **Importante con cuenta de prueba (trial):** Twilio solo te deja enviar SMS a números que tú mismo "verificaste" en el panel (Verified Caller IDs), hasta que actives la cuenta de pago. Es normal en pruebas.

### Cómo conseguir tu contraseña de aplicación de Gmail (para los correos)

1. Activa la verificación en 2 pasos en tu cuenta de Google.
2. Ve a [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. Genera una contraseña de aplicación (16 caracteres) y ponla en `EMAIL_PASSWORD`.

**Si no configuras Twilio o el correo todavía:** el sistema sigue funcionando normal, solo que en vez de mandar el SMS/correo real, lo imprime en tu terminal/consola. Así puedes probar todo el flujo sin gastar nada.

---

## 4. Correr la aplicación localmente

```bash
python app.py
```

Verás algo así en la consola:

```
[INFO] Administrador creado -> usuario: 'admin' / password: 'admin123'
[INFO] *** CAMBIA esta contraseña en producción (ver .env) ***
 * Running on http://0.0.0.0:5000
```

Abre tu navegador en: **http://localhost:5000**

- **Pantalla principal:** marcar asistencia con número de usuario.
- **http://localhost:5000/registro** — alta de nuevos usuarios.
- **http://localhost:5000/admin** — login de administrador (usuario/contraseña que viste en consola o que pusiste en `.env`).

---

## 5. Cómo funciona cada regla de negocio (versión actualizada con autenticación completa)

- **Registro:** pide nombre, apellidos, correo, teléfono, dirección y **contraseña** (mínimo 6 caracteres). Al registrarse, la cuenta queda **inactiva** (`cuenta_verificada = False`).
- **Verificación por SMS:** justo después de registrarse, se manda un SMS con el número de usuario Y un código de 6 dígitos. La cuenta solo se activa cuando ese código se valida en `/verificar`. El código vence en 10 minutos; hay botón de "Reenviar código".
- **Inicio de sesión de usuario:** en `/login`, con correo + contraseña. Si la cuenta no está verificada, te redirige automáticamente a `/verificar`.
- **Cierre de sesión:** botón "Cerrar sesión" en la pantalla principal.
- **Protección de rutas:** la pantalla principal (`/`) y sus acciones (marcar asistencia, editar perfil) requieren sesión iniciada — si no la tienes, te manda a `/login`.
- **Recuperación de contraseña:** en `/recuperar`, paso 1 pides un código (llega por correo), paso 2 ingresas el código + tu nueva contraseña.
- **Asistencia diaria:** al entrar a la pantalla principal con sesión activa, se marca tu asistencia automáticamente. Si ya habías marcado hoy, aparece "Este usuario ya se registró el día de hoy" + la fecha.
- **Editar perfil:** correo de confirmación ("¿Desea editar su perfil?") y luego edición de correo/teléfono/dirección.
- **Semáforo de membresía:** 🟢 verde (>10 días), 🟡 amarillo (≤10 días), 🔴 rojo (vencida, con mensaje de pago).
- **CRUD completo de usuarios (admin):** Crear (registro), Leer (panel admin), Actualizar (editar perfil / pagos), **Eliminar** (botón "Eliminar" en el panel admin, con confirmación).
- **Pagos:** mensualidad $400/$300 estudiante, anualidad $4500/$3000 estudiante — recalcula la fecha de vencimiento desde el día del pago.
- **PWA:** la app es instalable (ícono + pantalla completa) gracias a `manifest.json` y `service-worker.js`. En Chrome/Edge verás un ícono de instalación en la barra de direcciones; en celular, "Agregar a pantalla de inicio".

### ⚠️ Importante si ya tenías una base de datos de la versión anterior

Esta versión agrega columnas nuevas (`password_hash`, `cuenta_verificada`) y una tabla nueva (`codigos_verificacion`) que **no existían antes**. SQLAlchemy con `db.create_all()` NO actualiza tablas que ya existen, solo crea las que faltan por completo.

**Por eso, antes de correr esta versión nueva, borra tu base de datos anterior:**

```powershell
Remove-Item instance\gimnasio.db
python app.py
```

Esto borra los usuarios/pagos que tenías de prueba — es normal y esperado al actualizar la estructura. Si esos datos de prueba te importan, avísame y te paso un script de migración en vez de borrar todo.

---

## 6. Cómo subir esto a un hosting en la nube (para que sea accesible desde cualquier buscador)

El proyecto ya viene listo para esto (`Procfile`, `requirements.txt`, variables de entorno). Te recomiendo **Render.com** (tiene plan gratuito y es muy sencillo) o Railway.

### Opción recomendada: Render.com

1. Sube tu proyecto a un repositorio de **GitHub** (crea un repo nuevo, sube todos los archivos EXCEPTO `.env` y la carpeta `venv/` — el `.gitignore` ya se encarga de eso).
2. Entra a [render.com](https://render.com) y crea una cuenta (puedes usar tu cuenta de GitHub).
3. Clic en **New + → Web Service**, selecciona tu repositorio.
4. Render detecta automáticamente que es Python. Configura:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
5. En la sección **Environment Variables**, agrega TODAS las variables que tienes en tu `.env` (SECRET_KEY, TWILIO_ACCOUNT_SID, etc.) — cópialas una por una desde tu archivo local.
6. **Sobre la base de datos:** En Render, el sistema de archivos es temporal (se borra al reiniciar), así que SQLite **no es ideal en producción real**. Para producción seria:
   - En Render, crea una base de datos **PostgreSQL gratuita** (New + → PostgreSQL).
   - Copia la "Internal Database URL" que te da Render.
   - Pégala como tu variable de entorno `DATABASE_URL` en el Web Service.
   - Como ya usamos SQLAlchemy, el código **no necesita cambios** — solo cambia esa variable y listo, ya quedó en PostgreSQL.
7. Clic en **Create Web Service**. En unos minutos te da una URL pública como `https://gimnasio-control.onrender.com` — esa ya la puedes buscar/abrir desde cualquier navegador en el mundo.

### Después de desplegar

- Visita tu URL pública `/admin` y entra con tu admin para verificar que todo funcione.
- Haz una prueba de registro real para confirmar que el SMS llega.

---

## 7. Notas importantes de seguridad antes de usarlo con gente real

- Cambia `ADMIN_PASSWORD_DEFAULT` por una contraseña fuerte antes de poner esto en producción.
- Nunca compartas tu archivo `.env` ni lo subas a GitHub.
- Considera agregar HTTPS (Render lo da gratis automáticamente).
- Si vas a manejar datos personales (nombre, correo, teléfono, dirección) de clientes reales, revisa la ley de protección de datos personales de tu país (en México: LFPDPPP) para informar a tus usuarios cómo usas sus datos.
