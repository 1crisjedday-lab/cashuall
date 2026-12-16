# Proyecto Inventario IA

[![CI](https://github.com/1crisjedday-lab/cashuall/actions/workflows/ci.yml/badge.svg)](https://github.com/1crisjedday-lab/cashuall/actions/workflows/ci.yml)

Aplicación web inteligente (Flutter Web) con backend REST en FastAPI, base de datos PostgreSQL, asistente conversacional e interpretación de facturas con **Google Gemini API**, escáner de códigos en el navegador y predicción de demanda con **Scikit-learn**, orientada a pequeños negocios, bodegas y tiendas de barrio en Perú (moneda predeterminada `S/`).

---

## 1. Arquitectura del Proyecto

```text
├── backend/                  # API REST Python + FastAPI (arquitectura por capas)
│   ├── alembic/              # Migraciones de PostgreSQL
│   ├── app/
│   │   ├── ai/               # Cliente oficial google-genai, asistente con tools DB y parser de facturas
│   │   ├── api/v1/           # Routers REST (auth, business, dashboard, inventory, transactions, intelligence)
│   │   ├── core/             # Config, DB session, JWT + bcrypt security, logging, excepciones
│   │   ├── ml/               # Motor de predicción (promedio móvil + Ridge / GradientBoosting + MAE/RMSE)
│   │   ├── models/           # 14 entidades ORM SQLAlchemy normalizadas y aisladas por business_id
│   │   ├── repositories/     # Acceso a datos aislado por negocio
│   │   ├── schemas/          # Esquemas Pydantic v2
│   │   ├── seeds/            # Datos iniciales sintéticos de demostración (is_synthetic=True)
│   │   └── services/         # Lógica transaccional, alertas deduplicadas, reportes CSV, sync offline
│   ├── Dockerfile
│   ├── requirements.txt      # Dependencias de ejecución (runtime)
│   ├── requirements-dev.txt  # Runtime + pytest para desarrollo/CI
│   ├── start.sh              # Entrypoint Docker: migraciones + uvicorn ($PORT)
│   └── tests/                # Pruebas unitarias y de integración con Pytest
├── mobile/                   # Aplicación Flutter Web (Material Design 3, verde esmeralda)
│   ├── web/                  # Soporte Flutter Web
│   ├── lib/
│   │   ├── config/           # URL base del API (sin claves privadas)
│   │   ├── core/             # Tema M3, Dio + refresh JWT, almacenamiento offline en memoria, formateadores S/
│   │   ├── features/         # 18 pantallas funcionales por módulo
│   │   ├── models/           # Modelos tipados
│   │   ├── navigation/       # GoRouter con guards + barra inferior de 5 secciones
│   │   ├── providers/        # Riverpod state management
│   │   ├── repositories/     # Repositorios conectados al backend y fallback offline
│   │   └── widgets/          # Componentes UI reutilizables y gráficos fl_chart
│   └── test/
├── scripts/
│   └── vercel-build-web.sh   # Build Flutter Web reproducible para Vercel
├── .env.example              # Plantilla de variables de entorno (sin credenciales reales)
├── docker-compose.yml        # Orquestación de PostgreSQL 16 + Redis 7 + Backend FastAPI
├── vercel.json               # Configuración de despliegue estático del frontend en Vercel
└── README.md
```

---

## 2. Tecnologías Utilizadas

- **Aplicación Web (`/mobile`)**: Flutter Web, Dart, Material Design 3, Riverpod, GoRouter, Dio, `flutter_secure_storage`, `mobile_scanner` (ZXing en web), `fl_chart`, `share_plus` (Web Share API con descarga de respaldo).
- **Backend (`/backend`)**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, PyJWT, bcrypt, `google-genai`, Scikit-learn, Pandas, NumPy.
- **Base de Datos**: PostgreSQL 16 + Alembic.
- **Rate limiting compartido**: Redis 7 + `redis-py` (`REDIS_URL`), incluido en `docker-compose.yml` y recomendado con un proveedor gestionado en producción.
- **Correo transaccional**: Resend por API HTTPS (recomendado en Render/Railway) o SMTP configurable.

---

## 3. Requisitos Previos

- **Backend**: Python 3.12+ (verificado en 3.14.7) y PostgreSQL 16 (o Docker Desktop).
- **Web**: Flutter SDK 3.50.1 recomendado (el CI y `scripts/vercel-build-web.sh` usan esa versión) con soporte web habilitado y un navegador moderno (Chrome, Edge o Firefox).
- **Opcional**: Redis 7 para compartir el rate limiting entre workers (Docker Compose ya lo incluye) y una API Key de Google Gemini (`GEMINI_API_KEY`) obtenida desde Google AI Studio.

---

## 4. Configuración de Variables de Entorno

1. Copia `.env.example` a `.env` en la raíz del proyecto:
   ```bash
   cp .env.example .env
   ```
2. Edita `.env` con tus credenciales locales de PostgreSQL y una clave secreta JWT segura.
3. **Seguridad**: La variable `GEMINI_API_KEY` vive **exclusivamente** en el backend (`.env`). Nunca la coloques dentro de `/mobile`.
   - Si `GEMINI_API_KEY` está vacía, el backend activa automáticamente un **modo de demostración claramente identificado** (`demo_local_db` para el asistente usando consultas reales a PostgreSQL, y `demo_regex_parser` para texto de facturas).
4. **Sesiones y límites de intentos**:
   - Los refresh tokens se **rotan** en cada uso y se **revocan** al cerrar sesión o al cambiar/restablecer la contraseña.
   - Si se reutiliza un refresh token ya rotado, el backend responde `401` y revoca todas las sesiones activas del usuario.
   - En producción el CORS solo acepta los orígenes listados en `CORS_ORIGINS`; el permiso automático para `localhost`/`127.0.0.1`/`10.0.2.2` en cualquier puerto se aplica solo fuera de producción.
   - Los endpoints de autenticación tienen **rate limiting** configurable (`RATE_LIMIT_*`), por IP y por alcance. Define `REDIS_URL` para compartir los contadores entre workers/procesos (Redis 7 ya incluido en `docker-compose.yml`); si no se define o Redis falla, el backend usa el limitador en memoria por proceso como respaldo.
   - Activa `TRUST_PROXY_HEADERS=true` solo si el backend está detrás de un proxy confiable que reescribe las cabeceras de reenvío.
    - En producción define `APP_ENV=production`, `DEBUG=false` y un `JWT_SECRET_KEY` aleatorio de al menos 32 caracteres. El backend **rechaza arrancar** con `DEBUG=true`, con el secreto de ejemplo o sin un proveedor de correo configurado, y el endpoint de datos demo queda deshabilitado.
    - En Vercel define `CORS_ORIGINS` con el dominio exacto de producción (por ejemplo `https://inventario-ia.vercel.app`); varios orígenes se separan por coma.
5. **Recuperación de contraseña por correo (Resend o SMTP)**:
    - **Resend (recomendado en Render/Railway)**: define `RESEND_API_KEY` y `EMAIL_FROM_EMAIL` con un remitente de un dominio verificado en Resend. Usa HTTPS (puerto 443), por lo que funciona incluso en planes gratuitos donde los puertos SMTP están bloqueados.
    - **SMTP**: configura `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` y `SMTP_FROM_EMAIL` (o `SMTP_USERNAME` como remitente). En producción SMTP es obligatorio en la nube solo si no usas Resend; el puerto 25 está bloqueado en Render/Railway y los planes gratuitos suelen bloquear 465/587.
    - Si `RESEND_API_KEY` está definido, tiene prioridad sobre SMTP. El código de recuperación se almacena solo como hash y se envía por correo.
    - Con `DEBUG=true` (desarrollo y pruebas) la API además devuelve `reset_token_preview` para probar el flujo sin servidor de correo; con `DEBUG=false` nunca se expone en la respuesta.
    - Si el envío falla, el endpoint responde igual sin revelar si el correo existe y registra el error en los logs.

---

## 5. Configuración de PostgreSQL y Migraciones

### Opción A: Con Docker Compose (recomendada)
```bash
docker compose up --build
```
Esto levanta PostgreSQL 16, Redis 7 y la API, ejecuta `alembic upgrade head` y expone FastAPI en `http://localhost:8000`.

### Opción B: PostgreSQL Local
1. Crea la base de datos en PostgreSQL 16:
   ```sql
   CREATE DATABASE inventario_ia;
   ```
2. Asegúrate de que `DATABASE_URL` en `.env` apunte a tu instancia local, por ejemplo:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres:tu_password@localhost:5432/inventario_ia
   ```
3. Ejecuta las migraciones con Alembic desde `/backend`:
   ```bash
   cd backend
   .venv\Scripts\alembic.exe upgrade head
   ```

---

## 6. Instalación y Ejecución del Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

`requirements-dev.txt` incluye `pytest` para desarrollo y CI; la imagen Docker instala solo `requirements.txt` (dependencias de ejecución).

- Documentación interactiva Swagger/OpenAPI: `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/health`

---

## 7. Ejecución de la Aplicación Web (Flutter)

```bash
cd mobile
flutter pub get
flutter run -d chrome
```

La app usa por defecto `http://localhost:8000/api/v1`. Para apuntar a otro backend:

```bash
flutter run -d chrome --dart-define=API_BASE_URL=http://MI_SERVIDOR:8000/api/v1
```

### Build para demo

```bash
cd mobile
flutter build web --release
python -m http.server 8080 --directory build/web
```

Abre `http://localhost:8080/#/login` (el backend debe estar en `http://localhost:8000`). Si la base está vacía, pulsa **Preparar cuenta demo** en el login (endpoint `POST /api/v1/auth/demo-seed`, disponible solo con `APP_ENV=development` y `DEBUG=true`). Para apuntar el build a otro backend:

```bash
flutter build web --release --dart-define=API_BASE_URL=http://MI_SERVIDOR:8000/api/v1
```

> La lectura de facturas se realiza pegando el texto y usando la interpretación con IA (no requiere cámara ni app Android). El escáner de códigos de barras usa ZXing en web (requiere internet); si la cámara o ZXing no están disponibles, permite ingresar el código manualmente. La exportación CSV usa la Web Share API con descarga de respaldo en el navegador.
>
> En producción sirve la app por HTTPS (la cámara y `flutter_secure_storage` lo requieren) y agrega su origen exacto a `CORS_ORIGINS` en el backend.

---

## 8. Integración de Gemini y ML

- **Asistente Virtual (`/api/v1/assistant/chat`)**: Usa `google-genai` (`gemini-3.7-flash` configurable en `GEMINI_MODEL`) con **function/tool calling** conectado a consultas reales de la base de datos del negocio autenticado (stock disponible, productos por agotarse, ventas del día, top vendidos, baja rotación). Nunca inventa cifras.
- **Lector Inteligente de Facturas (`/api/v1/invoices/interpret-text` e `/interpret-image`)**: En la app web se pega el texto de la factura; el backend estructura proveedor, comprobante e ítems asociándolos al catálogo real, y **exige confirmación del usuario** antes de registrar la compra. El endpoint de imagen sigue disponible para integraciones que envíen una imagen.
- **Predicción de Demanda (`/api/v1/predictions`)**: Compara un baseline de promedio móvil (7 días) frente a modelos de `scikit-learn` (`Ridge` y `GradientBoostingRegressor` con variables de rezago y estacionalidad semanal) usando **MAE** y **RMSE**. Rechaza generar predicciones cuando no hay historial mínimo (`MIN_DAYS_FOR_ML_FORECAST`), distingue estimaciones de valores reales y marca explícitamente si se usaron datos sintéticos (`uses_synthetic_data`).

---

## 9. Ejecución de Pruebas

### Backend (Pytest)
```bash
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Web (Flutter)
```bash
cd mobile
flutter analyze --no-fatal-infos
flutter test
```

> `--no-fatal-infos` mantiene los warnings como errores, pero permite los avisos de deprecación que reportan versiones recientes del SDK. Es el mismo comando que usa el CI.

---

## 10. Integración Continua

El workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) se ejecuta en cada push y pull request a `main`:

- **Backend**: instala `backend/requirements-dev.txt`, ejecuta `pytest -q` y valida las migraciones Alembic (`upgrade head` + `downgrade base` sobre SQLite).
- **Postgres**: levanta PostgreSQL 16, valida `upgrade head` / `downgrade base` / `upgrade head`, siembra la cuenta demo y prueba login, rotación de refresh tokens, detección de reutilización y logout contra la base real.
- **Docker**: construye y levanta el stack de `docker-compose.yml` (PostgreSQL 16 + Redis 7 + API con `start.sh`), espera `/health`, siembra la demo y repite el smoke de auth dentro de los contenedores.
- **Mobile Web**: valida la sintaxis de `scripts/vercel-build-web.sh`, ejecuta `flutter pub get`, `flutter analyze --no-fatal-infos`, `flutter test` y compila la app web con las mismas flags del despliegue (`--web-content-hash`, `--no-wasm-dry-run` y `API_BASE_URL` de ejemplo).

---

## 11. Despliegue en Producción (Vercel + Render/Railway)

Arquitectura recomendada: frontend Flutter Web estático en **Vercel**, backend Docker FastAPI en **Render o Railway**, PostgreSQL y Redis gestionados, y correo por **Resend** (HTTPS) o SMTP.

### 11.1 Backend en Render o Railway

El contenedor usa `backend/Dockerfile` y `backend/start.sh`: aplica `alembic upgrade head` (se puede desactivar con `RUN_MIGRATIONS=false`), escucha en `$PORT` y usa `WEB_CONCURRENCY` workers (por defecto `1`).

- **Render**: crea un **Web Service** desde el repositorio, con Root Directory `backend`, Runtime **Docker** y Health Check Path `/health`. Añade Render Postgres y Render Key Value, y copia sus URLs internas.
- **Railway**: crea el servicio desde el repositorio usando el Dockerfile `backend/Dockerfile` (o Root Directory `backend`), añade PostgreSQL + Redis y configura el Healthcheck en `/health`.

Variables principales del backend:

| Variable | Valor en producción |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `JWT_SECRET_KEY` | Secreto aleatorio de 32+ caracteres |
| `DATABASE_URL` | URL del PostgreSQL gestionado (`postgresql://...` o `postgresql+psycopg://...`) |
| `REDIS_URL` | URL del Redis gestionado (`redis://...` o `rediss://...`) |
| `CORS_ORIGINS` | Origen exacto de Vercel, ej. `https://inventario-ia.vercel.app` (separar varios con coma) |
| `TRUST_PROXY_HEADERS` | `true` (Render/Railway están detrás de un proxy) |
| `GEMINI_API_KEY` | Clave real de Google Gemini |
| `EMAIL_FROM_EMAIL` | Remitente verificado, ej. `no-reply@tudominio.com` |
| `RESEND_API_KEY` | Clave de Resend (recomendado en Render/Railway) |
| `MAX_INVOICE_IMAGE_MB` | `10` (ajústalo según el límite de tu plan) |
| `RUN_MIGRATIONS` | `true` por defecto; `false` solo si ejecutas las migraciones en un job aparte |
| `WEB_CONCURRENCY` | `1` (opcional) |

- El backend normaliza automáticamente URLs `postgres://` y `postgresql://` al driver `psycopg`; no hace falta editar el prefijo manualmente.
- **Correo**: Render bloquea los puertos SMTP 25/465/587 en servicios free (los pagos permiten 465/587) y Railway solo permite SMTP en Pro. En planes free/Hobby usa `RESEND_API_KEY` + `EMAIL_FROM_EMAIL` (HTTPS 443). Si usas SMTP, define `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` y `SMTP_FROM_EMAIL`; no uses el puerto 25. Resend tiene prioridad si ambas opciones están configuradas.
- En planes gratuitos de Render el servicio se suspende por inactividad y la base free tiene fecha de expiración; para producción real usa planes pagos o proveedores gestionados.
- Verifica `https://<backend>/health` (`status: ok`) y prueba login y recuperación de contraseña antes de conectar el frontend.

### 11.2 Frontend en Vercel

1. Importa el repositorio en Vercel con **Root Directory en la raíz** y Framework Preset **Other**. `vercel.json` define `framework: null`, omite el install de npm, ejecuta `bash scripts/vercel-build-web.sh` y publica `mobile/build/web`.
2. En **Settings > Environment Variables** define `API_BASE_URL` para Production (y Preview si aplica) con la URL HTTPS del backend incluyendo `/api/v1`, por ejemplo `https://inventario-api.onrender.com/api/v1`. El script falla con un mensaje claro si falta, no usa HTTPS, apunta a localhost/IP privada o no termina en `/api/v1`. No agregues secretos del backend (`GEMINI_API_KEY`, `DATABASE_URL`, `JWT_SECRET_KEY`, etc.) en Vercel: solo el frontend se despliega ahí y `API_BASE_URL` es pública.
3. El script instala Flutter `3.50.1` (configurable con `FLUTTER_VERSION`), ejecuta `pub get` y compila con `--release --no-wasm-dry-run --web-content-hash --dart-define=API_BASE_URL=...`. El build usa JavaScript; Wasm no está habilitado porque dependencias legacy no lo soportan.
4. `vercel.json` sirve `index.html`, `flutter_bootstrap.js` y `flutter_service_worker.js` con revalidación, y agrega cabeceras de seguridad (`nosniff`, `Referrer-Policy` y `Permissions-Policy` con cámara permitida para el escáner).
5. Agrega el dominio personalizado en Vercel (HTTPS obligatorio para cámara y `flutter_secure_storage`) y añade ese origen exacto a `CORS_ORIGINS` del backend; vuelve a desplegar el backend tras cambiar variables.
6. Las URLs de preview de Vercel tienen dominios aleatorios y en producción CORS solo acepta orígenes exactos: si necesitas previews, agrega su origen o usa un backend de preview separado. La app usa rutas hash (`/#/login`), por lo que no requiere rewrites SPA.
7. Verifica en el dominio de producción: login/refresh, recuperación de contraseña, permisos de cámara del escáner, exportación CSV y llamadas al backend sin errores CORS.

---

## 12. Demo

- **Credenciales sintéticas**: `demo@bodegasanmartin.pe` / `Demo1234!`
- **Guion paso a paso**: [`docs/guion-demo.md`](docs/guion-demo.md)
- Si la base está vacía, pulsa **Preparar cuenta demo** en el login o ejecuta `POST /api/v1/auth/demo-seed` (solo con `APP_ENV=development` y `DEBUG=true`).

---

## 13. Licencia

Este proyecto está bajo la licencia [MIT](LICENSE).

