# Manual del desarrollador

Guía para entender cómo está organizado el código y cómo modificarlo.

## 1. Tecnologías

| Parte | Tecnología |
|---|---|
| Lenguaje | Python 3.15 |
| Framework web | Django 6.1 |
| API REST | Django REST Framework 3.18 (autenticación por token y sesión) |
| Base de datos | MariaDB (driver `mysqlclient`, opcional en `requirements-mariadb.txt`); SQLite en modo revisión y en pruebas |
| Interfaz | Plantillas de Django + HTML, CSS y JavaScript sin librerías |
| Reportes | reportlab (PDF) y openpyxl (Excel) |
| Configuración | python-decouple (lee el archivo `.env`) |
| Archivos estáticos | whitenoise |

## 2. Estructura de carpetas

```
BIBLIOTECA/
├── config/                 Configuración del proyecto
│   ├── settings.py         Configuración principal (lee .env; MariaDB o SQLite)
│   ├── settings_test.py    Configuración para pruebas (SQLite)
│   └── urls.py             Rutas principales y páginas de error
├── core/                   Lo compartido por todos los módulos
│   ├── permisos.py         es_administrador() y AdministradorRequeridoMixin
│   ├── views.py            Inicio y páginas de error 403/404/500
│   ├── utilidades_pruebas.py  Funciones para crear datos en las pruebas
│   └── management/commands/cargar_ejemplo.py
├── usuarios/               Módulo a) Usuarios
├── libros/                 Módulo b) Libros
├── prestamos/              Módulo c) Préstamos y devoluciones
├── reportes/               Módulo d) Reportes y estadísticas
├── api/                    API REST (usa los services de los módulos)
├── templates/              Plantillas HTML (una carpeta por módulo)
│   ├── base.html           Plantilla base con el menú según el rol
│   ├── parciales/          Piezas reutilizables (formulario, paginación)
│   └── errores/            403.html, 404.html, 500.html
├── static/
│   ├── css/estilos.css
│   └── js/validaciones.js  Validaciones del navegador (ISBN, contraseña)
├── docs/                   Documentación
├── requirements.txt        Dependencias básicas (alcanzan para SQLite)
├── requirements-mariadb.txt  Básicas + mysqlclient (para MariaDB)
├── .env.example            Plantilla del .env (sin secretos reales)
└── manage.py
```

### Modos de configuración (`config/settings.py`)

| Condición | Base de datos | `SECRET_KEY` | `DEBUG` por defecto |
|---|---|---|---|
| El `.env` tiene `DB_NAME` | MariaDB | Obligatoria en `.env` | `False` |
| No hay `.env` o no tiene `DB_NAME` | SQLite (`db.sqlite3`) | Clave de desarrollo (o la del `.env` si existe) | `True` |

En modo SQLite se imprime un aviso en la terminal. `settings_test.py` fuerza el modo
SQLite (aunque el `.env` tenga MariaDB) y apaga el aviso. Las pruebas de
`ModoConfiguracionTests` (`core/tests.py`) comprueban los dos modos.

## 3. Arquitectura por capas

Cada módulo sigue la misma organización:

```
  Navegador / cliente de la API
            │
   ┌────────▼─────────┐     forms.py / serializers.py  → validan la ENTRADA
   │  views.py         │     (vistas web)  ·  api/views.py (vistas API)
   └────────┬─────────┘
            │ llaman a
   ┌────────▼─────────┐
   │  services.py      │  → REGLAS DE NEGOCIO (préstamos, multas, bajas...)
   └────────┬─────────┘
            │ usan
   ┌────────▼─────────┐
   │  models.py        │  → TABLAS, índices y restricciones de la base de datos
   └──────────────────┘
```

| Archivo | Responsabilidad | Ejemplo |
|---|---|---|
| `models.py` | Estructura de datos, índices, restricciones | `Libro`, `Prestamo` |
| `validators.py` | Validaciones reutilizables | `validar_isbn()` |
| `services.py` | Reglas de negocio, transacciones | `registrar_prestamo()` |
| `forms.py` | Validar lo que llega de un formulario web | `LibroForm` |
| `views.py` | Recibir la petición, llamar al servicio, responder | `PrestamoCrearView` |
| `templates/` | Presentación HTML | `prestamos/lista.html` |
| `tests.py` | Pruebas automatizadas del módulo | |

