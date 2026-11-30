# UniMarket

Marketplace estudiantil del Instituto Tecnológico de Pachuca. Los
estudiantes pueden comprar, vender y coordinar entregas dentro del
campus. Incluye comprador y vendedor con vistas separadas, chat,
pagos simulados con tarjeta o PayPal, verificación de credenciales y
panel de administración.

Esta es la **versión 2** del proyecto: conserva el diseño de la
versión original y agrega roles, chat, pagos de práctica y guía rápida.

## Tecnologías

- Python
- Django
- PostgreSQL
- HTML
- CSS
- WhiteNoise (archivos estáticos en producción)
- Gunicorn (servidor WSGI)

## Estructura

```text
UniMarket_v2/
├── build.sh                    Build para Render
├── .env.example                Ejemplo de variables de entorno
├── .gitignore
├── .python-version             Versión de Python para Render
├── requirements.txt
├── run.bat                     Arranque local en Windows
├── config/                     Proyecto Django
│   ├── manage.py
│   ├── config/                 settings, urls, wsgi, asgi
│   ├── principal/              app: modelos, vistas, plantillas, estáticos
│   ├── media/                  archivos subidos (local)
│   └── db_config.bat           credenciales locales (ignorado por Git)
└── diagramas/
```

`manage.py` vive dentro de `config/`. Todos los comandos de Django se
ejecutan desde esa carpeta.

## Instalación local

1. Crear el entorno virtual:

   ```powershell
   python -m venv .venv
   ```

2. Activarlo:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

3. Instalar dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

4. Configurar variables de entorno. Copia `.env.example` como `.env`
   y escribe tus valores:

   ```powershell
   Copy-Item .env.example .env
   ```

   El archivo `.env` está ignorado por Git y nunca debe subirse.

   Alternativa en Windows: crea `config\db_config.bat` con las
   credenciales locales (también ignorado por Git):

   ```bat
   set "UM_DB_NAME=unimarket_v2"
   set "UM_DB_USER=postgres"
   set "UM_DB_PASSWORD=tu_contrasena"
   set "UM_DB_HOST=127.0.0.1"
   set "UM_DB_PORT=5432"
   ```

5. Aplicar migraciones:

   ```powershell
   cd config
   python manage.py migrate
   ```

6. (Opcional) Cargar datos de ejemplo:

   ```powershell
   python manage.py seed_unimarket
   ```

7. Ejecutar el servidor:

   ```powershell
   python manage.py runserver
   ```

   O desde la raíz del proyecto:

   ```powershell
   .\run.bat
   ```

Luego abre `http://127.0.0.1:8000/`.

## Variables de entorno

| Variable | Uso | Ejemplo |
|---|---|---|
| `SECRET_KEY` | Clave secreta de Django | valor largo y aleatorio |
| `DEBUG` | Modo depuración | `True` local / `False` producción |
| `DATABASE_NAME` | Nombre de la base | `unimarket_v2` |
| `DATABASE_USER` | Usuario de PostgreSQL | `postgres` |
| `DATABASE_PASSWORD` | Contraseña local | tu contraseña |
| `DATABASE_HOST` | Host local | `127.0.0.1` |
| `DATABASE_PORT` | Puerto local | `5432` |
| `DATABASE_URL` | URL completa (Render) | la entrega Render |
| `RENDER_EXTERNAL_HOSTNAME` | Dominio de Render | Render lo define |
| `ALLOWED_HOSTS` | Hosts extra separados por coma | `midominio.com` |
| `CSRF_TRUSTED_ORIGINS` | Orígenes CSRF extra | `https://midominio.com` |

En producción `SECRET_KEY` es obligatoria: si falta y `DEBUG=False`,
la aplicación no arranca.

## Cuentas demo

| Rol | Usuario | Contraseña |
|---|---|---|
| Comprador | alejandro | unimarket123 |
| Vendedor | daniel | unimarket123 |
| Vendedora | ana | unimarket123 |
| Administrador | admin | admin123 |

Cámbialas antes de usar el sitio con datos reales.

## Despliegue en Render

El proyecto está preparado para Render con `build.sh`, WhiteNoise,
Gunicorn y `dj-database-url`. No se incluyen credenciales.

- Build Command: `bash build.sh`
- Start Command: `gunicorn --chdir config config.wsgi:application`
- Root Directory: vacío (raíz del repositorio)
- Python: definido en `.python-version`

Variables mínimas en Render:

```text
SECRET_KEY=<clave larga y aleatoria>
DEBUG=False
DATABASE_URL=<Internal Database URL de Render>
```

Render define `RENDER_EXTERNAL_HOSTNAME` automáticamente y la
configuración la usa para `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS`.

Al terminar el primer despliegue puedes crear el administrador con:

```bash
python config/manage.py createsuperuser
```

o cargar los datos demo:

```bash
python config/manage.py seed_unimarket
```

(Ambos comandos desde la consola Shell del servicio en Render.)

## Archivos subidos (media)

Las credenciales e imágenes que suben los usuarios se guardan en
`config/media/`. En local funcionan normalmente.

**Limitación importante:** el disco de un servicio Render no es
persistente entre despliegues. Los archivos subidos se pierden al
volver a desplegar o reiniciar el servicio. Para conservarlos en
producción se necesita un almacenamiento externo (S3, Cloudinary,
etc.), que no está configurado en esta entrega. Mientras tanto, las
publicaciones y credenciales de ejemplo funcionan porque los datos
viven en PostgreSQL, pero las imágenes nuevas no sobreviven.

## Seguridad

- `.env`, `config/db_config.bat`, `media/` y `staticfiles/` están
  ignorados por Git.
- No se guardan contraseñas ni `SECRET_KEY` en el código.
- En producción `DEBUG=False` y las cookies se envían por HTTPS.
