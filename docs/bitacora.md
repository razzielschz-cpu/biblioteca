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

---

## Etapa 2 — Módulo de Libros
**Fecha:** 2026-12-04 · **Rama:** `feature/libros`

### Avances
- Modelo `Libro` con título, autor, ISBN (único), editorial, año, ejemplares
  totales y disponibles, y bandera `activo` (baja lógica).
- Índices en `titulo`, `autor` y `activo`; el ISBN tiene índice único.
- Restricción `CHECK` en la base de datos: disponibles ≤ totales.
- Validación de ISBN-10 e ISBN-13 con dígito verificador (`libros/validators.py`)
  y la misma lógica en JavaScript para avisar antes de enviar el formulario.
- Alta, modificación y baja (solo administrador). La baja elimina el libro si nunca
  se prestó; si tiene historial, lo marca como "Dado de baja".
- Al cambiar el total de ejemplares, los disponibles se ajustan solos; no se permite
  bajar el total por debajo de los ejemplares prestados.
- Búsqueda por título, autor o ISBN, y página de inventario con totales.
- 30 pruebas nuevas (64 en total), todas pasan.

### Dificultades y soluciones
- **ISBN con guiones:** el campo en la base guarda 13 caracteres, pero el usuario
  puede escribir "978-0-306-40615-7" (17). Django valida la longitud antes de
  limpiar, así que el formulario acepta hasta 17 caracteres, quita guiones y
  después valida el dígito verificador.
- **Editar el total de ejemplares:** la validación del modelo (disponibles ≤ totales)
  fallaba al reducir el total aunque fuera válido. Se resolvió calculando los nuevos
  disponibles antes de validar (`calcular_disponibles`) y se repite el cálculo
  dentro de una transacción con `select_for_update` para evitar choques con un
  préstamo simultáneo.
- **Búsqueda e índices:** una búsqueda "contiene" (`LIKE '%texto%'`) no aprovecha
  índices; por eso la búsqueda por ISBN es "empieza con", que sí usa el índice.
- Django 6 cambió el parámetro de `CheckConstraint` de `check=` a `condition=`.

---

## Etapa 3 — Préstamos y devoluciones
**Fecha:** 2026-12-04 · **Rama:** `feature/prestamos`

### Avances
- Modelo `Prestamo` (usuario, libro, fecha de préstamo, fecha límite, fecha de
  devolución, estado, días de retraso, multa, quién lo registró) con índices
  compuestos para las consultas frecuentes (préstamos activos de un usuario,
  préstamos vencidos).
- Modelo `ConfiguracionBiblioteca` (un solo registro) editable por el
  administrador: días de préstamo, máximo de préstamos activos y multa por día.
- `prestamos/services.py` concentra las reglas:
  - No se presta si no hay ejemplares, si el usuario tiene préstamos vencidos,
    si llegó al máximo, si el usuario o el libro están inactivos, o si la fecha
    límite no es posterior a la de préstamo.
  - El préstamo y la devolución actualizan la disponibilidad del libro dentro de
    una transacción (`transaction.atomic` + `select_for_update`).
  - La devolución calcula los días de retraso y la multa.
- Vistas: lista de préstamos con filtros (activos, vencidos, devueltos), nuevo
  préstamo, devolución con vista previa de la multa, configuración y "Mis
  préstamos" para usuarios regulares. La página de inicio muestra un resumen.
- 26 pruebas nuevas (90 en total), todas pasan.

### Dificultades y soluciones
- **Probar que la transacción realmente revierte los cambios:** se simuló una
  falla al guardar el préstamo (con `unittest.mock`) y se comprobó que el libro
  no quedó con un ejemplar menos.
- **Préstamos simultáneos:** si dos administradores prestan el último ejemplar al
  mismo tiempo, ambos podrían ver "1 disponible". Se resolvió bloqueando la fila
  del libro y del usuario con `select_for_update()` hasta terminar la transacción.
