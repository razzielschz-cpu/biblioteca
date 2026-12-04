# Manual de instalación (Windows)

Este manual explica cómo dejar funcionando el Sistema de Gestión de Biblioteca en una
computadora con Windows 10 u 11.

Hay dos formas de instalarlo:

| Forma | Para quién | Base de datos | ¿Necesita `.env`? |
|---|---|---|---|
| **A. Inicio rápido** (modo revisión) | Quien solo quiere revisar o probar el proyecto | SQLite (archivo `db.sqlite3`) | No |
| **B. Instalación completa** | Desarrollo y entrega final | MariaDB | Sí |

El sistema elige la forma solo: **si no existe el archivo `.env` o no tiene `DB_NAME`, usa
SQLite**; si el `.env` tiene los datos de MariaDB, usa MariaDB.

---

## A. Inicio rápido para revisar el proyecto

Requisitos: **Python 3.12 o superior** (al instalarlo marca **"Add python.exe to PATH"**) y
**Git**. No se necesita MariaDB.

Copia y pega estos comandos en **PowerShell** o **CMD** (uno por uno o todos juntos):

```powershell
git clone https://github.com/razzielschz-cpu/biblioteca.git
cd biblioteca
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py cargar_ejemplo
.\venv\Scripts\python.exe manage.py runserver
```

Qué hace cada comando:

1. Descarga el proyecto en la carpeta `biblioteca`.
2. Entra a la carpeta.
3. Crea el entorno virtual `venv` (un Python propio del proyecto).
4. Instala las librerías (no incluye el driver de MariaDB, así que no requiere MariaDB).
5. Crea las tablas en `db.sqlite3`.
6. Carga usuarios, libros y préstamos de ejemplo.
7. Inicia el servidor.

> Se usa `.\venv\Scripts\python.exe` en lugar de activar el entorno para evitar el
> error de "ejecución de scripts deshabilitada" de PowerShell. Si `python` no se
> reconoce, cámbialo por `py` en el tercer comando.

Al iniciar, la terminal muestra este aviso, que es **normal** en el modo revisión:

```
========================================================================
 AVISO: no se encontró DB_NAME (falta el archivo .env o esa variable).
 Se usa SQLite (db.sqlite3) con una clave de desarrollo y DEBUG=True.
 ...
========================================================================
```

Abre <http://127.0.0.1:8000/> e inicia sesión con `admin` / `AdminDemo2026`
(administrador) o `ana` / `LectorDemo2026` (usuario regular). Son contraseñas de
demostración. Para detener el servidor presiona `Ctrl + C`.

Para correr las pruebas automatizadas:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings_test
```

Para volver a empezar con datos limpios, detén el servidor, borra el archivo
`db.sqlite3` y repite `migrate` y `cargar_ejemplo`.

> El modo revisión usa una clave secreta de desarrollo que es pública: **no lo uses
> para un sistema real**. Para eso sigue la instalación completa con MariaDB.

---

## B. Instalación completa con MariaDB

## 1. Requisitos

| Programa | Versión probada | Para qué sirve |
|---|---|---|
| Python | 3.15 (funciona con 3.12 o superior) | Lenguaje del sistema |
| MariaDB Server | 10.6 o superior | Base de datos |
| Git | 2.x | Descargar el código |

Al instalar Python, marca la casilla **"Add python.exe to PATH"**.

Para comprobar que están instalados, abre **PowerShell** y escribe:

```powershell
python --version
git --version
```

## 2. Preparar la base de datos en MariaDB

> Si la base `biblioteca` y el usuario `biblioteca_app` ya existen, salta al paso 3.

Abre la consola de MariaDB como administrador (por ejemplo, "MySQL Client (MariaDB)" en
el menú Inicio) y ejecuta (cambia la contraseña por una tuya):

```sql
CREATE DATABASE biblioteca CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'biblioteca_app'@'localhost' IDENTIFIED BY 'una-contraseña-segura';
GRANT ALL PRIVILEGES ON biblioteca.* TO 'biblioteca_app'@'localhost';
FLUSH PRIVILEGES;
```

## 3. Descargar el proyecto

```powershell
cd "D:\Tareas unitec 7mo cuatri"
git clone https://github.com/razzielschz-cpu/biblioteca.git BIBLIOTECA
cd BIBLIOTECA
```

## 4. Crear el entorno virtual e instalar dependencias

El entorno virtual (`venv`) es una carpeta con un Python propio del proyecto, para no
mezclar sus librerías con las de otros proyectos.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-mariadb.txt
```

