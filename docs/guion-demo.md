# Guion de demo — Inventario IA

Demo de la aplicación Flutter Web + backend FastAPI para el ingeniero.
Duración estimada: 5–7 minutos.

## Datos de acceso

| Campo | Valor |
|---|---|
| Correo | `demo@bodegasanmartin.pe` |
| Contraseña | `Demo1234!` |
| Negocio | Bodega San Martín (Datos Demo Sintéticos) |
| Usuario | Carlos Mendoza (Demo) |
| Moneda | `S/` |

## Arranque del entorno

1. **Backend (puerto 8000)**, desde `backend/`:
   ```bat
   .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000
   ```
2. **Frontend web (puerto 8080)**, desde `mobile/build/web/`:
   ```bat
   python -m http.server 8080
   ```
3. Abrir: <http://localhost:8080/#/home>

> Si se modificó el código Flutter, recompilar antes con `flutter build web` (desde `mobile/`).
> Si no se ven los cambios, recargar con `Ctrl+Shift+R` (limpia service worker).

## Datos de referencia

KPIs del dashboard:

- 6 productos activos.
- Inventario: `S/ 486.70` a costo / `S/ 624.90` a venta.
- Semana: 3 ventas por `S/ 410.20`.
- Alertas: 1 producto agotado y 1 con stock bajo.

| Producto | Stock | Precio | Mínimo |
|---|---|---|---|
| Arroz Costeño Extra 1kg | 28 | S/ 5.20 | 10 |
| Inca Kola 1.5L | 0 | S/ 6.80 | 8 |
| Leche Gloria Azul 400g | 8 | S/ 4.30 | 12 |
| Aceite Primor Clásico 1L | 15 | S/ 10.50 | 6 |
| Azúcar Rubia Cartavio 1kg | 22 | S/ 4.60 | 8 |
| Detergente Bolívar 800g | 19 | S/ 9.80 | 5 |

## Guion paso a paso

### 1. Login (`/#/login`)

- Pulsar *“Preparar cuenta demo (datos sintéticos)”*: siembra los datos y rellena las credenciales.
- Pulsar **Ingresar**.

Mensaje clave: los datos son sintéticos y están marcados como tales (`is_synthetic`).

### 2. Inicio (Dashboard)

- Mostrar KPIs: productos, valor de inventario a costo/venta, ventas del día/semana.
- Señalar el banner de datos demo y las notificaciones (producto agotado).

Mensaje clave: la información está aislada por negocio (multi-tenant) y en soles (`S/`).

### 3. Inventario

- Abrir el catálogo y un producto, por ejemplo *Leche Gloria Azul 400g* (stock 8, mínimo 12).
- Mencionar alta/edición de productos y escaneo de código de barras.

### 4. Registrar una venta

- Ir a **Ventas → Nueva venta**.
- Tocar *“Arroz Costeño Extra 1kg”* (stock 28, `S/ 5.20`) y subir la cantidad a 2.
- Método de pago: **Yape / Plin**.
- Pulsar **Confirmar venta** → aparece “Venta registrada y stock actualizado”.
- Abrir la pestaña **Historial** y volver a **Inicio**: las ventas del día ahora suman `S/ 10.40`.

Mensaje clave: si no hay internet, la venta se guarda offline y se sincroniza sola.

### 5. Predicción de demanda (ML)

- Ir a **Inteligencia IA → Predicción de Demanda**.
- Mostrar *Inca Kola 1.5L* (agotada): demanda estimada 7 días, stock actual, unidades sugeridas a reponer y gráfico.
- Señalar las métricas `MAE`/`RMSE` del modelo frente al baseline y el botón **Recalcular**.

Mensaje clave: compara promedio móvil contra modelos de Scikit-learn y avisa cuando no hay historial suficiente.

### 6. Asistente virtual (Gemini)

- Ir a **Inteligencia IA → Asistente Virtual**.
- Tocar una sugerencia: *“¿Qué productos están por agotarse?”* o *“¿Cuánto vendí hoy?”*.
- Mostrar la respuesta y el subtítulo del AppBar.

Mensaje clave: consulta la base de datos real y no inventa cifras.
Sin `GEMINI_API_KEY` el subtítulo indica *“Modo consulta directa BD”*; con la clave, *“Conectado a Gemini API”*.

### 7. Escáner de facturas y reportes

- **Inteligencia IA → Lector Inteligente de Facturas**: pegar el texto de una factura o comprobante, interpretación de ítems con IA y confirmación del usuario antes de registrar la compra.
- **Inteligencia IA → Reportes**: resumen semanal (`S/ 410.20`, 3 ventas), menor rotación y exportación CSV (compartir o descargar desde el navegador).

Mensaje clave: la lectura de facturas se hace pegando el texto en la web y el escáner QR/código de barras usa ZXing (requiere internet).

### 8. Cierre

- Revisar notificaciones (producto agotado) y los ajustes del negocio.

## Limitaciones conocidas en web

- La lectura de facturas es por texto pegado en la interfaz web (sin OCR de cámara).
- Escáner QR/código de barras: carga ZXing desde `unpkg.com`, requiere internet.
- Sin `GEMINI_API_KEY`: el asistente y el parser de facturas funcionan en modo local claramente identificado.

## Solución de problemas

- **401 / sesión vacía:** pulsar *“Preparar cuenta demo”* y volver a iniciar sesión.
- **Cambios de UI no visibles:** `Ctrl+Shift+R` o desregistrar el service worker.
- **Pantalla en blanco en una ruta:** verificar que el backend (`:8000`) esté arriba.
