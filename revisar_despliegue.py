"""Revisión previa al despliegue: comprueba que el proyecto está listo para subirse a GitHub y a Render.

Uso (en la carpeta donde está manage.py, con el entorno virtual activado):
    python revisar_despliegue.py

Muestra un semáforo (OK / ALERTA / FALTA) y guarda el resultado en revision_despliegue.csv
para que lo pueda abrir en Excel y adjuntar como evidencia.
"""
import csv
import glob
import os
import re
import subprocess
import sys

CARPETA = os.path.dirname(os.path.abspath(__file__))
resultados = []  # (revisión, estado, qué hacer)


def anotar(revision, estado, que_hacer=""):
    resultados.append((revision, estado, que_hacer))


def leer(nombre):
    ruta = os.path.join(CARPETA, nombre)
    if not os.path.exists(ruta):
        return None
    with open(ruta, "rb") as f:
        return f.read()


# 1. Estamos en la carpeta correcta
if os.path.exists(os.path.join(CARPETA, "manage.py")):
    anotar("Carpeta correcta (existe manage.py)", "OK")
else:
    anotar("Carpeta correcta (existe manage.py)", "FALTA", "Copie este archivo junto a manage.py y ejecútelo allí.")

# 2. requirements.txt
datos = leer("requirements.txt")
if datos is None:
    anotar("Archivo requirements.txt", "FALTA", "Créelo con: pip freeze > requirements.txt")
else:
    try:
        if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise UnicodeDecodeError("utf-16", b"", 0, 1, "UTF-16")
        texto = datos.decode("utf-8-sig").lower().replace("_", "-")
        anotar("requirements.txt se lee como texto normal (UTF-8)", "OK")
        for paquete in ("django", "gunicorn", "whitenoise", "dj-database-url", "psycopg"):
            if paquete in texto:
                anotar(f"requirements.txt incluye {paquete}", "OK")
            else:
                anotar(f"requirements.txt incluye {paquete}", "FALTA", f"Instale con pip install {paquete} y regenere el archivo.")
    except UnicodeDecodeError:
        anotar("requirements.txt se lee como texto normal (UTF-8)", "FALTA",
               "En PowerShell, 'pip freeze > requirements.txt' lo guarda en UTF-16 y Render no lo entiende. "
               "Use: pip freeze | Out-File -Encoding utf8 requirements.txt")

# 3. build.sh
datos = leer("build.sh")
if datos is None:
    anotar("Archivo build.sh", "FALTA", "Créelo junto a manage.py (ver paso del cuaderno).")
else:
    primera = datos.splitlines()[0].decode("utf-8", "ignore") if datos.splitlines() else ""
    if primera == "#!/usr/bin/env bash":
        anotar("build.sh empieza con #!/usr/bin/env bash (sin espacios)", "OK")
    else:
        anotar("build.sh empieza con #!/usr/bin/env bash (sin espacios)", "FALTA", f"Primera línea actual: {primera!r}")
    if b"\r" in datos:
        anotar("build.sh con saltos de línea de Linux", "FALTA",
               "Tiene saltos de línea de Windows (CRLF). En VS Code, abajo a la derecha cambie CRLF por LF y guarde.")
    else:
        anotar("build.sh con saltos de línea de Linux", "OK")
    for orden in (b"collectstatic", b"migrate"):
        if orden in datos:
            anotar(f"build.sh ejecuta {orden.decode()}", "OK")
        else:
            anotar(f"build.sh ejecuta {orden.decode()}", "FALTA", "Agregue la línea al script.")

# 4. Versión de Python
if leer(".python-version") is None:
    anotar("Archivo .python-version", "ALERTA", "Créelo con su versión (ej.: 3.13) para que Render use la misma que usted.")
else:
    anotar("Archivo .python-version", "OK")

# 5. .gitignore
datos = leer(".gitignore")
if datos is None:
    anotar("Archivo .gitignore", "FALTA", "Créelo para no subir secretos ni la base local.")
else:
    texto = datos.decode("utf-8", "ignore")
    for patron, motivo in (("db.sqlite3", "la base de datos local"), (".env", "los secretos"),
                           ("venv", "el entorno virtual"), ("__pycache__", "archivos temporales"),
                           ("staticfiles", "estáticos generados")):
        if patron in texto:
            anotar(f".gitignore excluye {patron}", "OK")
        else:
            anotar(f".gitignore excluye {patron}", "ALERTA", f"Agregue {patron} para no subir {motivo}.")

# 6. settings.py
rutas = glob.glob(os.path.join(CARPETA, "*", "settings.py"))
if not rutas:
    anotar("settings.py encontrado", "FALTA", "No se halló la carpeta del proyecto con settings.py.")
