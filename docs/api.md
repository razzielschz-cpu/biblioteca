# Especificación de la API REST

La API está hecha con **Django REST Framework**. Todas las respuestas son JSON.

- **URL base:** `http://127.0.0.1:8000/api/`
- **API navegable:** si abres `http://127.0.0.1:8000/api/` en el navegador con la sesión
  iniciada, DRF muestra una página para probar los endpoints.

## Autenticación

Hay dos formas:

1. **Token** (para programas, Postman, curl). Primero se pide el token y luego se manda
   en cada petición en la cabecera `Authorization: Token <token>`.
2. **Sesión** (la misma del sitio web). Útil con la API navegable. Las peticiones que
   modifican datos (POST, PATCH, DELETE) necesitan el token CSRF, igual que los formularios.

Sin credenciales la API responde **401 Unauthorized**.

## Permisos por rol

| Endpoint | Usuario regular | Administrador |
|---|---|---|
| `GET /api/libros/` | ✅ (solo libros activos) | ✅ (incluye dados de baja) |
| `POST/PUT/PATCH/DELETE /api/libros/` | ❌ 403 | ✅ |
| `GET /api/prestamos/` | ✅ solo los suyos | ✅ todos |
| `POST /api/prestamos/` | ❌ 403 | ✅ |
| `GET /api/devoluciones/` | ✅ solo las suyas | ✅ todas |
| `POST /api/devoluciones/` | ❌ 403 | ✅ |

## Códigos de respuesta

| Código | Significado |
|---|---|
| 200 OK | Consulta o modificación exitosa |
| 201 Created | Se creó el registro |
| 204 No Content | Se eliminó el registro |
| 400 Bad Request | Datos inválidos o una regla de negocio no se cumple (el motivo viene en `detail` o en el campo) |
| 401 Unauthorized | No se enviaron credenciales o son incorrectas |
| 403 Forbidden | El usuario no tiene el rol necesario |
| 404 Not Found | El registro no existe (o no le pertenece al usuario) |
| 409 Conflict | No se puede borrar un libro con ejemplares prestados |

## Paginación

Las listas devuelven 20 registros por página:

```json
{
  "count": 13,
  "next": "http://127.0.0.1:8000/api/libros/?page=2",
  "previous": null,
  "results": [ ... ]
}
```

> En los ejemplos se usa `curl.exe` (viene con Windows 10/11). En PowerShell escribe
> `curl.exe` y no `curl`, porque `curl` es un alias de otro comando.

---

## 1. Obtener token

`POST /api/token/`

| Campo | Tipo | Obligatorio |
|---|---|---|
| `username` | texto | sí |
| `password` | texto | sí |

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/token/ -d "username=admin" -d "password=AdminDemo2026"
```

Respuesta `200`:

```json
{ "token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b" }
```

Credenciales incorrectas → `400` con `non_field_errors`.

En los siguientes ejemplos reemplaza `TU_TOKEN` por el token obtenido.

---

## 2. Libros

### Listar y buscar — `GET /api/libros/`

Parámetros opcionales:

| Parámetro | Valores | Descripción |
|---|---|---|
| `q` | texto | Texto a buscar |
| `campo` | `todos` (por defecto), `titulo`, `autor`, `isbn` | Dónde buscar |
| `page` | número | Página |

```powershell
curl.exe "http://127.0.0.1:8000/api/libros/?q=rulfo&campo=autor" -H "Authorization: Token TU_TOKEN"
```

Respuesta `200`:

```json
{
  "count": 1, "next": null, "previous": null,
  "results": [
    {
      "id": 2,
      "titulo": "Pedro Páramo",
      "autor": "Juan Rulfo",
      "isbn": "9788437604183",
      "editorial": "Cátedra",
      "anio_publicacion": 1955,
      "ejemplares_totales": 2,
      "ejemplares_disponibles": 2,
      "ejemplares_prestados": 0,
      "estado": "Disponible",
      "activo": true
    }
  ]
}
```

`estado` puede ser `Disponible`, `Prestado` (sin ejemplares disponibles) o `Dado de baja`.

### Consultar uno — `GET /api/libros/{id}/`

```powershell
curl.exe http://127.0.0.1:8000/api/libros/2/ -H "Authorization: Token TU_TOKEN"
```

### Crear — `POST /api/libros/` (administrador)

| Campo | Tipo | Obligatorio | Reglas |
|---|---|---|---|
| `titulo` | texto (200) | sí | |
| `autor` | texto (150) | sí | |
| `isbn` | texto | sí | ISBN-10 o ISBN-13 válido (dígito verificador); se aceptan guiones; único |
| `editorial` | texto (120) | no | |
| `anio_publicacion` | entero | no | 1450 – 2100 |
| `ejemplares_totales` | entero | no (1) | mínimo 1 |

`ejemplares_disponibles` no se envía: al crear es igual a `ejemplares_totales`.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/libros/ -H "Authorization: Token TU_TOKEN" -H "Content-Type: application/json" -d "{\"titulo\": \"Clean Architecture\", \"autor\": \"Robert C. Martin\", \"isbn\": \"978-0-13-449416-6\", \"ejemplares_totales\": 2}"
```

