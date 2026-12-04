# Sistema de Gestión de Biblioteca

Aplicación web para administrar una biblioteca: usuarios, libros, préstamos, devoluciones
y reportes. Proyecto de la **Fase 4 (Implementación)**.

**Tecnologías:** Python · Django 6.1 · MariaDB · Django REST Framework · HTML/CSS/JavaScript ·
reportlab (PDF) · openpyxl (Excel)

## Funcionalidades

| Módulo | Qué hace |
|---|---|
| **Usuarios** | Registro, edición, activación/desactivación y eliminación; roles Administrador y Usuario regular; inicio y cierre de sesión; contraseña segura |
| **Libros** | Alta, baja y modificación; validación de ISBN-10/ISBN-13 con dígito verificador; ejemplares totales y disponibles; búsqueda por título, autor e ISBN; inventario |
| **Préstamos** | Préstamo con fecha límite; no presta sin ejemplares, con préstamos vencidos o al llegar al máximo; disponibilidad actualizada en una transacción; devolución con días de retraso y multa configurable |
| **Reportes** | PDF y Excel: libros más prestados, préstamos y devoluciones por fechas, préstamos vencidos, historial por usuario; página de estadísticas |
| **API REST** | Libros, préstamos y devoluciones con autenticación por token y permisos por rol |

## Inicio rápido para revisar el proyecto (Windows, sin MariaDB)

Solo necesitas **Python 3.12 o superior** y **Git**. No hace falta MariaDB ni crear el
archivo `.env`: sin él, el sistema usa automáticamente SQLite (un archivo `db.sqlite3`).

Copia y pega en **PowerShell** o en **CMD**:

```powershell
git clone https://github.com/razzielschz-cpu/biblioteca.git
cd biblioteca
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py cargar_ejemplo
.\venv\Scripts\python.exe manage.py runserver
```

Abre <http://127.0.0.1:8000/> e inicia sesión:

| Usuario | Contraseña | Rol |
|---|---|---|
| `admin` | `AdminDemo2026` | Administrador |
| `ana` (también `luis`, `maria`, `jorge`) | `LectorDemo2026` | Usuario regular |

Son contraseñas de demostración. En la terminal aparecerá un **AVISO** que indica que se
está usando SQLite: es lo esperado en este modo. Para detener el servidor: `Ctrl + C`.

> Si `python` no se reconoce, usa `py` en su lugar (por ejemplo, `py -m venv venv`).

**Con MariaDB:** crea el archivo `.env` (ver `.env.example`) e instala el driver con
`.\venv\Scripts\python.exe -m pip install -r requirements-mariadb.txt`. Los pasos completos
están en el [manual de instalación](docs/manual_instalacion.md).

## Pruebas

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings_test
```

129 pruebas automatizadas (registro, ISBN, reglas de préstamo, retraso y multa, permisos por
rol, API, reportes y el flujo completo registro → préstamo → devolución → reporte).

## Documentación

- [Manual de instalación](docs/manual_instalacion.md)
- [Manual del desarrollador](docs/manual_desarrollador.md)
- [Especificación de la API](docs/api.md)
- [Bitácora de desarrollo](docs/bitacora.md)

## Capturas de pantalla

### Inicio de sesión
![Inicio de sesión](docs/capturas/login.png)

### Lista de libros
![Lista de libros](docs/capturas/libros.png)

### Registro de préstamo
![Préstamo](docs/capturas/prestamo.png)

### Reporte generado
![Reporte](docs/capturas/reporte.png)