- **Fechas y zona horaria:** se usa `timezone.localdate()` (fecha de la Ciudad de
  México) y campos `DateField`, para que un préstamo hecho a las 11 p.m. no quede
  con la fecha del día siguiente (UTC).
- **Eliminar usuarios o libros con historial:** las llaves foráneas usan
  `on_delete=PROTECT`; el servicio de usuarios convierte ese error en un mensaje
  claro ("desactívalo") y el de libros hace una baja lógica.

---

## Etapa 4 — Reportes y estadísticas
**Fecha:** 2026-12-04 · **Rama:** `feature/reportes`

### Avances
- `reportes/services.py`: consultas que arman un objeto `Reporte` (título,
  descripción y secciones con encabezados y filas), sin saber de formatos:
  - Libros más prestados (opcionalmente por rango de fechas).
  - Préstamos y devoluciones por rango de fechas (con total de multas).
  - Préstamos vencidos (con días de atraso).
  - Historial por usuario.
- `reportes/generadores.py`: `GeneradorPDF` (reportlab) y `GeneradorExcel`
  (openpyxl), ambos heredan de `GeneradorReporte`. Agregar un formato nuevo
  (por ejemplo CSV) solo requiere una clase nueva.
- Página de reportes con filtros y botones de descarga PDF/Excel.
- Página de estadísticas: indicadores (títulos, ejemplares, usuarios, préstamos
  activos y vencidos, multas del mes) y dos gráficas de barras hechas solo con
  HTML/CSS (top 5 de libros y préstamos por mes), sin librerías externas.
- Prueba de **flujo completo**: registro → préstamo → devolución → reporte.
- 15 pruebas nuevas (105 en total), todas pasan.

### Dificultades y soluciones
- **Caracteres especiales en PDF:** reportlab interpreta `&` y `<` como formato;
  un título como "Libro & Otro" rompía el PDF. Se escapan los textos con
  `xml.sax.saxutils.escape` (hay una prueba con ese caso).
- **Nombres de hojas de Excel:** máximo 31 caracteres y sin `\ / ? * [ ] :`; se
  limpian automáticamente.
- **Agrupar por mes en MariaDB:** las funciones de fecha de MariaDB con zona
  horaria requieren cargar tablas de zonas horarias en el servidor. Para evitarlo,
  los préstamos por mes se cuentan con 6 consultas sencillas por rango de fechas
  sobre campos `DateField`.
- **Textos largos en tablas PDF:** cada celda es un `Paragraph` para que el texto
  haga salto de línea en lugar de salirse de la página.

---

## Etapa 5 — API REST, datos de ejemplo y documentación
**Fecha:** 2026-12-04 · **Rama:** `feature/api-documentacion`

### Avances
- App `api` con Django REST Framework:
  - `/api/libros/` (CRUD; lectura para todos, escritura solo administrador).
  - `/api/prestamos/` y `/api/devoluciones/` (consulta según el rol; registro solo
    administrador).
  - `/api/token/` para obtener un token de autenticación.
  - Las vistas de la API llaman a los mismos `services` que la web, así que las
    reglas (ISBN, ejemplares, vencidos, multas) son idénticas en ambos lados.
- Comando `python manage.py cargar_ejemplo`: 5 usuarios, 13 libros (con ISBN reales
  y válidos) y 13 préstamos con casos variados (activo, vencido, devuelto a tiempo y
  con multa). Se puede correr varias veces sin duplicar datos.
- Documentación: `README.md`, `manual_instalacion.md`, `manual_desarrollador.md`,
  `api.md` y esta bitácora.
- Se verificó el sistema con un servidor real (base SQLite temporal y `DEBUG=False`):
  todos los ejemplos de `api.md` dan las respuestas documentadas, la página 404 propia
  se muestra con estilos, y el PDF y las gráficas se revisaron visualmente.
- 21 pruebas nuevas (126 en total), todas pasan.