Respuesta `201`: el libro creado (con `isbn` sin guiones).

Error de ISBN → `400`:

```json
{ "isbn": ["El dígito verificador del ISBN-13 no es correcto."] }
```

### Modificar — `PUT` o `PATCH /api/libros/{id}/` (administrador)

`PATCH` cambia solo los campos enviados. Si cambia `ejemplares_totales`, los disponibles
se ajustan solos. No se puede dejar un total menor que los ejemplares prestados (→ `400`).

```powershell
curl.exe -X PATCH http://127.0.0.1:8000/api/libros/2/ -H "Authorization: Token TU_TOKEN" -H "Content-Type: application/json" -d "{\"ejemplares_totales\": 4}"
```

### Dar de baja — `DELETE /api/libros/{id}/` (administrador)

| Situación | Respuesta |
|---|---|
| Nunca se ha prestado | `204` y se elimina |
| Tiene historial de préstamos | `200` `{"detail": "El libro tiene historial: se dio de baja (activo=false)."}` |
| Tiene ejemplares prestados | `409` `{"detail": "No se puede dar de baja: tiene ejemplares prestados."}` |

---

## 3. Préstamos

### Listar — `GET /api/prestamos/`

| Parámetro | Valores |
|---|---|
| `estado` | `activos`, `vencidos`, `devueltos` (vacío = todos) |

```powershell
curl.exe "http://127.0.0.1:8000/api/prestamos/?estado=vencidos" -H "Authorization: Token TU_TOKEN"
```

Respuesta `200`:

```json
{
  "count": 1, "next": null, "previous": null,
  "results": [
    {
      "id": 9,
      "usuario": 3,
      "usuario_nombre": "Luis Mora Pérez",
      "libro": 6,
      "libro_titulo": "Rayuela",
      "fecha_prestamo": "2026-11-04",
      "fecha_limite": "2026-11-18",
      "fecha_devolucion": null,
      "estado": "activo",
      "vencido": true,
      "dias_retraso": 0,
      "multa": "0.00"
    }
  ]
}
```

### Consultar uno — `GET /api/prestamos/{id}/`

### Registrar préstamo — `POST /api/prestamos/` (administrador)

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario` | id | sí | Usuario que recibe el libro |
| `libro` | id | sí | Libro a prestar |
| `fecha_limite` | fecha `AAAA-MM-DD` | no | Si no se envía, hoy + días configurados (14 por defecto) |

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/prestamos/ -H "Authorization: Token TU_TOKEN" -H "Content-Type: application/json" -d "{\"usuario\": 2, \"libro\": 7}"
```

Respuesta `201`: el préstamo creado. El libro queda con un ejemplar disponible menos.

Si una regla no se cumple → `400` con el motivo:

```json
{ "detail": "El usuario tiene 1 préstamo(s) vencido(s). Debe devolverlos antes de pedir otro." }
```

Otros motivos posibles: no hay ejemplares disponibles, el usuario llegó al máximo de
préstamos activos, el usuario o el libro están inactivos, la fecha límite no es posterior a hoy.

---

## 4. Devoluciones

### Listar — `GET /api/devoluciones/`

Devuelve los préstamos con estado `devuelto` (mismo formato que préstamos).

### Registrar devolución — `POST /api/devoluciones/` (administrador)

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `prestamo` | id | sí | Préstamo que se devuelve |
| `fecha_devolucion` | fecha `AAAA-MM-DD` | no | Hoy por defecto; no puede ser futura ni anterior al préstamo |

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/devoluciones/ -H "Authorization: Token TU_TOKEN" -H "Content-Type: application/json" -d "{\"prestamo\": 9}"
```

Respuesta `201` (ejemplo con retraso):

```json
{
  "id": 9,
  "usuario": 3,
  "usuario_nombre": "Luis Mora Pérez",
  "libro": 6,
  "libro_titulo": "Rayuela",
  "fecha_prestamo": "2026-11-04",
  "fecha_limite": "2026-11-18",
  "fecha_devolucion": "2026-12-04",
  "estado": "devuelto",
  "vencido": false,
  "dias_retraso": 16,
  "multa": "160.00"
}
```

`dias_retraso` = días entre la fecha límite y la devolución (0 si fue a tiempo).
`multa` = `dias_retraso` × multa por día configurada (10.00 MXN por defecto).

Si el préstamo ya estaba devuelto → `400` `{"detail": "Este préstamo ya fue devuelto."}`.