**Regla importante:** las vistas web y la API **no repiten reglas**: las dos llaman a las
mismas funciones de `services.py`. Por ejemplo, `registrar_prestamo()` se usa en
`prestamos/views.py`, en `api/views.py` y en `cargar_ejemplo`.

### Principios aplicados

- **S (responsabilidad única):** cada archivo tiene una sola tarea (ver tabla anterior).
  Las consultas de reportes (`reportes/services.py`) no saben nada de PDF ni de Excel.
- **O (abierto/cerrado):** para agregar un formato de reporte (p. ej. CSV) se crea una
  clase nueva en `reportes/generadores.py` y se registra en `GENERADORES`; para un reporte
  nuevo se agrega una línea en `REPORTES` (`reportes/views.py`). No se modifica lo existente.
- **L (sustitución):** `GeneradorPDF` y `GeneradorExcel` heredan de `GeneradorReporte` y se
  usan de forma intercambiable.
- **I (interfaces pequeñas):** los permisos de la API son clases pequeñas (`EsAdministrador`,
  `EsAdministradorOSoloLectura`) que se combinan según se necesite.
- **D (inversión de dependencias):** las vistas dependen de funciones de servicio, no de
  cómo se guardan los datos.
- **DRY:** `parciales/formulario.html` dibuja todos los formularios; `AdministradorRequeridoMixin`
  protege todas las vistas de administrador; `PrestamosBaseViewSet` comparte la lógica de
  consulta entre préstamos y devoluciones de la API.

## 4. Módulos

### a) Usuarios (`usuarios/`)
- `Usuario` extiende `AbstractUser`: agrega `rol` (`admin` / `usuario`), `email` único y
  `telefono`. La propiedad `es_administrador` es verdadera para el rol admin y los superusuarios.
- Contraseña segura: validadores de Django + `ComplejidadContrasenaValidator`
  (mayúscula, minúscula y número, mínimo 8).
- El registro público siempre crea usuarios regulares. El administrador crea, edita,
  activa/desactiva y elimina usuarios. No se puede eliminar a un usuario con préstamos
  (se debe desactivar).

### b) Libros (`libros/`)
- `validators.py`: `normalizar_isbn`, `es_isbn10_valido`, `es_isbn13_valido`, `validar_isbn`.
- Índices: `titulo`, `autor`, `activo` e `isbn` (único). Restricción `CHECK`
  `ejemplares_disponibles <= ejemplares_totales`.
- `services.py`: `crear_libro`, `actualizar_libro` (ajusta disponibles), `dar_de_baja`
  (física si no tiene historial, lógica si sí), `buscar_libros`, `inventario`.

### c) Préstamos (`prestamos/`)
- `Prestamo` y `ConfiguracionBiblioteca` (registro único con días de préstamo, máximo de
  préstamos activos y multa por día).
- `services.py`:
  - `registrar_prestamo()` valida las reglas y descuenta el ejemplar en una transacción
    con `select_for_update()`.
  - `registrar_devolucion()` calcula retraso y multa y libera el ejemplar.
  - `calcular_dias_retraso()` y `calcular_multa()` son funciones puras.

### d) Reportes (`reportes/`)
- `services.py` arma objetos `Reporte` → `Seccion` (encabezados + filas).
- `generadores.py` los convierte en PDF o Excel.
- Ruta de descarga: `/reportes/<tipo>/<formato>/` con `tipo` = `mas-prestados`,
  `movimientos`, `vencidos`, `historial` y `formato` = `pdf` o `excel`.
- `/reportes/estadisticas/` muestra indicadores y gráficas hechas con CSS.

### API (`api/`)
Ver [api.md](api.md).

## 5. Rutas principales

