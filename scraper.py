import json
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.gatotv.com/canal/{slug}"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
}

CARPETA = Path(__file__).parent
ARCHIVO_CANALES = CARPETA / "canales.json"
ARCHIVO_SALIDA = CARPETA / "programacion_hoy.json"


def ajustar_hora_mst(hora_str: str, offset_horas: int) -> str:
    """Convierte '7:30 PM' o '19:30' a hora local de Mazatlán (MST)."""
    hora_str = " ".join(hora_str.strip().split())
    for fmt in ("%I:%M %p", "%H:%M"):
        try:
            dt = datetime.strptime(hora_str, fmt) + timedelta(hours=offset_horas)
            return dt.strftime("%I:%M %p")
        except ValueError:
            continue
    return hora_str


def extraer_canal(canal: dict) -> list[dict]:
    """Extrae la programación del día de un canal en GatoTV."""
    url = BASE_URL.format(slug=canal["slug_gato"])
    programas = []

    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        if resp.status_code != 200:
            print(f"  [!] HTTP {resp.status_code}", end=" ")
            return []

        soup = BeautifulSoup(resp.text, "lxml")

        for tr in soup.select("table tr"):
            # Solo filas de programa (no encabezados ni tablas contenedoras)
            if tr.find("table"):
                continue

            tiempos = tr.find_all("time")
            if not tiempos:
                continue

            celdas = tr.find_all("td", recursive=False)
            if len(celdas) < 2:
                continue

            hora_inicio_raw = tiempos[0].get_text(strip=True)
            hora_fin_raw = tiempos[1].get_text(strip=True) if len(tiempos) > 1 else ""

            # La última celda suele tener el título (en <a> o texto) y la sinopsis
            celda_prog = celdas[-1]
            titulo_el = celda_prog.find("a")
            if titulo_el:
                titulo = titulo_el.get_text(" ", strip=True)
                texto_completo = celda_prog.get_text(" ", strip=True)
                sinopsis = texto_completo.replace(titulo, "", 1).strip()
            else:
                texto_completo = celda_prog.get_text(" ", strip=True)
                titulo = texto_completo
                sinopsis = ""

            if not titulo:
                continue

            offset = canal.get("offset_horas", -1)
            programas.append({
                "canal": canal["nombre"],
                "idioma": canal.get("idioma", "ES"),
                "hora_inicio_mst": ajustar_hora_mst(hora_inicio_raw, offset),
                "hora_fin_mst": ajustar_hora_mst(hora_fin_raw, offset) if hora_fin_raw else "",
                "titulo": titulo,
                "sinopsis": sinopsis[:200],
            })

    except requests.RequestException as e:
        print(f"  [!] Error red: {e}", end=" ")

    return programas


def main():
    if not ARCHIVO_CANALES.exists():
        print("No se encontró canales.json en la misma carpeta.")
        return

    with open(ARCHIVO_CANALES, "r", encoding="utf-8") as f:
        categorias = json.load(f)

    resultado = {
        "actualizado_mst": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "categorias": {},
    }

    total = 0
    for categoria, lista_canales in categorias.items():
        print(f"\n=== Categoría: {categoria} ({len(lista_canales)} canales) ===")
        resultado["categorias"][categoria] = []

        for canal in lista_canales:
            print(f"-> {canal['nombre']}...", end=" ", flush=True)
            progs = extraer_canal(canal)
            print(f"{len(progs)} programas")
            resultado["categorias"][categoria].extend(progs)
            total += len(progs)
            time.sleep(0.35)

    with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] Listo: {total} programas guardados en {ARCHIVO_SALIDA.name}")


if __name__ == "__main__":
    main()