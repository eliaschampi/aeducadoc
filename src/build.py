#!/usr/bin/env python3
"""
Genera index.html de Aeduca v8 (demostración ejecutiva y trazabilidad de ingeniería)
leyendo directamente métricas, commits y estadísticas del repositorio ~/Documents/aeduca.
Cero referencias a GitHub, localhost o informes PDF internos.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from html import escape
from pathlib import Path
import re
import subprocess
from textwrap import indent
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
REPO = Path.home() / "Documents" / "aeduca"
PROD = "https://carrioneduca.edu.pe"
LIMA = ZoneInfo("America/Lima")

START = date(2026, 10, 12)
FIRST_CUT = date(2026, 11, 11)
END = date(2026, 12, 10)

MONTH_SHORT = {
    1: "ene.", 2: "feb.", 3: "mar.", 4: "abr.", 5: "may.", 6: "jun.",
    7: "jul.", 8: "ago.", 9: "set.", 10: "oct.", 11: "nov.", 12: "dic.",
}

MONTH_FULL = {
    7: "Julio", 8: "Agosto", 9: "Setiembre",
    10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}

KIND_LABELS = {
    "feat": ("Funcionalidad", "badge-brand"),
    "fix": ("Corrección", "badge-danger"),
    "refactor": ("Refactorización", "badge-info"),
    "perf": ("Rendimiento", "badge-success"),
    "style": ("Interfaz", "badge-bronze"),
    "test": ("Pruebas", "badge-success"),
    "docs": ("Documentación", "badge-neutral"),
    "chore": ("Mantenimiento", "badge-neutral"),
    "merge": ("Integración", "badge-neutral"),
    "other": ("Mejora", "badge-neutral"),
}

# Module classifier: (slug, label, prod_route, keywords)
MODULES = [
    ("avance", "Control de avance", "/course-plans",
     ["course-plan", "course_plan", "academic-progress", "academic_progress", "temario", "avance", "balota", "class-progress", "lesson"]),
    ("caja", "Caja y pagos", "/cashbox",
     ["cashbox", "cash_outflow", "payment", "income", "outflow", "caja", "receipt", "piri", "surrender", "vuelto", "baseline", "money"]),
    ("evaluaciones", "Evaluaciones", "/evaluations",
     ["evaluation", "omr", "analytics", "rendimiento", "course", "exam", "score", "ranking", "key"]),
    ("asistencia", "Asistencia", "/attendance/scan",
     ["attendance", "scan", "tardanza", "schedule", "horario", "qr-scanner", "sound"]),
    ("atenciones", "Atenciones", "/student-attentions",
     ["attention", "atencion", "constancy", "constancia", "tutoria"]),
    ("drive", "Drive", "/drive",
     ["drive", "share", "audience", "folder", "quota", "trash", "pdf preview", "files"]),
    ("mensajes", "Mensajes", "/messages",
     ["message", "inbox", "reverb", "thread", "realtime", "unread"]),
    ("alumnos", "Alumnos y matrícula", "/students",
     ["student", "enrollment", "transfer", "card", "carnet", "photo", "roster", "vacancy", "cr80", "matr"]),
    ("accesos", "Roles y personal", "/admin/roles",
     ["role", "permission", "employee", "auth", "login", "password", "session", "access", "profile"]),
    ("ciclos", "Ciclos y sedes", "/admin/cycles",
     ["cycle", "branch", "sede", "degree", "shift", "grupo"]),
    ("plataforma", "Interfaz y arquitectura", "/",
     []),
]

MODULE_META = {slug: (label, route) for slug, label, route, _ in MODULES}

# 15 verified milestones in Oct 12 - Dec 10, with engineering difficulty + live route + screenshot
MILESTONES = [
    (
        "7a1e0b4",
        "Traslados con historial intacto",
        "Cambiar de grado o sección dentro del ciclo, o trasladar a otro ciclo o sede conservando la matrícula de origen con sus asistencias, notas y pagos.",
        "Transacción atómica que cierra la matrícula previa (con fecha límite de asistencia), reserva correlativo único y valida integridad entre sedes.",
        "/students",
        "matriculados.webp",
    ),
    (
        "3fb3d37",
        "Escaneo móvil de asistencia con confirmación sonora",
        "El teléfono muestra el resultado inmediatamente bajo la cámara, confirma la lectura con sonido diferenciado y controla tardanzas del personal.",
        "Cola secuencial de lectura QR/DNI con retención de 5 s contra doble escaneo, Web Audio API por dispositivo y cálculo SQL de tardanzas.",
        "/attendance/scan",
        "asistencia-escaneo.webp",
    ),
    (
        "3a67520",
        "Atenciones grupales con constancia unificada",
        "Tutoría y Psicología registran una sola intervención para varios alumnos, asignan un rol a cada participante y emiten una constancia común.",
        "Migración reversible de datos existentes a tabla relacional con bloqueo ordenado de participantes y conteo de consultas constante (sin N+1).",
        "/student-attentions",
        "atenciones.webp",
    ),
    (
        "13eb79e",
        "PDF completo de sección en nómina y asistencia",
        "Los reportes A4 del padrón y de asistencia diaria incluyen toda la sección filtrada, no solo las filas visibles en la pantalla actual.",
        "Reutilización exacta de la consulta base con corte de hora unificado y generación binaria nativa vía motor pdf-rs sin crecer en consultas.",
        "/students",
        "matriculados.webp",
    ),
    (
        "67615d1",
        "Consulta de rendimiento 2,2× más rápida",
        "El panel de evolución y ranking por sección entrega los mismos resultados en menos de la mitad del tiempo de base de datos (46 → 21 ms).",
        "Consolidación de 4 consultas separadas en una sola sentencia PostgreSQL con GROUPING SETS sin agregar tablas ni cachés frágiles.",
        "/evaluations/analytics",
        "evaluaciones-rendimiento.webp",
    ),
    (
        "24a7618",
        "Análisis de exámenes por pregunta y por curso",
        "Evaluaciones detalla aciertos, errores y respuestas en blanco pregunta por pregunta, y compara promedios por curso en gráfico de barras.",
        "Carga perezosa bajo demanda en JSON (~1,9 KB en ~2 ms) con 2 sentencias acotadas y cancelación de respuestas obsoletas al cambiar de curso.",
        "/evaluations",
        "evaluaciones-preguntas.webp",
    ),
    (
        "48353e8",
        "Caja: un solo comprobante ante reintentos de red",
        "Si el cajero reenvía la misma operación por corte de internet o doble clic, el servidor devuelve el comprobante original sin duplicar el cobro.",
        "Clave de idempotencia única por cajero en PostgreSQL + huella normalizada del pago bajo bloqueo de fila, separando el cobro de la impresión.",
        "/cashbox",
        "caja-resumen.webp",
    ),
    (
        "719f055",
        "Cuota y árbol de carpetas de Drive protegidos",
        "Subidas y movimientos simultáneos respetan el límite de 300 MB, impiden mover una carpeta dentro de sí misma y revierten archivos si falla el guardado.",
        "Serialización de escritura por propietario (lockOwner), detección recursiva de ciclos en PostgreSQL (CYCLE) y búsqueda de destinatarios bajo demanda.",
        "/drive",
        "drive.webp",
    ),
    (
        "c729a18",
        "Accesos efectivos y permisos por rol y sede",
        "Los permisos se administran de forma centralizada por cargo, diferenciando cuenta activa de acceso efectivo y validando sedes asignadas.",
        "Unificación de matriz de dependencias de permisos (manage ⊃ view), migración sin pérdida de accesos y validación en cada petición HTTP.",
        "/admin/roles",
        "roles-permisos.webp",
    ),
    (
        "2cbc63a",
        "Control de avance curricular por sección",
        "Coordinación define un temario común por grado y compara exactamente lo planificado frente a lo dictado en cada sección y por cada docente.",
        "5 tablas + vista agregada SQL, llaves foráneas compuestas por grado/sección y restricción btree_gist que impide traslapes de horario.",
        "/course-plans",
        "control-avance-lista.webp",
    ),
    (
        "a9880e8",
        "Editor de temarios 21,6× más ágil + docente por unidad",
        "Cada unidad asigna docente responsable y el formulario responde al instante incluso con planes extensos (1.007,1 → 46,6 ms en prueba de 200 unidades).",
        "Montaje exclusivo de la unidad abierta conservando todos los borradores en estado reactivo (reducción de 17.109 a 1.787 nodos DOM).",
        "/course-plans",
        "control-avance-editor.webp",
    ),
    (
        "8185f65",
        "Protección definitiva de notas y respuestas de examen",
        "Imposible borrar una matrícula que ya registró evaluaciones o respuestas: ni desde la interfaz ni por operación directa en base de datos.",
        "Doble barrera: bloqueo pesimista previo en la acción transaccional DeleteEnrollment más llaves foráneas RESTRICT en PostgreSQL.",
        "/students",
        "ficha-alumno.webp",
    ),
    (
        "ca15bee",
        "Exportaciones nativas en Excel (.xlsx) para Caja y Avance",
        "Ingresos, Salidas y Control de avance descargan libros Excel reales con filtros aplicados, totales exactos y doble hoja (Resumen y Temas).",
        "Constructor reutilizable SpreadsheetXlsx que comparte la misma consulta y zona horaria de Perú (America/Lima) que la pantalla.",
        "/cashbox/incomes",
        "caja-ingresos.webp",
    ),
    (
        "b1b5c60",
        "Materiales compartidos por sección o sede en Drive",
        "El personal autorizado comparte carpetas completas en solo lectura con toda una sección o sede; los alumnos acceden según su matrícula vigente.",
        "Resolución jerárquica de permisos heredados sobre el grafo de carpetas con revocación instantánea y descarga autorizada sin enlaces públicos.",
        "/drive",
        "drive-compartir.webp",
    ),
    (
        "e6a1597",
        "Carnet vertical unificado para alumnos y personal",
        "Estudiantes y colaboradores comparten un diseño vertical moderno con foto optimizada y código QR, con permiso específico para fotógrafos/emisión.",
        "Recorte cuadrado en navegador a JPEG 640×640 incrustable sin recodificación en pdf-rs, caché inmutable por versión y permiso acotado.",
        "/students/search",
        "ficha-alumno.webp",
    ),
]


@dataclass(frozen=True)
class Capture:
    label: str
    file: str
    title: str
    caption: str
    route: str
    size: tuple[int, int] = (1600, 1012)

    @property
    def src(self) -> str:
        return f"./assets/screens/{self.file}.webp"


OVERVIEW_CAPTURES = (
    Capture(
        "Control de avance", "control-avance-lista", "Control de avance · Listado por sección",
        "Compara en una sola pantalla el porcentaje real de los 8 cursos de una sección, temas concluidos, docentes asignados, última clase dictada y exportación a Excel.",
        "/course-plans",
    ),
    Capture(
        "Rendimiento", "evaluaciones-rendimiento", "Rendimiento académico · Evolución de la sección",
        "Serie histórica de evaluaciones mensuales con promedio general, distribución por bandas y ranking, calculada en una sola sentencia SQL (46 → 21 ms).",
        "/evaluations/analytics",
    ),
    Capture(
        "Caja", "caja-reporte", "Caja · Reporte mensual y conciliación diaria",
        "Saldo inicial, ingresos, salidas netas descontando vueltos y saldo final continuo, con acceso inmediato a los comprobantes de cada día.",
        "/cashbox/report",
    ),
    Capture(
        "Drive", "drive-compartir", "Drive institucional · Compartir por sección o sede",
        "Carpetas en modo solo lectura compartidas directamente con toda una sección o sede, sin enlaces públicos inseguros y con control de cuota.",
        "/drive",
    ),
    Capture(
        "Asistencia", "asistencia-escaneo", "Asistencia · Escaneo rápido con cámara y sonido",
        "Registro continuo desde celular o lector de código con confirmación sonora diferenciada, búsqueda rápida para carnet olvidado y bloqueo de duplicados.",
        "/attendance/scan",
    ),
    Capture(
        "Inicio", "inicio", "Inicio · Panel general de sede",
        "Accesos según permiso efectivo, gráfica de matrículas por ciclo y listado de alumnos recién registrados en la sede activa.",
        "/",
    ),
)

PROGRESS_CAPTURES = (
    Capture(
        "Detalle del curso", "control-avance-detalle", "Control de avance · Detalle de Álgebra (1.º A)",
        "Muestra el 75 % de avance real (3 de 4 temas concluidos, 5 h de 8 h), el docente asignado por unidad y la diferencia en horas por cada tema.",
        "/course-plans",
    ),
    Capture(
        "Listado de sección", "control-avance-lista", "Control de avance · Listado general de la sección",
        "Resumen comparativo de los 8 cursos de 1.º A con barras de progreso, cantidad de docentes asignados, última clase y exportación Excel.",
        "/course-plans",
    ),
    Capture(
        "Editor de temario", "control-avance-editor", "Control de avance · Editor compacto de temario",
        "Asigna secciones, docente por unidad, horas en múltiplos de media hora y orden de temas. Bloquea automáticamente secciones o temas que ya tienen clases registradas.",
        "/course-plans",
    ),
)

EVALUATION_CAPTURES = (
    Capture(
        "Evolución de sección", "evaluaciones-rendimiento", "Rendimiento · Evolución del promedio por sección",
        "8 evaluaciones mensuales graficadas en una sola consulta SQL (21 ms), con filtros de curso, distribución y ranking.",
        "/evaluations/analytics",
    ),
    Capture(
        "Análisis por pregunta", "evaluaciones-preguntas", "Evaluaciones · Análisis por pregunta",
        "Aciertos, errores, blancos y porcentaje de acierto por cada pregunta del examen.",
        "/evaluations",
    ),
    Capture(
        "Promedio por curso", "evaluaciones-promedio", "Evaluaciones · Promedio por curso",
        "Comparativa visual del promedio obtenido en cada curso evaluado.",
        "/evaluations",
    ),
)

CASHBOX_CAPTURES = (
    Capture(
        "Resumen diario", "caja-resumen", "Caja · Posición diaria continua",
        "Saldo inicial, ingresos, salidas y saldo final exacto, con accesos directos a Nuevo ingreso, Nuevo gasto, Rendir y Buscar pago.",
        "/cashbox",
    ),
    Capture(
        "Comprobantes (Excel)", "caja-ingresos", "Caja · Comprobantes de ingresos",
        "Historial filtrado de comprobantes con detalle, reimpresión y descarga en Excel.",
        "/cashbox/incomes",
    ),
    Capture(
        "Reporte mensual", "caja-reporte", "Caja · Reporte mensual",
        "Consolidado mensual por día con accesos directos a ingresos y salidas.",
        "/cashbox/report",
    ),
)

ATTENDANCE_CAPTURES = (
    Capture(
        "Escritorio", "asistencia-escaneo", "Asistencia · Escaneo en escritorio",
        "Escaneo QR/DNI con activación de sonido, buscador de carnet olvidado y panel de las últimas 8 lecturas.",
        "/attendance/scan",
    ),
    Capture(
        "Móvil", "asistencia-escaneo-mobile", "Asistencia · Vista móvil para puerta",
        "Diseño vertical compacto (390 px) optimizado para el auxiliar con una sola mano.",
        "/attendance/scan", (585, 1266),
    ),
)

ENROLLMENT_CAPTURES = (
    Capture(
        "Matriculados", "matriculados", "Secretaría · Nómina de matriculados por sección",
        "Listado por ciclo, grado y sección con código correlativo reservado atómicamente y exportación PDF de la sección completa.",
        "/students",
    ),
    Capture(
        "Perfil del alumno", "ficha-alumno", "Alumnos · Perfil integral del estudiante",
        "Reúne matrícula actual, turnos, acceso al portal estudiantil, contactos y recorte de foto para carnet.",
        "/students/search",
    ),
    Capture(
        "Ciclos académicos", "ciclos", "Administración · Ciclos académicos",
        "Ciclos de la sede con avance del calendario escolar, grados, secciones y turnos.",
        "/admin/cycles",
    ),
)

ATTENTION_CAPTURE = Capture(
    "Atenciones", "atenciones", "Tutoría y Psicología · Registro mensual de atenciones",
    "Listado mensual por sede con vista rápida de detalle, descarga de constancia PDF y edición controlada.",
    "/student-attentions",
)

DRIVE_CAPTURES = (
    Capture(
        "Compartir por sede", "drive-compartir", "Drive · Compartir carpeta con sección o sede",
        "Acceso autenticado de solo lectura por personas, sección académica o sede completa, revocable con un clic. Los permisos de solo lectura se heredan en la carpeta.",
        "/drive",
    ),
    Capture(
        "Mi unidad", "drive", "Drive · Mi unidad",
        "Espacio privado con carpetas, papelera, compartidos y cuota protegida de 300 MB.",
        "/drive",
    ),
    Capture(
        "Roles y permisos", "roles-permisos", "Administración · Roles y permisos",
        "Catálogo centralizado de roles con conteo de permisos y usuarios asignados.",
        "/admin/roles",
    ),
)

ZOOM_ICON = """<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3M11 8v6M8 11h6"/></svg>"""


