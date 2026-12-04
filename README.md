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

## Inicio rápido (Windows / PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # luego edita .env con tus datos reales
python manage.py migrate
python manage.py cargar_ejemplo  # datos de ejemplo (opcional)
python manage.py runserver
```

Abre <http://127.0.0.1:8000/>. Usuarios de ejemplo: `admin` / `AdminDemo2026` (administrador)
y `ana` / `LectorDemo2026` (usuario regular). Son contraseñas de demostración.

## Pruebas

```powershell
python manage.py test --settings=config.settings_test
```

126 pruebas automatizadas (registro, ISBN, reglas de préstamo, retraso y multa, permisos por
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