`requirements-mariadb.txt` instala todo lo de `requirements.txt` más `mysqlclient`, el
driver que conecta Django con MariaDB.

Al activarlo verás `(venv)` al inicio de la línea. Si PowerShell dice que la ejecución de
scripts está deshabilitada, ejecuta una sola vez:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

> Cada vez que abras una nueva ventana de PowerShell para trabajar en el proyecto,
> vuelve a activar el entorno con `.\venv\Scripts\Activate.ps1`.

## 5. Crear el archivo `.env`

El archivo `.env` guarda los datos secretos (contraseña de la base de datos y clave de
Django). **Nunca se sube a GitHub** (está en `.gitignore`).

1. Copia el ejemplo:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Genera una clave secreta nueva:

   ```powershell
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

3. Abre `.env` con el Bloc de notas (`notepad .env`) y llena los valores:

   ```ini
   SECRET_KEY=la-clave-que-generaste-en-el-paso-2
   DEBUG=True
   DB_NAME=biblioteca
   DB_USER=biblioteca_app
   DB_PASSWORD=la-contraseña-real-de-biblioteca_app
   DB_HOST=127.0.0.1
   DB_PORT=3306
   ALLOWED_HOSTS=127.0.0.1,localhost
   ```

## 6. Crear las tablas

```powershell
python manage.py migrate
```

Debe terminar sin errores, con muchas líneas `Applying ... OK`.

## 7. Cargar datos de ejemplo (opcional, recomendado)

```powershell
python manage.py cargar_ejemplo
```

Crea 5 usuarios, 13 libros y 13 préstamos (incluye un préstamo vencido y devoluciones con
multa). Las contraseñas son **solo de demostración**:

| Usuario | Contraseña | Rol |
|---|---|---|
| `admin` | `AdminDemo2026` | Administrador |
| `ana`, `luis`, `maria`, `jorge` | `LectorDemo2026` | Usuario regular |

Si prefieres crear tu propio administrador:

```powershell
python manage.py createsuperuser
```

## 8. Iniciar el servidor

```powershell
python manage.py runserver
```

Abre en el navegador: <http://127.0.0.1:8000/>

- Sitio web: `http://127.0.0.1:8000/`
- API REST: `http://127.0.0.1:8000/api/`
- Panel de Django: `http://127.0.0.1:8000/admin/`

Para detener el servidor presiona `Ctrl + C`.

## 9. Correr las pruebas automatizadas

```powershell
python manage.py test --settings=config.settings_test
```

Usa SQLite en memoria, así que no necesita MariaDB ni el archivo `.env`. Debe terminar con
`OK`.

## 10. Ver las páginas de error personalizadas (opcional)

Las páginas 404/500 propias solo aparecen cuando `DEBUG=False`. Cambia en `.env`
`DEBUG=False`, reinicia el servidor y visita una dirección que no exista, por ejemplo
`http://127.0.0.1:8000/no-existe/`. Al terminar regresa a `DEBUG=True`.

## Problemas comunes

| Mensaje | Solución |
|---|---|
| Aparece el **AVISO** de SQLite aunque quieres usar MariaDB | El `.env` no existe, no está en la carpeta del proyecto o no tiene `DB_NAME` (paso 5). |
| `SECRET_KEY not found` | El `.env` tiene `DB_NAME` (modo MariaDB) pero le falta `SECRET_KEY` (paso 5). |
| `...no está instalado el driver mysqlclient...` | Falta `pip install -r requirements-mariadb.txt` (paso 4). |
| `Access denied for user 'biblioteca_app'` | La contraseña de `DB_PASSWORD` no coincide con la de MariaDB. |
| `Can't connect to server on '127.0.0.1'` | El servicio de MariaDB está detenido: ábrelo en "Servicios" de Windows e inícialo. |
| `Unknown database 'biblioteca'` | Falta crear la base (paso 2). |
| `No module named 'django'` | El entorno virtual no está activado (paso 4). |
| `Error: That port is already in use` | Ya hay un servidor corriendo; ciérralo o usa `python manage.py runserver 8001`. |