def build_capture(capture: Capture, *, link_label: str = "Abrir ↗") -> str:
    width, height = capture.size
    title = escape(capture.title)
    frame_class = "browser-frame phone-frame" if height > width else "browser-frame"
    return f"""<figure class="{frame_class}">
  <div class="browser-chrome">
    <span class="browser-url">carrioneduca.edu.pe<wbr>{escape(capture.route)}</span>
    <a class="btn btn-sm btn-soft" href="{PROD}{escape(capture.route)}" target="_blank" rel="noopener noreferrer">{escape(link_label)}</a>
  </div>
  <button type="button" class="screen-trigger" data-open-lightbox data-gallery-item disabled aria-label="Ampliar: {title}">
    <img src="{capture.src}" alt="{title}" width="{width}" height="{height}" loading="lazy">
    <span class="screen-zoom-hint" aria-hidden="true">{ZOOM_ICON} Ampliar captura</span>
  </button>
  <figcaption class="showcase-caption">
    <strong>{title}</strong>
    <p>{escape(capture.caption)}</p>
  </figcaption>
</figure>"""


def build_capture_gallery(
    name: str,
    label: str,
    captures: tuple[Capture, ...],
    *,
    thumbnails: bool = False,
    link_label: str = "Abrir ↗",
) -> str:
    row_class, tab_class = ("thumb-strip", "thumb-btn") if thumbnails else ("tab-row", "tab-btn")
    tabs = []
    panels = []

    for number, capture in enumerate(captures, start=1):
        tab_id = f"tab-captura-{name}-{number}"
        panel_id = f"captura-{name}-{number}"
        selected = "true" if number == 1 else "false"
        tab_label = escape(capture.label)
        if thumbnails:
            tab_label = f'<img src="{capture.src}" alt="" width="320" height="202" loading="lazy"><span>{tab_label}</span>'

        tabs.append(
            f'    <button class="{tab_class}" type="button" role="tab" id="{tab_id}" '
            f'aria-controls="{panel_id}" aria-selected="{selected}">{tab_label}</button>'
        )
        frame = indent(build_capture(capture, link_label=link_label), "      ")
        panels.append(f"""    <div id="{panel_id}" role="tabpanel" aria-labelledby="{tab_id}">
{frame}
    </div>""")

    tabs_html = "\n".join(tabs)
    panels_html = "\n".join(panels)
    return f"""<div class="capture-gallery" data-tab-group>
  <div class="{row_class}" role="tablist" aria-label="{escape(label)}" hidden>
{tabs_html}
  </div>
  <div class="capture-panels">
{panels_html}
  </div>
</div>"""


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def fmt_date_short(d: date) -> str:
    return f"{d.day} {MONTH_SHORT[d.month]}"


