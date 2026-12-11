# Aeduca v8 · Demostración interactiva de resultados e ingeniería

Sitio web estático preparado para GitHub Pages (`https://eliaschampi.github.io/aeducadoc/`).

Presenta de forma clara y demostrable para Dirección el avance de **Aeduca v8** (Institución Educativa Carrión), combinando capturas reales del sistema, simuladores interactivos, métricas de código y pruebas verificadas, enlaces directos a cada módulo en `https://carrioneduca.edu.pe/` y la trazabilidad completa de las 261 entregas integradas en la rama principal.

## Estructura

- `index.html`: página principal del informe interactivo (generada desde `src/build.py`).
- `assets/styles.css`: hoja de estilos modular en capas CSS (identidad Aeduca índigo × bronce sobre porcelana, modo claro/oscuro y estilos de impresión).
- `assets/app.js`: índice adaptable, pestañas con teclado, visor de capturas con tamaño original, simulador de Control de avance, comparador técnico y filtros de entregas por mes, periodo, módulo o tipo. La lectura de las capturas, las áreas y las entregas también está disponible sin JavaScript.
- `assets/screens/`: 19 capturas reales de Aeduca v8 optimizadas en formato WebP (~1 MB total).
- `assets/carrion-logo.svg`: escudo institucional.
- `src/build.py`: generador reproducible que reúne las capturas y sus descripciones, y lee métricas reales y commits desde `~/Documents/aeduca`.
- `src/verify.cjs`: verificación automatizada en navegador (enlaces `carrioneduca.edu.pe`, carga de capturas bajo `/aeducadoc/`, interactividad, modo oscuro y responsive 320–1440 px).

## Regenerar y verificar localmente

```bash
python3 src/build.py
node src/verify.cjs
```

Para abrir el sitio localmente en el navegador:

```bash
python3 -m http.server 8080
# Abrir http://127.0.0.1:8080/
```

## Publicar en `eliaschampi.github.io/aeducadoc`

1. Crea el repositorio **`aeducadoc`** en GitHub bajo la cuenta `eliaschampi`.
2. Conecta el remoto y sube la rama `main`:

```bash
git remote add origin https://github.com/eliaschampi/aeducadoc.git
git push -u origin main
```

3. En **Settings → Pages** del repositorio `aeducadoc`, selecciona **Deploy from a branch**, rama `main` y carpeta `/ (root)`.
4. En unos segundos quedará publicado en **`https://eliaschampi.github.io/aeducadoc/`**.