### Dificultades y soluciones
- **401 contra 403:** si la autenticación por sesión va primero, DRF responde 403 a
  una petición sin credenciales (la sesión no define cabecera `WWW-Authenticate`). Se
  puso `TokenAuthentication` primero para que responda 401 (no autenticado) y 403
  quede solo para "autenticado pero sin permiso"; hay una prueba que lo verifica.
- **ISBN con guiones en la API:** igual que en el formulario, el serializador acepta
  hasta 17 caracteres, normaliza y luego valida y revisa que no esté repetido.
- **Errores de negocio en la API:** las excepciones de los servicios (`PrestamoError`,
  `LibroError`) se convierten en respuestas 400/409 con el motivo en `detail`.
- **Datos de ejemplo coherentes:** los préstamos se crean en orden cronológico con
  el mismo servicio que usa la web, para que respeten las reglas (por ejemplo, el
  usuario con un préstamo vencido no recibe préstamos posteriores).
- **Verificación con MariaDB pendiente del lado del usuario:** por seguridad no se
  leyó ni se creó el archivo `.env`, así que la conexión real a MariaDB
  (`migrate` y `cargar_ejemplo`) la debe ejecutar el usuario siguiendo el manual de
  instalación.

---

## Etapa 6 — Arranque fácil para revisar el proyecto
**Fecha:** 2026-12-04 · **Rama:** `feature/arranque-facil`

### Avances
- Antes de empezar se trajeron los cambios del remoto (un compañero agregó al README
  una sección de capturas de pantalla).
- `config/settings.py` ahora tiene dos modos:
  - **MariaDB:** si el `.env` tiene `DB_NAME` (funciona igual que antes).
  - **Revisión:** si no hay `.env` o no tiene `DB_NAME`, usa SQLite (`db.sqlite3`,
    ignorado por git), una clave de desarrollo y `DEBUG=True`, y muestra un aviso en
    la terminal.
- `mysqlclient` se movió a `requirements-mariadb.txt`. Así `requirements.txt` se
  instala en cualquier PC aunque no tenga MariaDB; si alguien configura MariaDB sin
  el driver, el sistema le dice qué comando ejecutar.
- README y manual de instalación con un "Inicio rápido para revisar el proyecto" de
  copiar y pegar en Windows.
- 3 pruebas nuevas que cargan la configuración en otro proceso y comprueban qué
  base de datos elige (129 en total).
- Verificación del caso del profesor: se clonó el repositorio en otra carpeta (sin
  `.env`), se creó un entorno virtual nuevo y se siguieron los comandos del README:
  `pip install` no instaló `mysqlclient`, `migrate`, `cargar_ejemplo` y las pruebas
  funcionaron, y con `runserver` se pudo iniciar sesión y descargar un PDF.

### Dificultades y soluciones
- **El aviso salía dos veces:** `runserver` carga la configuración en dos procesos
  (uno vigila cambios en el código y otro atiende). Se usa la variable `RUN_MAIN`,
  que Django pone solo en el segundo, para imprimirlo una vez.
- **Las pruebas no deben depender del `.env`:** `settings_test.py` fuerza el modo
  SQLite (las variables de entorno tienen prioridad sobre el `.env`) y apaga el aviso.
- **Probar "sin `.env`" sin tocar el `.env` real:** python-decouple busca el `.env`
  en la carpeta del proyecto, así que la prueba completa se hizo sobre un clon en una
  carpeta temporal.
- **Archivo `db.sqlite3-journal`:** durante la verificación se interrumpió un
  `migrate` y quedó este archivo temporal de SQLite sin ignorar; se agregó
  `*.sqlite3-journal` al `.gitignore`.
- **Error en el procedimiento de commit:** la revisión de secretos marcó valores
  falsos de una prueba (`DB_PASSWORD='x'`), pero por cómo estaba escrito el comando,
  el commit se ejecutó de todos modos y con un mensaje equivocado. No se había subido
  nada: se revisó el contenido a mano (sin secretos reales ni `.env`) y se corrigió
  el mensaje con `git commit --amend`. Desde entonces la revisión y el commit están
  en un solo script que no permite hacer commit si la revisión falla.