def fmt_date_numeric(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def classify_kind(subject: str) -> str:
    s = subject.strip()
    if s.lower().startswith("merge "):
        return "merge"
    m = re.match(r"^([a-z]+)(?:\([^)]+\))?!?:", s)
    if m and m.group(1) in KIND_LABELS:
        return m.group(1)
    low = s.lower()
    if low.startswith(("fix", "correct")):
        return "fix"
    if low.startswith(("feat", "add ")):
        return "feat"
    if low.startswith(("refactor", "simplify")):
        return "refactor"
    if low.startswith("docs"):
        return "docs"
    return "other"


SCOPE_TO_MODULE = {
    "course-plans": "avance",
    "academic-progress": "avance",
    "cashbox": "caja",
    "payments": "caja",
    "exports": "caja",
    "evaluations": "evaluaciones",
    "courses": "evaluaciones",
    "attendance": "asistencia",
    "employee-attendance": "asistencia",
    "attentions": "atenciones",
    "drive": "drive",
    "messages": "mensajes",
    "students": "alumnos",
    "enrollments": "alumnos",
    "cards": "alumnos",
    "photos": "alumnos",
    "reports": "alumnos",
    "auth": "accesos",
    "roles": "accesos",
    "employees": "accesos",
    "users": "accesos",
    "cycles": "ciclos",
    "branches": "ciclos",
    "ui": "plataforma",
    "theme": "plataforma",
    "docs": "plataforma",
    "plan": "plataforma",
    "test": "plataforma",
    "tests": "plataforma",
    "setup": "plataforma",
    "chore": "plataforma",
}


def classify_module(subject: str, files: list[str]) -> str:
    m = re.match(r"^[a-z]+\(([^)]+)\)!?:", subject.strip().lower())
    if m:
        scope = m.group(1).strip()
        if scope in SCOPE_TO_MODULE:
            return SCOPE_TO_MODULE[scope]
    subj_low = subject.lower()
    for slug, _label, _route, keywords in MODULES:
        if any(kw in subj_low for kw in keywords):
            return slug
    files_low = " ".join(files).lower()
    for slug, _label, _route, keywords in MODULES:
        if any(kw in files_low for kw in keywords):
            return slug
    return "plataforma"


def get_codebase_metrics() -> dict:
    php_files = list((REPO / "app").rglob("*.php"))
    fe_files = [p for p in (REPO / "resources" / "js").rglob("*") if p.suffix in (".svelte", ".ts", ".js", ".css")]
    db_files = list((REPO / "database").rglob("*.php"))
    test_files = list((REPO / "tests").rglob("*.php"))

    def count_lines(paths: list[Path]) -> int:
        return sum(len(p.read_text(errors="ignore").splitlines()) for p in paths)

    php_loc = count_lines(php_files)
    fe_loc = count_lines(fe_files)
    db_loc = count_lines(db_files)
    test_loc = count_lines(test_files)
    total_loc = php_loc + fe_loc + db_loc + test_loc
    total_files = len(php_files) + len(fe_files) + len(db_files) + len(test_files)

    actions_count = len(list((REPO / "app" / "Actions").rglob("*.php")))
    models_count = len(list((REPO / "app" / "Models").rglob("*.php")))
    controllers_count = len(list((REPO / "app" / "Http" / "Controllers").rglob("*.php")))

    return {
        "php_files": len(php_files), "php_loc": php_loc,
        "fe_files": len(fe_files), "fe_loc": fe_loc,
        "db_files": len(db_files), "db_loc": db_loc,
        "test_files": len(test_files), "test_loc": test_loc,
        "total_files": total_files, "total_loc": total_loc,
        "actions": actions_count, "models": models_count, "controllers": controllers_count,
    }


def read_git_commits() -> tuple[list[dict], dict]:
    raw = subprocess.check_output(
        ["git", "-C", str(REPO), "log", "main", "--numstat", "--format=COMMIT\x1f%H\x1f%at\x1f%P\x1f%s"],
        text=True,
    )
    commits = []
    cur = None

    for line in raw.splitlines():
        if line.startswith("COMMIT\x1f"):
            if cur is not None:
                commits.append(cur)
            _, sha, ts, parents, subject = line.split("\x1f", 4)
            dt = datetime.fromtimestamp(int(ts), LIMA).date()
            cur = {
                "sha": sha,
                "short": sha[:7],
                "date": dt,
                "is_merge": len(parents.split()) > 1,
                "subject": subject.strip(),
                "files": [],
                "ins": 0,
                "dels": 0,
            }
        elif cur is not None and "\t" in line:
            parts = line.split("\t")
            if len(parts) == 3:
                cur["files"].append(parts[2])
                if parts[0].isdigit():
                    cur["ins"] += int(parts[0])
                if parts[1].isdigit():
                    cur["dels"] += int(parts[1])

    if cur is not None:
        commits.append(cur)

    # Enrich commits
    monthly = Counter()
    period_ins = period_dels = 0
    period_files = set()
    period_count = 0
    first_cut_count = 0
    second_cut_count = 0

    for c in commits:
        d = c["date"]
        monthly[(d.year, d.month)] += 1
        in_period = START <= d <= END
        c["in_period"] = in_period
        c["kind"] = classify_kind(c["subject"])
        c["module"] = classify_module(c["subject"], c["files"])
        if in_period:
            period_count += 1
            if d <= FIRST_CUT:
                first_cut_count += 1
            else:
                second_cut_count += 1
            if not c["is_merge"]:
                period_ins += c["ins"]
                period_dels += c["dels"]
                period_files.update(c["files"])

    summary = {
        "total_main": len(commits),
        "period_count": period_count,
        "first_cut_count": first_cut_count,
        "second_cut_count": second_cut_count,
        "period_ins": period_ins,
        "period_dels": period_dels,
        "period_unique_files": len(period_files),
        "monthly": monthly,
        "by_short": {c["short"]: c for c in commits},
    }
    return commits, summary


def build_milestone_chart(by_short: dict) -> tuple[str, str]:
    total_days = (END - START).days
    max_y = len(MILESTONES)

    resolved = []
    for idx, item in enumerate(MILESTONES, start=1):
        short, title, value, difficulty, route, screen = item
        c = by_short[short]
        d = c["date"]
        x_days = (d - START).days
        resolved.append({
            "idx": idx,
            "short": short,
            "date": d,
            "x_days": x_days,
            "title": title,
            "value": value,
            "difficulty": difficulty,
            "route": route,
            "screen": screen,
            "files_n": len(c["files"]),
            "ins": c["ins"],
            "dels": c["dels"],
        })

    # Step path in viewBox 0..total_days x 0..max_y (y inverted)
    by_day = Counter(m["x_days"] for m in resolved)
    pts = [f"M0 {max_y}"]
    cum = 0
    for day in sorted(by_day):
        pts.append(f"H{day}")
        cum += by_day[day]
        pts.append(f"V{max_y - cum}")
    pts.append(f"H{total_days}")
    line_d = " ".join(pts)
    area_d = f"{line_d} V{max_y} H0 Z"

    cut_x = (FIRST_CUT - START).days
    cut_pct = cut_x / total_days * 100
    cut_count = sum(1 for m in resolved if m["date"] <= FIRST_CUT)
    cut_y_pct = (1 - cut_count / max_y) * 100

    grid_d = f"M{cut_x} 0V{max_y} M0 {max_y}H{total_days} M0 {max_y*2/3:.2f}H{total_days} M0 {max_y/3:.2f}H{total_days} M0 0H{total_days}"

    chart_html = f"""      <div class="milestone-plot" role="group" aria-label="Evolución de hitos acumulados: 0 el 12 de octubre, {cut_count} el 11 de noviembre, {max_y} el 10 de diciembre.">
        <svg viewBox="0 0 {total_days} {max_y}" preserveAspectRatio="none" focusable="false" aria-hidden="true">
          <path class="milestone-area" d="{area_d}"/>
          <path class="milestone-gridlines" d="{grid_d}"/>
          <path class="milestone-line" d="{line_d}"/>
        </svg>
        <span class="milestone-scale" aria-hidden="true" style="--plot-y:100%">0</span>
        <span class="milestone-scale" aria-hidden="true" style="--plot-y:66.667%">5</span>
        <span class="milestone-scale" aria-hidden="true" style="--plot-y:33.333%">10</span>
        <span class="milestone-scale" aria-hidden="true" style="--plot-y:0%">15</span>
        <time class="milestone-date" aria-hidden="true" datetime="2026-10-12" data-align="start" style="--plot-x:0%">12 oct.</time>
        <time class="milestone-date" aria-hidden="true" datetime="2026-11-11" data-align="center" style="--plot-x:{cut_pct:.3f}%">11 nov.</time>
        <span class="milestone-point" style="--plot-x:{cut_pct:.3f}%;--plot-y:{cut_y_pct:.3f}%">
          <a href="#hito-{cut_count}" aria-label="11 de noviembre: {cut_count} hitos acumulados. Abrir detalle del hito {cut_count}.">{cut_count}</a>
        </span>
        <time class="milestone-date" aria-hidden="true" datetime="2026-12-10" data-align="end" style="--plot-x:100%">10 dic.</time>
        <span class="milestone-point" style="--plot-x:100%;--plot-y:0%">
          <a href="#hito-{max_y}" aria-label="10 de diciembre: {max_y} hitos acumulados. Abrir detalle del hito {max_y}.">{max_y}</a>
        </span>
      </div>"""

    rows = []
    for m in resolved:
        url = f"{PROD}{m['route']}"
        rows.append(f"""
          <article class="milestone-row" id="hito-{m['idx']}" tabindex="-1">
            <div class="milestone-row-date">
              <time datetime="{m['date'].isoformat()}">{fmt_date_short(m['date'])}</time>
            </div>
            <div class="milestone-row-body">
              <h3>{m['idx']:02d}. {escape(m['title'])}</h3>
              <p>{escape(m['value'])}</p>
              <p class="milestone-difficulty"><strong>Complejidad resuelta:</strong> {escape(m['difficulty'])}</p>
            </div>
            <div class="milestone-row-meta">
              <span class="badge badge-neutral" title="Alcance del cambio de referencia">{m['files_n']} archivos · +{fmt_int(m['ins'])}/−{fmt_int(m['dels'])}</span>
              <div class="milestone-row-actions">
                <button type="button" class="btn btn-sm btn-soft" data-open-lightbox data-src="./assets/screens/{m['screen']}" data-title="{escape(m['title'])}" data-caption="{escape(m['value'])}" data-url="{url}" hidden>Ver captura</button>
                <a class="btn btn-sm" href="{url}" target="_blank" rel="noopener noreferrer">Abrir ruta ↗</a>
              </div>
            </div>
          </article>
        """)

    return chart_html, "\n".join(rows)


def build_cadence_chart(monthly: Counter) -> str:
    max_val = max(monthly[END.year, month] for month in MONTH_FULL) or 1
    cols = []
    for month, label in MONTH_FULL.items():
        count = monthly[END.year, month]
        height = round(count / max_val * 100)
        is_period = month >= START.month
        tag = "Periodo actual" if is_period else "Base v8"
        cols.append(f"""
          <button class="cadence-col" type="button" data-commit-month="{END.year}-{month:02d}"
            aria-pressed="false" aria-label="{label}: {count} entregas. {tag}." disabled>
            <span class="cadence-count">{count}</span>
            <span class="cadence-bar-wrap" aria-hidden="true">
              <span class="cadence-bar{' is-period' if is_period else ''}" style="height:{height}%"></span>
            </span>
            <span class="cadence-month">{label}</span>
            <span class="cadence-tag">{tag}</span>
          </button>
        """)
    return "\n".join(cols)


def build_commit_items(commits: list[dict]) -> str:
    items = []
    for c in commits:
        mod_label, mod_route = MODULE_META[c["module"]]
        kind_label, kind_cls = KIND_LABELS[c["kind"]]
        scope_attr = "main periodo" if c["in_period"] else "main"
        url = f"{PROD}{mod_route}"
        files_n = len(c["files"])
        diff_parts = [f"<code>{c['short']}</code>"]
        if files_n > 0:
            diff_parts.append(f"{files_n} {'archivo' if files_n == 1 else 'archivos'}")
        if c["ins"] or c["dels"]:
            diff_parts.append(f"+{fmt_int(c['ins'])} / −{fmt_int(c['dels'])} líneas")
        diff_html = " · ".join(diff_parts)

        search_extra = f"{mod_label} {kind_label} {mod_route}"
        items.append(
            f'<li class="commit-item" tabindex="-1" data-scope="{scope_attr}" data-module="{c["module"]}" '
            f'data-kind="{c["kind"]}" data-sha="{c["sha"]}" data-search="{escape(search_extra)}">'
            f'<time class="commit-date" datetime="{c["date"].isoformat()}">{fmt_date_numeric(c["date"])}</time>'
            f'<div class="commit-tags">'
            f'<span class="badge badge-neutral">{escape(mod_label)}</span>'
            f'<span class="badge {kind_cls}">{escape(kind_label)}</span>'
            f'</div>'
            f'<div class="commit-main">'
            f'<span class="commit-subject">{escape(c["subject"])}</span>'
            f'<span class="commit-diff">{diff_html}</span>'
            f'</div>'
            f'<a class="commit-route" href="{url}" target="_blank" rel="noopener noreferrer" '
            f'aria-label="Abrir demostración de {escape(mod_label)} en carrioneduca.edu.pe{mod_route}">'
            f'Demo {escape(mod_route)} ↗</a>'
            f'</li>'
        )
    return "\n".join(items)


def build_route_directory() -> str:
    routes = [
        ("Inicio y resumen", "/", "Accesos rápidos, matrículas por ciclo y actividad reciente"),
        ("Control de avance", "/course-plans", "Planes compartidos por grado, clases dictadas y exportación Excel"),
        ("Evaluaciones", "/evaluations", "Exámenes semanales, claves A–E, lectura OMR y análisis por pregunta"),
        ("Rendimiento académico", "/evaluations/analytics", "Evolución, promedio por curso, distribución y ranking por sección"),
        ("Catálogo de cursos", "/courses", "Catálogo institucional compartido por evaluaciones y temarios"),
        ("Caja · Resumen diario", "/cashbox", "Posición continua del cajero con saldo inicial, ingresos y salidas"),
        ("Caja · Ingresos", "/cashbox/incomes", "Comprobantes vigentes, idempotencia de cobro y Excel nativo"),
        ("Caja · Salidas", "/cashbox/outflows", "Gastos detallados, rendiciones, vueltos y exportación Excel"),
        ("Caja · Reporte mensual", "/cashbox/report", "Conciliación mensual día por día con desglose inmediato"),
        ("Escaneo de asistencia", "/attendance/scan", "Cámara QR/DNI para móvil con sonido y cola anti-duplicado"),
        ("Asistencia estudiantil", "/attendance", "Lista diaria por turno, estados derivados y PDF completo"),
        ("Control horario personal", "/employee-attendance", "Horarios semanales, registro diario y minutos de tardanza"),
        ("Directorio institucional", "/students/search", "Búsqueda instantánea por DNI, código de matrícula o nombre"),
        ("Matriculados por sección", "/students", "Nómina activa, traslados con historial y PDF de sección"),
        ("Atenciones estudiantiles", "/student-attentions", "Intervenciones individuales o grupales con constancia PDF"),
        ("Drive institucional", "/drive", "Carpetas con cuota protegida y compartición por sección o sede"),
        ("Mensajes", "/messages", "Bandeja 1:1 en tiempo real entre personal y cuentas estudiantiles"),
        ("Ciclos académicos", "/admin/cycles", "Gestión transaccional de ciclos, grados, secciones y turnos"),
        ("Usuarios y personal", "/admin/employees", "Cuentas, sedes autorizadas, horarios y emisión de carnet"),
        ("Roles y permisos", "/admin/roles", "Permisos centralizados por cargo con auditoría de usuarios"),
        ("Sedes", "/branches", "Catálogo de sedes y selector activo de trabajo"),
    ]
    cards = []
    for title, route, desc in routes:
        url = f"{PROD}{route}"
        cards.append(f"""
          <a class="route-card" href="{url}" target="_blank" rel="noopener noreferrer">
            <strong>{escape(title)}</strong>
            <span>carrioneduca.edu.pe{escape(route)} ↗</span>
            <small>{escape(desc)}</small>
          </a>
        """)
    return "\n".join(cards)


def generate() -> str:
    metrics = get_codebase_metrics()
    commits, summary = read_git_commits()
    chart_html, milestone_rows_html = build_milestone_chart(summary["by_short"])
    cadence_html = build_cadence_chart(summary["monthly"])
    commit_items_html = build_commit_items(commits)
    route_dir_html = build_route_directory()

    php_pct = metrics["php_loc"] / metrics["total_loc"] * 100
    fe_pct = metrics["fe_loc"] / metrics["total_loc"] * 100
    test_pct = metrics["test_loc"] / metrics["total_loc"] * 100
    db_pct = metrics["db_loc"] / metrics["total_loc"] * 100

    module_options = ['<option value="todo">Todos los módulos</option>']
    for slug, label, _route, _kw in MODULES:
        cnt = sum(1 for c in commits if c["module"] == slug)
        if cnt:
            module_options.append(f'<option value="{slug}" data-label="{escape(label)}">{escape(label)} · {cnt}</option>')

    kind_options = ['<option value="todo">Todos los tipos</option>']
    for k, (label, _cls) in KIND_LABELS.items():
        cnt = sum(1 for c in commits if c["kind"] == k)
        if cnt:
            kind_options.append(f'<option value="{k}" data-label="{escape(label)}">{escape(label)} · {cnt}</option>')

    month_options = [
        f'<option value="{END.year}-{month:02d}">{label} de {END.year} · {summary["monthly"][END.year, month]}</option>'
        for month, label in MONTH_FULL.items()
    ]

    html = f"""<!doctype html>
<html lang="es-PE">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="author" content="Elias Champi Hancco">
  <meta name="description" content="Demostración ejecutiva y técnica de Aeduca v8 para Dirección: resultados verificados, capturas reales del sistema y trazabilidad completa de ingeniería (12 oct. – 10 dic. 2026).">
  <title>Aeduca v8 · Demostración de resultados e ingeniería | Carrión</title>
  <link rel="icon" type="image/svg+xml" href="./assets/carrion-logo.svg">
  <link rel="stylesheet" href="./assets/styles.css">
</head>
<body>
  <a class="skip-link" href="#contenido">Saltar al contenido principal</a>

  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand-lockup" href="#resumen">
        <img class="brand-crest" src="./assets/carrion-logo.svg" alt="Escudo institucional Carrión" width="32" height="32">
        <span class="brand-text">
          <span class="brand-name">Aeduca <span>v8</span></span>
          <span class="brand-sub">Carrión · Demostración de avance e ingeniería</span>
        </span>
      </a>
      <div class="topbar-actions">
        <a class="btn btn-primary btn-sm topbar-live" href="{PROD}/" target="_blank" rel="noopener noreferrer" aria-label="Abrir Aeduca en vivo">
          <span class="topbar-label">Abrir Aeduca en vivo ↗</span><span class="topbar-compact">En vivo ↗</span>
        </a>
        <button id="theme-toggle" class="btn btn-sm topbar-icon" type="button" aria-label="Modo oscuro" aria-pressed="false" title="Modo oscuro" hidden>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.9 13.35A9 9 0 0 1 10.65 3.1 9 9 0 1 0 20.9 13.35Z"/></svg>
          <span class="topbar-label">Modo oscuro</span>
        </button>
        <button id="print-report" class="btn btn-sm topbar-icon" type="button" aria-label="Imprimir informe" title="Imprimir informe" hidden>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8V3h12v5M6 17H4a1 1 0 0 1-1-1v-5a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v5a1 1 0 0 1-1 1h-2M6 14h12v7H6z"/></svg>
          <span class="topbar-label">Imprimir</span>
        </button>
      </div>
    </div>
  </header>

  <div class="shell">
    <aside class="rail" aria-label="Índice y datos del informe">
      <button class="rail-toggle" id="indice-toggle" type="button" aria-controls="indice-contenido" aria-expanded="false" hidden>
        <span>Índice</span>
        <span class="rail-current"></span>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
      </button>
      <div class="rail-content" id="indice-contenido">
        <p class="rail-title">Contenido del informe</p>
        <nav aria-label="Contenido del informe">
          <ol class="rail-list">
            <li><a href="#resumen"><span class="rail-num" aria-hidden="true">01</span><span>Resumen y demostración</span></a></li>
            <li class="rail-subitem"><a href="#cronologia"><span class="rail-num" aria-hidden="true">·</span><span>Hitos acumulados ({len(MILESTONES)})</span></a></li>
            <li><a href="#avance"><span class="rail-num" aria-hidden="true">02</span><span>Control de avance</span></a></li>
            <li><a href="#operacion"><span class="rail-num" aria-hidden="true">03</span><span>Operación diaria</span></a></li>
            <li><a href="#ingenieria"><span class="rail-num" aria-hidden="true">04</span><span>Valor detrás del código</span></a></li>
            <li><a href="#validacion"><span class="rail-num" aria-hidden="true">05</span><span>Validación y cierre</span></a></li>
            <li><a href="#registro"><span class="rail-num" aria-hidden="true">06</span><span>Registro de entregas</span></a></li>
          </ol>
        </nav>
        <div class="rail-meta">
          <div>
            <strong>Sistema en producción</strong>
            <div>Dominio oficial Carrión</div>
            <a class="rail-live-link" href="{PROD}/" target="_blank" rel="noopener noreferrer">carrioneduca.edu.pe ↗</a>
          </div>
          <div>
            <strong>Periodo auditado</strong>
            <div>12 oct. – 10 dic. 2026</div>
          </div>
          <div>
            <strong>Responsable técnico</strong>
            <div>Elias Champi Hancco</div>
          </div>
        </div>
      </div>
    </aside>

    <main id="contenido" tabindex="-1">
      <!-- 01 RESUMEN Y SHOWCASE EN VIVO -->
      <section class="panel panel-hero" id="resumen" aria-labelledby="titulo-principal" tabindex="-1">
        <div class="hero-top">
          <div>
            <p class="hero-eyebrow">Institución Educativa Carrión · Plataforma Unificada</p>
            <h1 class="hero-title" id="titulo-principal"><span>Aeduca v8</span> en marcha: resultados reales e ingeniería verificable</h1>
            <p class="hero-lead">
              Aeduca v8 reúne gestión académica, evaluaciones con lectura óptica, asistencia móvil, caja continua, tutoría, mensajería y archivos institucionales en una sola plataforma.
            </p>
            <div class="hero-actions">
              <a class="btn btn-primary" href="#demostracion">Ver capturas ↓</a>
              <a class="btn" href="#cronologia">Ver los {len(MILESTONES)} hitos</a>
            </div>
          </div>
          <div class="hero-meta">
            <div>
              <strong>12 de octubre – 10 de diciembre de 2026</strong>
              Cierre técnico del periodo (2 meses)
            </div>
            <div>
              <strong>Elias Champi Hancco</strong>
              Arquitectura y desarrollo de software
            </div>
          </div>
        </div>

        <ul class="proof-strip" aria-label="Indicadores verificados del sistema">
          <li><a class="proof-cell" href="#rutas-operativas">
            <strong class="proof-value">16</strong>
            <span class="proof-label">Módulos integrados</span>
            <span class="proof-note">En una sola plataforma unificada</span>
          </a></li>
          <li><a class="proof-cell" href="#validacion">
            <strong class="proof-value">430</strong>
            <span class="proof-label">Pruebas automatizadas</span>
            <span class="proof-note">6.139 verificaciones activas</span>
          </a></li>
          <li><a class="proof-cell" href="#registro">
            <strong class="proof-value">{summary['period_count']}</strong>
            <span class="proof-label">Entregas en 2 meses</span>
            <span class="proof-note">{summary['total_main']} integradas desde julio</span>
          </a></li>
          <li><a class="proof-cell" href="#radiografia">
            <strong class="proof-value">{fmt_int(metrics['total_loc'])}</strong>
            <span class="proof-label">Líneas de código y pruebas</span>
            <span class="proof-note">En {metrics['total_files']} archivos verificados</span>
          </a></li>
        </ul>

        <h2 class="subheading" id="resultados-destacados">Tres resultados clave del periodo</h2>
        <ol class="pillar-list" aria-labelledby="resultados-destacados">
          <li>
            <h3><a href="#avance">1. Control de avance por sección</a></h3>
            <p>Un solo temario por curso y grado permite comparar el avance real de cada sección, identificar al docente de cada clase y exportar a Excel en dos hojas.</p>
            <a class="btn btn-sm" href="{PROD}/course-plans" target="_blank" rel="noopener noreferrer">Ver módulo ↗</a>
          </li>
          <li>
            <h3><a href="#ingenieria">2. Protección del historial y de Caja</a></h3>
            <p>Las matrículas con exámenes o notas quedan blindadas contra borrado en aplicación y base de datos. Reenviar el mismo cobro conserva un único comprobante.</p>
            <a class="btn btn-sm" href="{PROD}/cashbox" target="_blank" rel="noopener noreferrer">Ver Caja ↗</a>
          </li>
          <li>
            <h3><a href="#operacion">3. Operación diaria sin fricción</a></h3>
            <p>Escaneo móvil con sonido, reportes PDF de sección completa, atenciones grupales, análisis pregunta por pregunta y Drive compartido por sección o sede.</p>
            <a class="btn btn-sm" href="#operacion">Ver galería ↓</a>
          </li>
        </ol>

        <section class="showcase" id="demostracion" aria-labelledby="titulo-demo" tabindex="-1">
          <div class="subhead">
            <h2 id="titulo-demo">Capturas reales y demostraciones por módulo</h2>
            <p>Cada captura muestra Aeduca en funcionamiento. «Abrir demostración» te lleva a su ruta operativa en carrioneduca.edu.pe.</p>
          </div>
{indent(build_capture_gallery("resumen", "Vistas reales de Aeduca v8", OVERVIEW_CAPTURES, link_label="Abrir demostración ↗"), "          ")}
        </section>

        <!-- Hitos acumulados -->
        <section class="milestone-box" id="cronologia" aria-labelledby="titulo-hitos" tabindex="-1">
          <div class="milestone-head">
            <div>
              <h2 id="titulo-hitos">Hitos acumulados del periodo (12 oct. – 10 dic.)</h2>
              <p>Cada escalón representa una capacidad completa y verificada incorporada al sistema. Selecciona <strong>9</strong> o <strong>15</strong> en el gráfico para ir al detalle técnico y a la demostración de ese hito.</p>
            </div>
            <div class="milestone-kpis">
              <span>Al 11 nov.: <strong>9 hitos</strong></span>
              <span>Al 10 dic.: <strong>15 hitos</strong></span>
            </div>
          </div>

{indent(chart_html, "    ")}

          <ul class="milestone-highlights" aria-label="Hitos destacados">
            <li><a href="#hito-7"><strong>27 oct.</strong> Caja idempotente (1 comprobante por intento)</a></li>
            <li><a href="#hito-10"><strong>18 nov.</strong> Control de avance curricular</a></li>
            <li><a href="#hito-14"><strong>5 dic.</strong> Drive compartido por sección o sede</a></li>
          </ul>

          <details class="milestone-details" id="detalle-hitos">
            <summary>Consultar los {len(MILESTONES)} hitos: complejidad técnica, capturas y demostraciones</summary>
            <div class="milestone-list">
              {milestone_rows_html}
            </div>
          </details>
        </section>
      </section>

      <!-- 02 CONTROL DE AVANCE -->
      <section class="panel" id="avance" aria-labelledby="titulo-avance" tabindex="-1">
        <header class="section-head">
          <p class="kicker"><span class="kicker-num">02</span> Entrega principal del periodo</p>
          <h2 id="titulo-avance">Control de avance: un plan común, medición exacta por sección</h2>
          <p class="section-intro">
            Dirección necesitaba responder con precisión cuánto del temario se había dictado en cada sección y quién impartió cada clase. En lugar de una bitácora aislada, se construyó un módulo completo que cruza planificación curricular, registro docente y reporte gerencial en Excel.
          </p>
        </header>

        <ol class="evolution-bar" aria-label="Evolución del módulo">
          <li><strong>31 oct. · Primera exploración</strong>Bitácora inicial de clases observadas para validar el flujo real con Coordinación.</li>
          <li><strong>14–18 nov. · Rediseño completo</strong>Retiro de la bitácora simple y entrega del módulo de planificación compartida y avance por sección (+4.084 líneas en 32 archivos).</li>
          <li><strong>23 nov. – 4 dic. · Madurez operativa</strong>Docente por unidad, editor 21,6× más rápido, cierre explícito de temas, permisos por rol y Excel de dos hojas.</li>
        </ol>

        <ol class="step-cards">
          <li>
            <h3>1. Planificar una vez</h3>
            <p>Coordinación define unidades, temas, horas previstas y docente responsable. Todas las secciones del grado que llevan el curso comparten el mismo temario.</p>
          </li>
          <li>
            <h3>2. Registrar clases reales</h3>
            <p>Cada clase guarda su fecha, horario real y docente efectivo. El docente solo registra en sus unidades asignadas; Coordinación cubre sustituciones.</p>
          </li>
          <li>
            <h3>3. Comparar y exportar</h3>
            <p>El avance pondera temas concluidos por sus horas planificadas. El botón Excel descarga un libro nativo con hoja <strong>Resumen</strong> y hoja <strong>Temas</strong>.</p>
          </li>
        </ol>

        <h3 class="subheading">Tres pantallas reales del módulo</h3>
{indent(build_capture_gallery("avance", "Pantallas de Control de avance", PROGRESS_CAPTURES, link_label="Abrir en sistema ↗"), "        ")}

        <!-- Interactive Simulator -->
        <div class="sim-card" aria-labelledby="sim-titulo">
          <div class="sim-head">
            <h3 id="sim-titulo">Simula el cierre de un tema</h3>
            <p>Tema de ejemplo · 4 horas planificadas (240 min) · umbral automático al 90 % (216 min)</p>
          </div>

          <div class="sim-grid">
            <div class="sim-lane">
              <div class="sim-lane-top">
                <h4>Sección 5.º A (referencia)</h4>
                <span class="badge badge-success">Concluido · ≥ 90 %</span>
              </div>
              <div class="sim-track" aria-hidden="true">
                <span class="sim-fill is-done" style="width:90%"></span>
                <span class="sim-threshold" title="Umbral 90 %"></span>
              </div>
              <p class="sim-metrics">216 de 240 min dictados (90 % · diferencia −24 min)</p>
              <p class="sim-metrics">Alcanzó el umbral del 90 %: el sistema concluye el tema automáticamente y conserva los minutos exactos.</p>
            </div>

            <div class="sim-lane">
              <div class="sim-lane-top">
                <h4>Sección 5.º B (interactivo)</h4>
                <span class="badge badge-brand" id="sim-badge-b">En curso</span>
              </div>
              <div class="sim-track" aria-hidden="true">
                <span class="sim-fill" id="sim-fill-b" style="width:60%"></span>
                <span class="sim-threshold" title="Umbral 90 %"></span>
              </div>
              <p class="sim-metrics" id="sim-minutes-out">144 de 240 min (60 % · diferencia −96 min)</p>
              <p class="sim-metrics" id="sim-status-b" role="status">En curso · faltan 72 min para el cierre automático del 90 %</p>

              <div class="sim-controls" hidden>
                <div class="sim-presets" role="group" aria-label="Casos de ejemplo">
                  <button class="btn btn-sm" type="button" data-sim-preset="en-curso">En curso</button>
                  <button class="btn btn-sm" type="button" data-sim-preset="umbral">Al 90 %</button>
                  <button class="btn btn-sm" type="button" data-sim-preset="coordinacion">Con autorización</button>
                </div>
                <div>
                  <label class="sim-range-label" for="sim-minutes">
                    <span>Minutos dictados</span>
                    <span>Umbral: 216 min</span>
                  </label>
                  <input id="sim-minutes" type="range" min="0" max="240" step="12" value="144">
                </div>
                <label class="sim-check">
                  <input type="checkbox" id="sim-declare">
                  <span>Simular cierre autorizado por Coordinación (el docente terminó el tema en menos tiempo)</span>
                </label>
              </div>
            </div>
          </div>

          <p class="sim-foot" id="sim-course-out" role="status">
            Avance ponderado del curso en 5.º B: 50 % (1 de 2 temas concluidos · el tema actual no suma al % final hasta concluir).
          </p>
        </div>

        <div class="under-hood">
          <h3>Ingeniería que sostiene esta pantalla</h3>
          <ul class="under-hood-list">
            <li><strong>Base de datos blindada:</strong> 5 tablas + vista agregada <code>course_plan_topic_progress</code> con llaves compuestas por grado y sección.</li>
            <li><strong>Cero traslapes de aula:</strong> restricción nativa <code>btree_gist</code> en PostgreSQL impide registrar dos clases en el mismo horario en una sección.</li>
            <li><strong>Permisos en 3 niveles:</strong> lectura institucional (<code>view</code>), registro propio por unidad (<code>record</code>) y gestión total (<code>manage</code>).</li>
            <li><strong>Rendimiento constante:</strong> 1,7 – 2,5 ms de consulta en prueba local con 54.000 clases simuladas; no se degrada al sumar cursos.</li>
          </ul>
        </div>
      </section>

      <!-- 03 OPERACION DIARIA (GALERIA VIVA) -->
      <section class="panel" id="operacion" aria-labelledby="titulo-operacion" tabindex="-1">
        <header class="section-head">
          <p class="kicker"><span class="kicker-num">03</span> Operación diaria en vivo</p>
          <h2 id="titulo-operacion">Qué resuelve Aeduca v8 para cada equipo del colegio</h2>
          <p class="section-intro">
            Recorra cada área operativa con sus capturas reales y enlaces directos a <strong>carrioneduca.edu.pe</strong>. Todas las pantallas funcionan hoy sobre datos estructurados y permisos por rol.
          </p>
        </header>

        <div class="area-gallery" data-tab-group>
          <div class="area-tabs" role="tablist" aria-label="Áreas operativas de Aeduca v8" hidden>
            <button class="tab-btn" type="button" role="tab" id="tab-evaluaciones" aria-controls="panel-evaluaciones" aria-selected="true">Evaluaciones y rendimiento</button>
            <button class="tab-btn" type="button" role="tab" id="tab-caja" aria-controls="panel-caja" aria-selected="false" tabindex="-1">Caja continua</button>
            <button class="tab-btn" type="button" role="tab" id="tab-asistencia" aria-controls="panel-asistencia" aria-selected="false" tabindex="-1">Asistencia móvil</button>
            <button class="tab-btn" type="button" role="tab" id="tab-secretaria" aria-controls="panel-secretaria" aria-selected="false" tabindex="-1">Secretaría y matrícula</button>
            <button class="tab-btn" type="button" role="tab" id="tab-atenciones" aria-controls="panel-atenciones" aria-selected="false" tabindex="-1">Psicología y tutoría</button>
            <button class="tab-btn" type="button" role="tab" id="tab-drive" aria-controls="panel-drive" aria-selected="false" tabindex="-1">Drive y permisos</button>
          </div>

          <!-- Area 1: Evaluaciones -->
          <div class="area-panel" role="tabpanel" id="panel-evaluaciones" aria-labelledby="tab-evaluaciones">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Evaluaciones, lectura OMR y analítica académica</h3>
                <p>De la hoja de respuestas escaneada al diagnóstico pedagógico por pregunta y curso, sin hojas de cálculo manuales.</p>
                <ul class="area-bullets">
                  <li><strong>Análisis por pregunta:</strong> aciertos, errores, respuestas en blanco y porcentaje de logro por curso.</li>
                  <li><strong>Promedios comparativos:</strong> gráfico de barras por curso y evolución mensual de la sección.</li>
                  <li><strong>Procesamiento OMR en lote:</strong> integración con el motor nativo <code>omr-rs</code> para leer hojas escaneadas y calificar en escala vigesimal.</li>
                  <li><strong>Exportación Excel y PDF:</strong> nómina calificada en XLSX y reporte histórico por alumno en PDF.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/evaluations/analytics" target="_blank" rel="noopener noreferrer">Abrir Rendimiento ↗</a>
                  <a class="btn btn-sm" href="{PROD}/evaluations" target="_blank" rel="noopener noreferrer">Evaluaciones ↗</a>
                  <a class="btn btn-sm" href="{PROD}/courses" target="_blank" rel="noopener noreferrer">Cursos ↗</a>
                </div>
              </div>
{indent(build_capture_gallery("evaluaciones", "Capturas de Evaluaciones", EVALUATION_CAPTURES, thumbnails=True), "              ")}
            </div>
          </div>

          <!-- Area 2: Caja -->
          <div class="area-panel" role="tabpanel" id="panel-caja" aria-labelledby="tab-caja">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Caja continua, tickets térmicos y auditoría exacta</h3>
                <p>Control de efectivo por cajero a través de todas sus sedes, con aritmética decimal exacta y trazabilidad inmutable de anulaciones.</p>
                <ul class="area-bullets">
                  <li><strong>Cobro rápido y seguro:</strong> registros consecutivos sin recargar formulario, con bloqueo ante reenvíos duplicados.</li>
                  <li><strong>Salidas y vueltos conciliados:</strong> gastos detallados, rendiciones y devoluciones de vuelto reflejados en el total neto vigente.</li>
                  <li><strong>Libros Excel nativos:</strong> Ingresos y Salidas exportan los mismos filtros y totales que la vista en pantalla.</li>
                  <li><strong>Supervisión multi-sede:</strong> administración consulta cualquier cajero en modo solo lectura sin suplantar registros.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/cashbox" target="_blank" rel="noopener noreferrer">Abrir Caja ↗</a>
                  <a class="btn btn-sm" href="{PROD}/cashbox/incomes" target="_blank" rel="noopener noreferrer">Ingresos ↗</a>
                  <a class="btn btn-sm" href="{PROD}/cashbox/outflows" target="_blank" rel="noopener noreferrer">Salidas ↗</a>
                  <a class="btn btn-sm" href="{PROD}/cashbox/report" target="_blank" rel="noopener noreferrer">Reporte mensual ↗</a>
                </div>
              </div>
{indent(build_capture_gallery("caja", "Capturas de Caja", CASHBOX_CAPTURES, thumbnails=True), "              ")}
            </div>
          </div>

          <!-- Area 3: Asistencia -->
          <div class="area-panel" role="tabpanel" id="panel-asistencia" aria-labelledby="tab-asistencia">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Asistencia estudiantil y control horario del personal</h3>
                <p>Pensada para operar en puerta a velocidad de ingreso escolar, tanto desde teléfono móvil como con lector de código de barras.</p>
                <ul class="area-bullets">
                  <li><strong>Escaneo continuo con cámara y sonido:</strong> el resultado aparece justo debajo de la cámara sin obligar a desplazar la pantalla en el teléfono.</li>
                  <li><strong>Un solo escáner para alumnos y personal:</strong> identifica el DNI automáticamente y calcula minutos de tardanza según el horario vigente.</li>
                  <li><strong>Faltas derivadas sin inflar tablas:</strong> las ausencias se calculan dinámicamente al cerrar la ventana de ingreso; editar horarios futuros nunca altera marcas pasadas.</li>
                  <li><strong>PDF diario de sección completa:</strong> imprime el listado completo del turno con totales consistentes.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/attendance/scan" target="_blank" rel="noopener noreferrer">Abrir Escaneo ↗</a>
                  <a class="btn btn-sm" href="{PROD}/attendance" target="_blank" rel="noopener noreferrer">Lista diaria ↗</a>
                  <a class="btn btn-sm" href="{PROD}/employee-attendance" target="_blank" rel="noopener noreferrer">Control horario ↗</a>
                </div>
              </div>
              <div class="mobile-frame-pair">
{indent(build_capture(ATTENDANCE_CAPTURES[0]), "                ")}
{indent(build_capture(ATTENDANCE_CAPTURES[1]), "                ")}
              </div>
            </div>
          </div>

          <!-- Area 4: Secretaría y matrícula -->
          <div class="area-panel" role="tabpanel" id="panel-secretaria" aria-labelledby="tab-secretaria">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Secretaría, matrículas, traslados y carnets</h3>
                <p>Identidad institucional única por DNI con historial auditable entre ciclos y sedes, constancias de vacante y carnet vertical CR80.</p>
                <ul class="area-bullets">
                  <li><strong>Traslados sin pérdida de historia:</strong> cambiar de ciclo o sede cierra la matrícula origen y preserva sus asistencias, evaluaciones y pagos.</li>
                  <li><strong>Búsqueda instantánea:</strong> directorio institucional indexado con trigramas (<code>pg_trgm</code>) por DNI, código de matrícula o nombre aproximado.</li>
                  <li><strong>Carnet vertical CR80 con foto y QR:</strong> permiso específico para actualizar fotografía y emitir carnets sin exponer toda la ficha del alumno.</li>
                  <li><strong>Ciclos protegidos:</strong> los ciclos muestran progreso temporal real y protegen grados/turnos con registros previos.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/students" target="_blank" rel="noopener noreferrer">Abrir Matriculados ↗</a>
                  <a class="btn btn-sm" href="{PROD}/students/search" target="_blank" rel="noopener noreferrer">Directorio ↗</a>
                  <a class="btn btn-sm" href="{PROD}/admin/cycles" target="_blank" rel="noopener noreferrer">Ciclos ↗</a>
                </div>
              </div>
{indent(build_capture_gallery("secretaria", "Capturas de Secretaría", ENROLLMENT_CAPTURES, thumbnails=True), "              ")}
            </div>
          </div>

          <!-- Area 5: Psicología y tutoría -->
          <div class="area-panel" role="tabpanel" id="panel-atenciones" aria-labelledby="tab-atenciones">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Psicología y tutoría: atenciones grupales con constancia</h3>
                <p>Ahorra trabajo repetitivo cuando una incidencia involucra a varios alumnos, manteniendo trazabilidad individual y respaldo documental.</p>
                <ul class="area-bullets">
                  <li><strong>Un solo registro grupal:</strong> agrega múltiples participantes indicando el rol específico de cada estudiante.</li>
                  <li><strong>Historial completo sin filtros forzados:</strong> desde el perfil del alumno se consultan todas sus atenciones a lo largo del tiempo.</li>
                  <li><strong>Constancia PDF lista para firmar:</strong> genera tabla de participantes con espacios de firma/huella y firma del responsable.</li>
                  <li><strong>Adjunto protegido en Drive:</strong> un archivo vinculado a una atención no puede borrarse definitivamente por accidente.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/student-attentions" target="_blank" rel="noopener noreferrer">Abrir Atenciones ↗</a>
                </div>
              </div>
{indent(build_capture(ATTENTION_CAPTURE), "              ")}
            </div>
          </div>

          <!-- Area 6: Drive y permisos -->
          <div class="area-panel" role="tabpanel" id="panel-drive" aria-labelledby="tab-drive">
            <div class="area-layout">
              <div class="area-copy">
                <h3>Drive institucional, portal estudiantil y control de roles</h3>
                <p>Distribución ordenada de materiales académicos y gobierno centralizado de quién puede ver o modificar cada módulo.</p>
                <ul class="area-bullets">
                  <li><strong>Compartir carpetas por sección o sede:</strong> los alumnos con matrícula activa reciben materiales de solo lectura en su sección «Archivos».</li>
                  <li><strong>Vista previa de PDF integrada:</strong> corregida para visualizar, abrir en pestaña nueva o descargar en cualquier pantalla.</li>
                  <li><strong>Roles claros por cargo:</strong> cada permiso se agrupa en español y se audita cuántos usuarios tienen asignado cada rol.</li>
                  <li><strong>Mensajería interna:</strong> bandeja 1:1 en tiempo real con archivos adjuntos de Drive y precisión de microsegundos para no perder mensajes nuevos.</li>
                </ul>
                <div class="area-routes">
                  <a class="btn btn-primary btn-sm" href="{PROD}/drive" target="_blank" rel="noopener noreferrer">Abrir Drive ↗</a>
                  <a class="btn btn-sm" href="{PROD}/admin/roles" target="_blank" rel="noopener noreferrer">Roles ↗</a>
                  <a class="btn btn-sm" href="{PROD}/admin/employees" target="_blank" rel="noopener noreferrer">Personal ↗</a>
                  <a class="btn btn-sm" href="{PROD}/messages" target="_blank" rel="noopener noreferrer">Mensajes ↗</a>
                </div>
              </div>
{indent(build_capture_gallery("drive", "Capturas de Drive y permisos", DRIVE_CAPTURES, thumbnails=True), "              ")}
            </div>
          </div>
        </div>

        <details class="route-directory">
          <summary id="rutas-operativas">Ver el directorio completo de las 21 rutas operativas en carrioneduca.edu.pe</summary>
          <div class="route-grid">
            {route_dir_html}
          </div>
        </details>
      </section>

      <!-- 04 EL VALOR DETRAS DEL CODIGO -->
      <section class="panel" id="ingenieria" aria-labelledby="titulo-ingenieria" tabindex="-1">
        <header class="section-head">
          <p class="kicker"><span class="kicker-num">04</span> El valor invisible detrás de cada código resuelto</p>
          <h2 id="titulo-ingenieria">Por qué una pantalla simple exige ingeniería rigurosa</h2>
          <p class="section-intro">
            En software serio, el mayor valor no suele verse cuando todo sale bien, sino en los errores graves que <strong>nunca llegan a ocurrir</strong>: cobros duplicados, notas borradas, lentitud al crecer el colegio o filtraciones entre sedes.
          </p>
        </header>

        <!-- Interactive Crisis Comparator -->
        <div class="crisis-wrap" data-tab-group>
          <div class="showcase-bar">
            <h3>Compara tres situaciones críticas reales</h3>
            <div class="tab-row" role="tablist" aria-label="Escenarios críticos de protección" hidden>
              <button class="tab-btn" type="button" role="tab" id="tab-c1" aria-controls="panel-c1" aria-selected="true">1. Doble cobro en Caja</button>
              <button class="tab-btn" type="button" role="tab" id="tab-c2" aria-controls="panel-c2" aria-selected="false" tabindex="-1">2. Borrar matrícula con notas</button>
              <button class="tab-btn" type="button" role="tab" id="tab-c3" aria-controls="panel-c3" aria-selected="false" tabindex="-1">3. Concurrencia en Drive</button>
            </div>
          </div>

          <div role="tabpanel" id="panel-c1" aria-labelledby="tab-c1">
            <div class="crisis-compare">
              <div class="crisis-col is-risk">
                <span class="crisis-tag">Sin ingeniería defensiva</span>
                <h3>Doble comprobante y descuadre de efectivo</h3>
                <ol class="crisis-steps">
                  <li>El cajero cobra S/ 250 y el internet parpadea justo al guardar.</li>
                  <li>El cajero vuelve a pulsar «Guardar» pensando que no se registró.</li>
                  <li>El sistema crea <strong>dos recibos distintos</strong> y la caja queda descuadrada al cierre del día.</li>
                </ol>
              </div>
              <div class="crisis-col is-safe">
                <span class="crisis-tag">Cómo lo impide Aeduca v8</span>
                <h3>Un solo comprobante garantizado por diseño</h3>
                <ol class="crisis-steps">
                  <li>Cada intento de cobro lleva una <strong>clave de idempotencia única</strong> por cajero.</li>
                  <li>Si llega un reenvío idéntico, el servidor bloquea la fila del cajero, reconoce la huella y devuelve el recibo original sin duplicar.</li>
                  <li>Una falla de impresora nunca anula el ingreso ni obliga a volver a cobrar.</li>
                </ol>
                <div class="crisis-mech"><strong>Respaldo técnico:</strong> acción transaccional <code>RecordPayment</code> + restricción <code>UNIQUE</code> en PostgreSQL + verificación automatizada. <a href="{PROD}/cashbox/incomes" target="_blank" rel="noopener noreferrer">Ver en Caja ↗</a></div>
              </div>
            </div>
          </div>

          <div role="tabpanel" id="panel-c2" aria-labelledby="tab-c2">
            <div class="crisis-compare">
              <div class="crisis-col is-risk">
                <span class="crisis-tag">Sin ingeniería defensiva</span>
                <h3>Pérdida silenciosa de exámenes y notas del año</h3>
                <ol class="crisis-steps">
                  <li>Un operador elimina una matrícula por error administrativo.</li>
                  <li>Un borrado en cascada elimina las respuestas OMR y los promedios históricos del alumno.</li>
                  <li>Al final del bimestre las actas no cuadran y el historial no se puede reconstruir.</li>
                </ol>
              </div>
              <div class="crisis-col is-safe">
                <span class="crisis-tag">Cómo lo impide Aeduca v8</span>
                <h3>Doble cerradura en aplicación y base de datos</h3>
                <ol class="crisis-steps">
                  <li>Al solicitar borrar, <code>DeleteEnrollment</code> bloquea la matrícula y revisa asistencia, pagos, respuestas y resultados.</li>
                  <li>Si existe cualquier examen o nota, rechaza el borrado con un mensaje claro en español.</li>
                  <li>Incluso fuera de la web, las llaves foráneas <code>RESTRICT</code> de PostgreSQL impiden la destrucción.</li>
                </ol>
                <div class="crisis-mech"><strong>Respaldo técnico:</strong> migración <code>000028</code> con FKs restrictivas + bloqueo concurrente compartido con <code>SaveEvaluationResults</code>. <a href="{PROD}/students" target="_blank" rel="noopener noreferrer">Ver en Matriculados ↗</a></div>
              </div>
            </div>
          </div>

          <div role="tabpanel" id="panel-c3" aria-labelledby="tab-c3">
            <div class="crisis-compare">
              <div class="crisis-col is-risk">
                <span class="crisis-tag">Sin ingeniería defensiva</span>
                <h3>Cuota rebasada, archivos huérfanos o bucles</h3>
                <ol class="crisis-steps">
                  <li>Dos pestañas suben archivos a la vez y ambas leen el espacio libre antes de descontarlo.</li>
                  <li>O una carpeta se mueve dentro de una subcarpeta propia generando un ciclo infinito.</li>
                  <li>El servidor queda colgado o con archivos basura en disco sin registro en base de datos.</li>
                </ol>
              </div>
              <div class="crisis-col is-safe">
                <span class="crisis-tag">Cómo lo impide Aeduca v8</span>
                <h3>Árbol serializado y limpieza garantizada</h3>
                <ol class="crisis-steps">
                  <li><code>DriveTree::lockOwner</code> ordena las operaciones del propietario antes de medir cuota o mover carpetas.</li>
                  <li>Las consultas recursivas usan cláusula <code>CYCLE</code> de PostgreSQL para terminar siempre de forma segura.</li>
                  <li>Si una escritura falla, el archivo temporal se elimina automáticamente; al borrar, el archivo físico solo se limpia tras confirmar el <em>commit</em>.</li>
                </ol>
                <div class="crisis-mech"><strong>Respaldo técnico:</strong> pruebas de concurrencia, cuota de 300 MB y permisos heredados por sección/sede. <a href="{PROD}/drive" target="_blank" rel="noopener noreferrer">Ver en Drive ↗</a></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Measured Performance -->
        <h3 class="subheading" id="titulo-rendimiento">Mejoras de rendimiento medidas</h3>
        <div class="bench-grid" aria-labelledby="titulo-rendimiento">
          <article class="bench-card">
            <div class="bench-top">
              <h4>Consulta de rendimiento por sección</h4>
              <span class="badge badge-success">2,2× más rápida</span>
            </div>
            <div class="bench-nums">46 → 21 <small>ms</small></div>
            <div class="bench-bars" aria-hidden="true">
              <div class="bench-bar-row"><span>Antes</span><div class="bench-track"><span class="bench-fill-old" style="width:100%"></span></div><span>46 ms</span></div>
              <div class="bench-bar-row"><span>Ahora</span><div class="bench-track"><span class="bench-fill-new" style="width:45.6%"></span></div><span>21 ms</span></div>
            </div>
            <p>Pasó de 4 consultas separadas a una sola sentencia SQL con <code>GROUPING SETS</code> y resultados idénticos (40 alumnos, 30 exámenes, 8 cursos). <a href="{PROD}/evaluations/analytics" target="_blank" rel="noopener noreferrer">Ver módulo ↗</a></p>
          </article>

          <article class="bench-card">
            <div class="bench-top">
              <h4>Apertura del editor de temarios</h4>
              <span class="badge badge-success">21,6× más rápida</span>
            </div>
            <div class="bench-nums">1.007,1 → 46,6 <small>ms</small></div>
            <div class="bench-bars" aria-hidden="true">
              <div class="bench-bar-row"><span>Antes</span><div class="bench-track"><span class="bench-fill-old" style="width:100%"></span></div><span>1.007,1 ms</span></div>
              <div class="bench-bar-row"><span>Ahora</span><div class="bench-track"><span class="bench-fill-new" style="width:4.6%"></span></div><span>46,6 ms</span></div>
            </div>
            <p>Mediana en prueba de navegador con 200 unidades y 200 docentes: dibuja solo la unidad abierta (17.109 → 1.787 nodos DOM) sin perder ningún borrador. <a href="{PROD}/course-plans" target="_blank" rel="noopener noreferrer">Ver módulo ↗</a></p>
          </article>
        </div>
        <p class="bench-footnote">
          <strong>Nota de transparencia:</strong> las cifras corresponden a mediciones controladas en entorno local (base de datos y navegador de pruebas). También se midió el listado de Control de avance en <strong>1,7 – 2,5 ms</strong> sobre 54.000 clases simuladas. Los tiempos de red bajo carga real en producción se registrarán durante el uso institucional.
        </p>

        <!-- Codebase X-Ray -->
        <section class="xray" id="radiografia" aria-labelledby="xray-titulo" tabindex="-1">
          <div class="xray-head">
            <h3 id="xray-titulo">Radiografía verificada de la plataforma Aeduca v8</h3>
            <span>{fmt_int(metrics['total_loc'])} líneas totales · {metrics['total_files']} archivos</span>
          </div>

          <div class="stacked-bar" role="img" aria-label="Distribución del código: {php_pct:.1f} % backend PHP, {fe_pct:.1f} % interfaz Svelte y TypeScript, {test_pct:.1f} % pruebas automatizadas, {db_pct:.1f} % migraciones y base de datos.">
            <span class="seg-php" style="width:{php_pct:.2f}%"></span>
            <span class="seg-fe" style="width:{fe_pct:.2f}%"></span>
            <span class="seg-test" style="width:{test_pct:.2f}%"></span>
            <span class="seg-db" style="width:{db_pct:.2f}%"></span>
          </div>

          <div class="xray-legend">
            <div class="xray-item">
              <span class="xray-dot-label"><span class="xray-dot seg-php"></span>Backend PHP / Laravel</span>
              <span>{fmt_int(metrics['php_loc'])} líneas ({php_pct:.1f} %) · {metrics['php_files']} archivos</span>
              <span>{metrics['actions']} acciones transaccionales · {metrics['models']} modelos · {metrics['controllers']} controladores</span>
            </div>
            <div class="xray-item">
              <span class="xray-dot-label"><span class="xray-dot seg-fe"></span>Interfaz Svelte 5 / TS</span>
              <span>{fmt_int(metrics['fe_loc'])} líneas ({fe_pct:.1f} %) · {metrics['fe_files']} archivos</span>
              <span>Tipado estricto TypeScript + sistema de diseño RenUI</span>
            </div>
            <div class="xray-item">
              <span class="xray-dot-label"><span class="xray-dot seg-test"></span>Pruebas automatizadas</span>
              <span>{fmt_int(metrics['test_loc'])} líneas ({test_pct:.1f} %) · {metrics['test_files']} suites</span>
              <span>430 pruebas y 6.139 aserciones automáticas</span>
            </div>
            <div class="xray-item">
              <span class="xray-dot-label"><span class="xray-dot seg-db"></span>Esquema PostgreSQL</span>
              <span>{fmt_int(metrics['db_loc'])} líneas ({db_pct:.1f} %) · {metrics['db_files']} archivos</span>
              <span>Vistas SQL, índices trigrama, FKs compuestas y btree_gist</span>
            </div>
          </div>

          <div class="xray-debt">
            <strong>Por qué importa lo que se elimina, no solo lo que se agrega:</strong> entre el 12 de octubre y el 10 de diciembre se añadieron <strong>+{fmt_int(summary['period_ins'])} líneas</strong> y se limpiaron o refactorizaron <strong>−{fmt_int(summary['period_dels'])} líneas</strong> en <strong>{summary['period_unique_files']} archivos distintos</strong>. Casi <strong>una cuarta parte de todo el proyecto ({test_pct:.1f} %) son pruebas automatizadas</strong> que aseguran que cada mejora nueva no rompa un módulo ya entregado.
          </div>
        </section>

        <details class="disclosure">
          <summary>Ver otras mejoras técnicas de fondo entregadas en el periodo</summary>
          <ul class="disclosure-list">
            <li><strong>Búsqueda indexada sin cuellos de botella:</strong> la consulta de alumnos en el directorio se dividió en ramas exactas y aproximadas compatibles con el índice GIN <code>pg_trgm</code>, verificada mediante <code>EXPLAIN</code> automatizado.</li>
            <li><strong>Cero parpadeo de tema visual:</strong> el esquema claro/oscuro se aplica antes del primer pintado de pantalla y se vigila automáticamente en cada compilación.</li>
            <li><strong>Fotos optimizadas en origen y cacheadas:</strong> el navegador recorta y comprime a JPEG 640×640 listo para incrustar en el carnet PDF sin recodificar, y las fotos vigentes se sirven con caché inmutable por versión.</li>
            <li><strong>Mensajería con precisión de microsegundos:</strong> migración a <code>timestamp(6)</code> para garantizar que un mensaje nuevo nunca se marque como leído si llega en el mismo segundo que la lectura anterior.</li>
            <li><strong>Entorno seguro contra borrados accidentales:</strong> la suite de pruebas verifica explícitamente que apunta a <code>aeduca_test</code> antes de reiniciar tablas, protegiendo la base operativa.</li>
          </ul>
        </details>
      </section>

      <!-- 05 VALIDACION Y CIERRE -->
      <section class="panel" id="validacion" aria-labelledby="titulo-validacion" tabindex="-1">
        <header class="section-head">
          <p class="kicker"><span class="kicker-num">05</span> Rigor técnico y siguientes pasos</p>
          <h2 id="titulo-validacion">Qué está verificado hoy y qué requiere validación con el equipo</h2>
          <p class="section-intro">
            Un trabajo profesional distingue con honestidad lo que ya pasó pruebas técnicas automatizadas de lo que necesita confirmación con usuarios reales y equipos físicos del colegio.
          </p>
        </header>

        <div class="verify-banner">
          <div class="verify-num">
            <strong>430</strong>
            <span>pruebas automatizadas</span>
          </div>
          <div>
            <h3>Cierre técnico verificado al 10 de diciembre de 2026</h3>
            <p>
              <strong>6.139 verificaciones</strong> aprobadas junto con formato (Pint), verificación de tipos (<code>svelte-check</code>), análisis estático (Oxlint), arranque de tema y compilación de producción. También se verificaron en navegador (320 a 1.440 px, modo claro/oscuro y texto al 200 %) la compartición de Drive, el visor PDF y los estados iniciales de Control de avance.
            </p>
          </div>
        </div>

        <h3 class="subheading">Plan de validación institucional propuesto</h3>
        <ol class="checklist-cards">
          <li>
            <span class="badge badge-brand">1. Coordinación y docentes</span>
            <h4>Recorrido completo de Control de avance</h4>
            <p>Crear un temario compartido por dos secciones, asignar docente por unidad, registrar una clase normal y una sustitución, y cotejar el Excel descargado contra la pantalla en <a href="{PROD}/course-plans" target="_blank" rel="noopener noreferrer">carrioneduca.edu.pe/course-plans ↗</a>.</p>
          </li>
          <li>
            <span class="badge badge-bronze">2. Administración y Secretaría</span>
            <h4>Caja, impresora Evolis y lectura OMR</h4>
            <p>Ensayar un cobro con pérdida de conexión y comprobar la conciliación del ticket en <a href="{PROD}/cashbox" target="_blank" rel="noopener noreferrer">Caja ↗</a>. Imprimir y escanear un carnet vertical en la Evolis y validar lectura de hojas de examen con el escáner habitual.</p>
          </li>
          <li>
            <span class="badge badge-info">3. Soporte y Dirección</span>
            <h4>Mensajería en vivo y política de sesiones</h4>
            <p>Probar <a href="{PROD}/messages" target="_blank" rel="noopener noreferrer">Mensajes ↗</a> con dos cuentas simultáneas en tiempo real y definir si el cambio de contraseña de personal debe cerrar automáticamente sus sesiones activas en otros dispositivos.</p>
          </li>
        </ol>

        <div class="decision-box">
          <strong>Decisión recomendada para Dirección:</strong> definir responsables y fechas para estos tres ensayos operativos, anotar observaciones por área y priorizar ajustes menores derivados del uso diario en sede.
        </div>

        <p class="scope-box">
          <strong>Límites definidos con claridad:</strong> los enlaces públicos anónimos de Drive se excluyeron deliberadamente para mantener acceso autenticado institucional. La migración histórica masiva de asistencia v7 y la conciliación del histórico productivo de Caja v7 quedan fuera de este cierre técnico y se planifican como etapa independiente.
        </p>
      </section>

      <!-- 06 REGISTRO COMPLETO DE ENTREGAS -->
      <section class="panel" id="registro" aria-labelledby="titulo-registro" tabindex="-1">
        <header class="section-head">
          <p class="kicker"><span class="kicker-num">06</span> Trazabilidad completa del proyecto</p>
          <h2 id="titulo-registro">Ritmo sostenido: {summary['total_main']} entregas integradas desde julio</h2>
          <p class="section-intro">
            Cada entrega registrada en la historia oficial del proyecto muestra su fecha, módulo de negocio, volumen de archivos y líneas trabajadas, y un enlace directo a su demostración en <strong>carrioneduca.edu.pe</strong>.
          </p>
        </header>

        <div class="subhead">
          <h3 id="titulo-cadencia">Entregas por mes</h3>
          <p id="cadence-help" hidden>Selecciona un mes para filtrar el registro. El gráfico cuenta todo el mes; el periodo auditado abarca del 12 de octubre al 10 de diciembre.</p>
        </div>
        <div class="cadence-grid" role="group" aria-labelledby="titulo-cadencia">
          {cadence_html}
        </div>

        <p class="cadence-note">
          <strong>Desglose del periodo auditado (12 oct. – 10 dic.):</strong> {summary['first_cut_count']} entregas hasta el 11 de noviembre + {summary['second_cut_count']} entregas hasta el 10 de diciembre = <strong>{summary['period_count']} entregas únicas</strong>. Los cimientos del sistema se construyeron de julio a setiembre, con {summary['total_main'] - summary['period_count']} entregas previas al periodo.
        </p>

        <details class="disclosure" id="registro-detalle" open>
          <summary>Consultar el registro detallado de entregas ({summary['total_main']} registros)</summary>

          <form class="filters" id="commit-filters" aria-label="Filtros del registro de entregas" hidden>
            <div class="filter-search">
              <label for="commit-search">Buscar por tema, módulo o código de entrega</label>
              <input id="commit-search" type="search" placeholder="Ej.: Caja, Drive, Excel, 48353e8" autocomplete="off">
            </div>
            <div>
              <label for="commit-range">Periodo</label>
              <select id="commit-range">
                <option value="periodo">Periodo auditado · {summary['period_count']}</option>
                <option value="main">Proyecto completo · {summary['total_main']}</option>
                <optgroup label="Meses completos">
                  {"".join(month_options)}
                </optgroup>
              </select>
            </div>
            <div>
              <label for="commit-module">Módulo</label>
              <select id="commit-module">
                {"".join(module_options)}
              </select>
            </div>
            <div>
              <label for="commit-kind">Tipo de ingeniería</label>
              <select id="commit-kind">
                {"".join(kind_options)}
              </select>
            </div>
            <div class="filter-footer">
              <p>Los recuentos por módulo y tipo corresponden al periodo seleccionado.</p>
              <button type="reset" class="btn btn-sm">Restablecer filtros</button>
            </div>
          </form>

          <div class="result-bar">
            <strong id="result-count" role="status" tabindex="-1">{summary['total_main']} entregas registradas</strong>
            <span>Cada enlace «Demo» abre el módulo real en carrioneduca.edu.pe</span>
          </div>

          <p class="empty-results" id="empty-results" hidden>
            No se encontraron entregas. Prueba otra búsqueda o restablece los filtros para volver al periodo auditado.
          </p>

          <ul class="commit-list" id="commit-list" aria-label="Listado cronológico de entregas">
            {commit_items_html}
          </ul>

          <div class="pager-row">
            <button type="button" class="btn btn-soft btn-sm" id="load-more-commits" hidden>Mostrar más entregas</button>
            <button type="button" class="btn btn-sm" id="show-all-commits" hidden>Mostrar todas las coincidencias</button>
          </div>
        </details>
      </section>
    </main>
  </div>

  <footer class="footer">
    <span><strong>Aeduca v8</strong> · Institución Educativa Carrión · Informe interactivo de resultados (12 oct. – 10 dic. 2026)</span>
    <span>Elaborado por Elias Champi Hancco · <a href="{PROD}/" target="_blank" rel="noopener noreferrer">carrioneduca.edu.pe ↗</a></span>
  </footer>

  <!-- Native accessible Lightbox -->
  <dialog class="lightbox" id="lightbox" aria-labelledby="lb-title" aria-describedby="lb-caption">
    <div class="lightbox-head">
      <h3 id="lb-title" aria-live="polite">Captura de Aeduca v8</h3>
      <button type="button" class="btn btn-sm" id="lb-close" aria-label="Cerrar vista ampliada" title="Cerrar" autofocus>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
    </div>
    <div class="lightbox-controls">
      <div class="lightbox-nav">
        <button type="button" class="btn btn-sm" id="lb-prev" aria-label="Captura anterior" title="Anterior">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 12H4m7-7-7 7 7 7"/></svg><span>Anterior</span>
        </button>
        <span id="lb-counter"></span>
        <button type="button" class="btn btn-sm" id="lb-next" aria-label="Siguiente captura" title="Siguiente">
          <span>Siguiente</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>
        </button>
      </div>
      <button type="button" class="btn btn-sm" id="lb-zoom" aria-pressed="false" aria-controls="lb-view">Tamaño original</button>
      <p class="lightbox-help" id="lb-zoom-help" hidden>Desliza para recorrer la captura. Con el teclado, enfoca la imagen y usa las flechas.</p>
    </div>
    <div class="lightbox-body" id="lb-view" role="region" aria-label="Captura ampliada" aria-describedby="lb-zoom-help">
      <img id="lb-img" src="{OVERVIEW_CAPTURES[0].src}" alt="" loading="lazy">
    </div>
    <div class="lightbox-foot">
      <p id="lb-caption"></p>
      <a class="btn btn-primary btn-sm" id="lb-link" href="{PROD}/" target="_blank" rel="noopener noreferrer">
        Abrir en <span>carrioneduca.edu.pe/</span> ↗
      </a>
    </div>
  </dialog>

  <script src="./assets/app.js" defer></script>
</body>
</html>
"""
    return html


def main() -> None:
    html = generate()
    # Hard contract guards
    low = html.lower()
    assert "github.com" not in low, "ERROR: Found forbidden github.com reference!"
    assert "127.0.0.1" not in low, "ERROR: Found forbidden 127.0.0.1 reference!"
    assert "localhost" not in low, "ERROR: Found forbidden localhost reference!"
    assert "aeduca mejorar" not in low, "ERROR: Found old internal PDF reference!"

    out = ROOT / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Generated {out} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
