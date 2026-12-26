import json
import os
from datetime import datetime
from pathlib import Path

from google import genai
import time
from google.genai import errors

MODELOS_RESPALDO = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
]
CARPETA = Path(__file__).parent
ARCHIVO_PROG = CARPETA / "programacion_hoy.json"

PERFIL_PROMPT = """
Eres el curador personal de televisión y conocimiento de Baruni en Mazatlán, Sinaloa (hora local MST).
Analiza la programación de hoy (ya convertida a hora de Mazatlán) y genera una guía curada, directa y en español con las siguientes 4 secciones:

1. **TOP 10 GENERAL DEL DÍA** (puntaje de afinidad 1-10, canal, hora exacta en Mazatlán, idioma y en 1 línea por qué le aporta valor).
   Prioriza estrictamente estos intereses:
   - Tecnología, informática, programación, ciencia y análisis de datos.
   - Desarrollo del inglés (marca claramente qué opciones están en inglés o son ideales para practicar oído).
   - Cultura crítica, historia, sociología, filosofía, documentales y cine de autor o bien calificado.
   - Mixología, hospitalidad, gastronomía o negocios (útiles para su trabajo en barra).
   - Noticias relevantes de México, Sinaloa o Mazatlán.
   - Evita relleno, infomerciales y novelas genéricas.

2. **ALERTA DEPORTIVA DEL DÍA**
   Busca únicamente si hoy transmiten algo relacionado con:
   - Béisbol de la LMP / Venados de Mazatlán / béisbol mexicano o MLB.
   - NFL (especialmente Philadelphia Eagles, Dallas Cowboys o playoffs).
   - Fútbol mexicano (Atlante, Chivas o América).
   Si no aparece ninguno en la lista de hoy, dilo claramente en una línea.

3. **PLAN CON VIRI (NOCHE)**
   Elige las 2 mejores películas o series nuevas/bien evaluadas para ver en pareja después de las 8:00 PM (priorizando canales con menos cortes comerciales como HBO, Cinemax, FX, AMC o TNT Series sobre TV abierta).

4. **JOYA OCULTA / APRENDIZAJE RÁPIDO**
   1 programa de Canal Once, Discovery, History, Nat Geo o El Gourmet que valga la pena grabar o ver hoy.
"""


def cargar_programacion_resumida(max_items: int = 350) -> str:
    if not ARCHIVO_PROG.exists():
        return ""

    with open(ARCHIVO_PROG, "r", encoding="utf-8") as f:
        data = json.load(f)

    lineas = []
    for categoria, programas in data.get("categorias", {}).items():
        for p in programas:
            titulo = p.get("titulo", "")
            # Filtrar infomerciales para no gastar tokens
            if "infomercial" in titulo.lower():
                continue
            canal = p.get("canal", "")
            hora = p.get("hora_inicio_mst", "")
            idioma = p.get("idioma", "ES")
            sinopsis = p.get("sinopsis", "")[:100]
            lineas.append(f"[{categoria}] {canal} ({idioma}) | {hora} | {titulo} - {sinopsis}")

    return "\n".join(lineas[:max_items])


def generar_recomendaciones(api_key: str | None = None, enfoque_extra: str = "") -> str:
    key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return "⚠️ Falta tu GEMINI_API_KEY. Pégala en la barra lateral o configúrala en tus variables de entorno."

    resumen_tv = cargar_programacion_resumida()
    if not resumen_tv:
        return "⚠️ No se encontró programacion_hoy.json. Ejecuta primero el scraper."

    client = genai.Client(api_key=key)
    ahora = datetime.now().strftime("%Y-%m-%d %I:%M %p MST")
    extra = f"\nEnfoque adicional pedido hoy por el usuario: {enfoque_extra}" if enfoque_extra else ""

    prompt = f"{PERFIL_PROMPT}\nFecha/hora actual en Mazatlán: {ahora}{extra}\n\nPROGRAMACIÓN DISPONIBLE:\n{resumen_tv}"

    ultimo_error = ""
    for modelo in MODELOS_RESPALDO:
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=prompt,
            )
            return f"*(Generado con `{modelo}`)*\n\n{response.text}"
        except errors.APIError as e:
            ultimo_error = f"{modelo}: {e}"
            # Si es error de saturación (503) o límite (429), esperamos 1s y probamos el siguiente
            if getattr(e, "code", None) in (503, 429, 404):
                time.sleep(1)
                continue
            raise

    return f"⚠️ Todos los modelos están saturados en este momento. Intenta de nuevo en un minuto.\n\nDetalle: `{ultimo_error}`"

if __name__ == "__main__":
    print(generar_recomendaciones())