| Ruta | Quién | Descripción |
|---|---|---|
| `/cuentas/login/`, `/cuentas/registro/` | Público | Iniciar sesión, crear cuenta |
| `/` | Con sesión | Inicio con resumen |
| `/libros/` | Con sesión | Catálogo y búsqueda |
| `/libros/inventario/` | Admin | Inventario |
| `/prestamos/` | Con sesión | Admin: todos; usuario: "Mis préstamos" |
| `/prestamos/nuevo/`, `/prestamos/<id>/devolver/` | Admin | Préstamo y devolución |
| `/prestamos/configuracion/` | Admin | Multa, plazo y máximo |
| `/usuarios/` | Admin | Gestión de usuarios |
| `/reportes/`, `/reportes/estadisticas/` | Admin | Reportes y estadísticas |
| `/api/` | Token o sesión | API REST |
| `/admin/` | Admin | Panel de Django |

## 6. Seguridad

- Secretos en `.env` (nunca en el código ni en git).
- Protección **CSRF** en todos los formularios (`{% csrf_token %}`); el cierre de sesión y
  las acciones (desactivar, reactivar, devolver) son `POST`.
- Permisos por rol en vistas web (`AdministradorRequeridoMixin` → 403) y en la API.
- Contraseñas cifradas por Django (PBKDF2) y validadas como seguras.
- Cabeceras: `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`.
- Validación doble: en el navegador (`validaciones.js`, atributos HTML) y en el servidor
  (forms, serializers, modelos y restricciones de la base de datos).

## 7. Pruebas automatizadas

Se usa el `unittest` de Django (`django.test.TestCase`). Cada módulo tiene su `tests.py`.

```powershell
# Todas las pruebas (SQLite en memoria, no necesita MariaDB)
python manage.py test --settings=config.settings_test

# Solo un módulo
python manage.py test prestamos --settings=config.settings_test

# Una clase o una prueba específica
python manage.py test prestamos.tests.ReglasPrestamoTests --settings=config.settings_test

# Con más detalle (muestra el nombre de cada prueba)
python manage.py test --settings=config.settings_test -v 2
```

| Archivo | Qué prueba |
|---|---|
| `usuarios/tests.py` | Registro, correo válido/único, campos obligatorios, contraseña segura, roles, login/logout, permisos 403, gestión de usuarios |
| `libros/tests.py` | ISBN-10/13 (válidos, verificador incorrecto, formato), alta/baja/modificación, búsqueda, inventario, permisos |
| `prestamos/tests.py` | Reglas de préstamo, transacción (rollback), cálculo de retraso y multa, devoluciones, vistas |
| `reportes/tests.py` | Consultas, PDF y Excel válidos, descargas, permisos y **flujo completo** |
| `api/tests.py` | Token, 401/403, CRUD de libros, préstamos y devoluciones por API |
| `core/tests.py` | Páginas 403/404/500, CSRF, comando `cargar_ejemplo` y elección MariaDB/SQLite |

> **¿Y con MariaDB?** `python manage.py test` (sin `--settings`) usa MariaDB y crea la base
> `test_biblioteca`; para eso el usuario necesita permiso:
> `GRANT ALL PRIVILEGES ON test_biblioteca.* TO 'biblioteca_app'@'localhost';`

## 8. Flujo de trabajo con Git

- Rama principal: `main`. Cada módulo se desarrolló en su rama: `feature/usuarios`,
  `feature/libros`, `feature/prestamos`, `feature/reportes`, `feature/api-documentacion`.
- Al terminar una rama: correr pruebas → `git add -A` → revisar que no entren `.env` ni
  secretos (`git diff --cached --name-only`) → `git commit -F mensaje.txt` → unir a `main`
  con `git merge --no-ff` → `git push`.
- Antes de traer cambios: commit primero, luego `git fetch` y `git log HEAD..origin/main`;
  solo si hay commits nuevos, `git pull`.

## 9. Cómo agregar algo nuevo (ejemplos)

**Un reporte nuevo:** crea una función en `reportes/services.py` que devuelva un `Reporte`,
agrégala al diccionario `REPORTES` de `reportes/views.py` (con su formulario de filtros) y
pon un botón en `templates/reportes/index.html`.

**Una regla nueva de préstamo:** agrégala en `validar_reglas_prestamo()` de
`prestamos/services.py` lanzando `PrestamoError("motivo")`; la web y la API la mostrarán
automáticamente. Agrega su prueba en `prestamos/tests.py`.

**Un campo nuevo en un modelo:** edita `models.py`, corre
`python manage.py makemigrations` y `python manage.py migrate`.