else:
    texto = open(rutas[0], encoding="utf-8").read()
    comprobaciones = [
        (r'os\.environ\.get\(\s*["\']SECRET_KEY["\']', "SECRET_KEY se lee del entorno"),
        ("WhiteNoiseMiddleware", "WhiteNoise está en MIDDLEWARE"),
        ("dj_database_url", "La base de datos se lee de DATABASE_URL"),
        ("RENDER_EXTERNAL_HOSTNAME", "ALLOWED_HOSTS usa RENDER_EXTERNAL_HOSTNAME"),
        ("CSRF_TRUSTED_ORIGINS", "CSRF_TRUSTED_ORIGINS configurado (evita el error 403 al iniciar sesión)"),
    ]
    for trozo, nombre in comprobaciones:
        if re.search(trozo if trozo.startswith("os") else re.escape(trozo), texto):
            anotar(nombre, "OK")
        else:
            anotar(nombre, "FALTA", "Revise el paso de settings.py del cuaderno.")
    if "STATICFILES_STORAGE" in texto:
        anotar("Sin STATICFILES_STORAGE (ya no existe en Django 5.1 o superior)", "FALTA",
               "Use el diccionario STORAGES como indica el cuaderno.")
    else:
        anotar("Sin STATICFILES_STORAGE (ya no existe en Django 5.1 o superior)", "OK")

# 7. Si hay git: ¿se subió algo que no debía?
try:
    seguidos = subprocess.run(["git", "ls-files"], cwd=CARPETA, capture_output=True, text=True, timeout=20)
    if seguidos.returncode == 0:
        peligrosos = [a for a in seguidos.stdout.splitlines() if a.endswith(("db.sqlite3", ".env"))]
        if peligrosos:
            anotar("Git no está siguiendo secretos ni la base local", "FALTA",
                   f"Estos archivos están en git: {', '.join(peligrosos)}. Use: git rm --cached <archivo>")
        else:
            anotar("Git no está siguiendo secretos ni la base local", "OK")
    else:
        anotar("Repositorio git iniciado", "ALERTA", "Todavía no hay repositorio: git init (ver el cuaderno).")
except (OSError, subprocess.SubprocessError):
    anotar("Repositorio git", "ALERTA", "No se pudo ejecutar git en este equipo.")

# 8. Simulacro de servidor: Django revisa su propia configuración con DEBUG=False
entorno = dict(os.environ, DEBUG="False", SECRET_KEY="clave-de-prueba-solo-para-revisar-" + "x" * 30,
               RENDER_EXTERNAL_HOSTNAME="prueba.onrender.com", PYTHONDONTWRITEBYTECODE="1")
if os.path.exists(os.path.join(CARPETA, "manage.py")):
    r = subprocess.run([sys.executable, "manage.py", "check", "--deploy"], cwd=CARPETA, env=entorno,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        anotar("Simulacro de servidor (check --deploy)", "FALTA", (r.stdout + r.stderr).strip().splitlines()[-1][:200])
    else:
        avisos = (r.stdout + r.stderr).count("(security.W")
        if avisos:
            anotar("Simulacro de servidor (check --deploy)", "ALERTA",
                   f"{avisos} aviso(s) de seguridad opcionales (HSTS y redirección a HTTPS); se pueden dejar para una ampliación.")
        else:
            anotar("Simulacro de servidor (check --deploy)", "OK")
    r = subprocess.run([sys.executable, "manage.py", "makemigrations", "--check", "--dry-run"], cwd=CARPETA, env=entorno,
                       capture_output=True, text=True, timeout=120)
    if r.returncode == 0:
        anotar("No hay migraciones pendientes de crear", "OK")
    else:
        anotar("No hay migraciones pendientes de crear", "FALTA", "Ejecute: python manage.py makemigrations y suba los archivos nuevos.")

# Resultado
iconos = {"OK": "✅", "ALERTA": "⚠️ ", "FALTA": "❌"}
print("REVISIÓN PREVIA AL DESPLIEGUE\n")
for revision, estado, que_hacer in resultados:
    linea = f"{iconos[estado]} {estado:<6} {revision}"
    if que_hacer and estado != "OK":
        linea += f"\n           → {que_hacer}"
    print(linea)
total_falta = sum(1 for r in resultados if r[1] == "FALTA")
total_alerta = sum(1 for r in resultados if r[1] == "ALERTA")
print(f"\nResumen: {len(resultados)} revisiones · {total_falta} por corregir (FALTA) · {total_alerta} alertas")

with open(os.path.join(CARPETA, "revision_despliegue.csv"), "w", newline="", encoding="utf-8-sig") as f:
    escritor = csv.writer(f, delimiter=";")
    escritor.writerow(["Revisión", "Resultado", "Qué hacer"])
    escritor.writerows(resultados)
print("Informe guardado en revision_despliegue.csv")
sys.exit(1 if total_falta else 0)
