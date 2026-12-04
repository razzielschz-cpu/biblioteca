# Bitácora de desarrollo

Registro de avances y dificultades de cada etapa de la implementación.

---

## Etapa 1 — Proyecto base y módulo de Usuarios
**Fecha:** 2026-12-04 · **Rama:** `feature/usuarios`

### Avances
- Se creó el entorno virtual `venv/` y se instalaron las dependencias (`requirements.txt`).
- Se creó el proyecto Django `config` con la configuración leída desde `.env`
  (python-decouple). Se agregó `.env.example` con valores falsos.
- Idioma `es-mx` y zona horaria `America/Mexico_City`.
- App `core`: página de inicio, permisos por rol reutilizables
  (`AdministradorRequeridoMixin`) y páginas de error propias 403, 404, 500 y CSRF.
- App `usuarios`: modelo `Usuario` (extiende `AbstractUser`) con rol
  Administrador / Usuario regular, correo único y teléfono.
  - Registro público (siempre crea usuarios regulares).
  - Alta, edición, activación/desactivación y eliminación de usuarios (solo administrador).
  - Inicio y cierre de sesión, cambio de contraseña.
  - Validación de contraseña segura (validador propio: mayúscula, minúscula y número)
    tanto en el servidor como en el navegador (JavaScript).
- 34 pruebas automatizadas, todas pasan.

### Dificultades y soluciones
- **Python 3.15 es muy reciente:** se verificó que existieran paquetes compilados
  (wheels) para `mysqlclient` y `pillow`; sí existen, así que no fue necesario
  instalar compiladores ni usar PyMySQL.
- **El modelo de usuario personalizado debe existir antes de la primera migración**
  (Django no permite cambiarlo después sin rehacer la base). Por eso se creó en
  esta primera etapa.
- **Las pruebas no deben depender de MariaDB:** para correr pruebas, Django crea
  una base `test_biblioteca` y el usuario `biblioteca_app` normalmente no tiene
  permiso de crear bases. Se agregó `config/settings_test.py`, que usa SQLite en
  memoria.
- `startproject` genera una `SECRET_KEY` escrita en el código; se eliminó y ahora
  se lee del `.env` para que nunca llegue al repositorio.
- Django exige que el cierre de sesión sea con `POST` (por seguridad CSRF), así que
  el botón "Cerrar sesión" es un pequeño formulario con `{% csrf_token %}`.
