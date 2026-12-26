import io
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st
from fpdf import FPDF
from recomendador import generar_recomendaciones

CARPETA = Path(__file__).parent
ARCHIVO_PROG = CARPETA / "programacion_hoy.json"

st.set_page_config(
    page_title="Guía TV + IA | Mazatlán",
    page_icon="📺",
    layout="centered",
)


def crear_pdf_bytes(texto_md: str) -> bytes:
    """Convierte la recomendación de Markdown a un PDF limpio en memoria."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Encabezado
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Guia TV + IA - Mazatlan (MST)", ln=True, align="C")
    pdf.set_font("Helvetica", "I", 10)
    fecha = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    pdf.cell(0, 7, f"Generado el {fecha}", ln=True, align="C")
    pdf.ln(5)

    # Limpiar símbolos Markdown y caracteres incompatibles con latin-1 (emojis, etc.)
    texto_limpio = re.sub(r"[*_`#]", "", texto_md)
    texto_limpio = texto_limpio.encode("latin-1", "replace").decode("latin-1")

    pdf.set_font("Helvetica", "", 11)
    for linea in texto_limpio.splitlines():
        pdf.set_x(pdf.l_margin)
        if linea.strip() == "":
            pdf.ln(3)
        else:
            pdf.multi_cell(pdf.epw, 6, linea, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


st.title("📺 Guía TV + IA")
st.caption("Curador personalizado · Horario Mazatlán (MST)")

with st.sidebar:
    st.header("Configuración")
    api_key_input = st.text_input("GEMINI_API_KEY", type="password", help="Déjalo vacío si ya está en secrets o Windows.")
    api_key = api_key_input.strip() or st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else api_key_input.strip()
    enfoque = st.text_input("Filtro extra (opcional)", placeholder="Ej: algo en inglés, ciencia ficción...")

    if st.button("🔄 Actualizar programación (Scraper)", use_container_width=True):
        with st.spinner("Descargando horarios desde GatoTV..."):
            res = subprocess.run(
                [sys.executable, str(CARPETA / "scraper.py")],
                capture_output=True,
                text=True,
            )
        if res.returncode == 0:
            st.success("¡Programación actualizada!")
            st.rerun()
        else:
            st.error("Hubo un error al correr el scraper.")
            st.code(res.stderr or res.stdout)

tab_ia, tab_guia = st.tabs(["🤖 Top 10 con IA", "📋 Explorar Guía"])

with tab_ia:
    if ARCHIVO_PROG.exists():
        with open(ARCHIVO_PROG, "r", encoding="utf-8") as f:
            meta = json.load(f)
        st.info(f"Última actualización: **{meta.get('actualizado_mst', 'N/D')}**")
    else:
        st.warning("Aún no existe `programacion_hoy.json`. Pulsa el botón de actualizar en el menú lateral.")

    if st.button("✨ Generar mi Top 10 de hoy", type="primary", use_container_width=True):
        with st.spinner("Analizando canales con Gemini..."):
            st.session_state["ultimo_reporte"] = generar_recomendaciones(
                api_key=api_key,
                enfoque_extra=enfoque,
            )

    if "ultimo_reporte" in st.session_state:
        st.markdown(st.session_state["ultimo_reporte"])
        pdf_data = crear_pdf_bytes(st.session_state["ultimo_reporte"])
        nombre_pdf = f"Guia_TV_{datetime.now().strftime('%Y-%m-%d')}.pdf"
        st.download_button(
            label="📄 Descargar PDF para compartir",
            data=pdf_data,
            file_name=nombre_pdf,
            mime="application/pdf",
            use_container_width=True,
        )

with tab_guia:
    if not ARCHIVO_PROG.exists():
        st.warning("Primero actualiza la programación.")
    else:
        with open(ARCHIVO_PROG, "r", encoding="utf-8") as f:
            data = json.load(f)

        categorias = list(data.get("categorias", {}).keys())
        cat_sel = st.selectbox("Categoría", categorias)
        busqueda = st.text_input("Buscar título o canal", placeholder="Ej: HBO, ESPN, History, Matrix...")

        items = data["categorias"].get(cat_sel, [])
        if busqueda:
            q = busqueda.lower()
            items = [
                p for p in items
                if q in p.get("titulo", "").lower() or q in p.get("canal", "").lower()
            ]

        st.write(f"**{len(items)} programas encontrados**")
        for p in items[:60]:
            with st.container(border=True):
                st.markdown(f"**{p['hora_inicio_mst']}** · `{p['canal']}` · **{p['titulo']}**")
                if p.get("sinopsis"):
                    st.caption(p["sinopsis"])