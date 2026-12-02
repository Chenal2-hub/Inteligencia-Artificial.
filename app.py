"""Interfaz web en Streamlit para el planificador de rutas de Metrorrey."""

from datetime import datetime, timedelta
from pathlib import Path

import folium
from folium import plugins
import streamlit as st
from streamlit_folium import st_folium

from buscar_ruta import buscar_ruta, distancia_km
from cargar_grafo import cargar_grafo
from crear_mapa import ASCENSORES, crear_mapa

st.set_page_config(
    page_title="Metrorrey - Planificador A*",
    page_icon="🚇",
    layout="wide",
    initial_sidebar_state="collapsed",
)

COLORES_LINEA = {
    "L1": "#F59E0B",
    "L2": "#006847",
    "L3": "#CE1126",
}

ESTACIONES_SUBTERRANEAS = {
    "Regina",
    "General Anaya",
    "Cuauhtémoc",
    "Alameda",
    "Fundadores",
    "Padre Mier",
    "Gral. I. Zaragoza",
}

PUNTOS_INTERES = {
    "Gral. I. Zaragoza": "Macroplaza · Barrio Antiguo · Palacio de Gobierno",
    "Parque Fundidora": "Parque Fundidora · Arena Monterrey",
    "Santa Lucía": "Paseo Santa Lucía · Museo de Historia Mexicana",
    "Universidad": "Ciudad Universitaria · UANL",
    "Hospital": "Hospital Universitario UANL",
    "Cuauhtémoc": "Nodo Av. Cuauhtémoc y Av. Colón",
    "Alameda": "Alameda Mariano Escobedo",
    "Fundadores": "Plaza de los Fundadores",
    "Exposición": "Expo Guadalupe · Guadalupe, N.L.",
    "Sendero": "Límite Monterrey – Gral. Escobedo, N.L.",
    "Hosp. Metropolitano": "San Nicolás de los Garza, N.L.",
    "San Nicolás": "Centro San Nicolás de los Garza, N.L.",
}


@st.cache_resource
def cargar_datos_metro():
    # Guardamos el grafo en cache para no leer los CSV cada vez que cambia un filtro
    return cargar_grafo()


def distancia_total_ruta(ruta, coordenadas):
    km = 0.0
    for (est1, _), (est2, _) in zip(ruta, ruta[1:]):
        if est1 != est2:
            km += distancia_km(coordenadas[est1], coordenadas[est2])
    return round(km, 2)


def texto_ocupacion(ruta, hora_punta):
    lineas = {linea for _, linea in ruta}
    if hora_punta:
        if "L1" in lineas or "L2" in lineas:
            return "Alta (90% · Frecuencia reforzada cada 4-5 min en hora punta)"
        return "Media-Alta (75% · Demanda moderada en L3)"
    if "L1" in lineas and len(lineas) > 1:
        return "Media (55% · Flujo habitual en enlace)"
    return "Baja (30% · Viaje cómodo con asientos libres)"


def texto_accesibilidad(estacion):
    num_asc = ASCENSORES.get(estacion)
    if num_asc:
        info = f"{num_asc} ascensor(es) registrado(s)"
    else:
        info = "Sin información"
    if estacion in ESTACIONES_SUBTERRANEAS:
        return f"{info} · Subterránea"
    return info


def aplicar_tema_css(tema, lectura_facil):
    fuente = "'Comic Sans MS', 'Comic Sans', sans-serif" if lectura_facil else "'Segoe UI', Arial, sans-serif"

    if tema == "Modo Oscuro":
        fondo, tarjeta, texto, subtexto, borde = "#0F172A", "#1E293B", "#F8FAFC", "#94A3B8", "#334155"
        cabecera = "linear-gradient(90deg, #064E3B 0%, #1E293B 60%, #7F1D1D 100%)"
    elif tema == "Alto Contraste":
        fondo, tarjeta, texto, subtexto, borde = "#000000", "#111111", "#FFFFFF", "#FFD700", "#FFD700"
        cabecera = "#111111"
    else:
        fondo, tarjeta, texto, subtexto, borde = "#F4F6F9", "#FFFFFF", "#0F172A", "#475569", "#E2E8F0"
        cabecera = "linear-gradient(90deg, #006847 0%, #004D35 65%, #CE1126 100%)"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {fondo} !important;
            color: {texto} !important;
        }}
        .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .tarjeta-paso, .barra-stats {{
            font-family: {fuente} !important;
            color: {texto};
        }}
        .cabecera-app {{
            background: {cabecera};
            padding: 12px 20px;
            border-radius: 10px;
            margin-bottom: 12px;
            border: 1px solid {borde};
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .cabecera-app h2 {{
            color: #FFFFFF !important;
            margin: 0;
            font-size: 1.35rem;
        }}
        .cabecera-app span {{
            color: #E2E8F0 !important;
            font-size: 0.85rem;
        }}
        .barra-stats {{
            background-color: {tarjeta};
            border: 1px solid {borde};
            border-radius: 10px;
            padding: 10px 16px;
            margin-bottom: 14px;
            display: flex;
            flex-wrap: wrap;
            gap: 18px;
            justify-content: space-between;
            font-size: 0.92rem;
            font-weight: 600;
        }}
        .tarjeta-paso {{
            background-color: {tarjeta};
            border: 1px solid {borde};
            padding: 9px 14px;
            border-radius: 9px;
            margin-bottom: 6px;
            border-left: 6px solid #94A3B8;
        }}
        .tarjeta-paso small {{
            color: {subtexto} !important;
        }}
        .tarjeta-transbordo {{
            background: linear-gradient(135deg, #5B21B6 0%, #7C3AED 100%);
            color: #FFFFFF !important;
            padding: 12px 16px;
            border-radius: 10px;
            margin: 8px 0;
            border: 2px solid #C4B5FD;
        }}
        .tarjeta-transbordo * {{
            color: #FFFFFF !important;
        }}
        .badge-linea {{
            padding: 2px 8px;
            border-radius: 5px;
            font-weight: 700;
            color: #FFFFFF !important;
            font-size: 0.8rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def construir_mapa(ruta, vista_mapa="Satélite", animar=True):
    mapa = crear_mapa(ruta=ruta)

    if vista_mapa == "Satélite":
        # Quitamos la capa callejera de crear_mapa para poner el satélite de Esri debajo
        a_borrar = [
            k for k, v in mapa._children.items()
            if isinstance(v, (folium.raster_layers.TileLayer, folium.map.LayerControl))
        ]
        for k in a_borrar:
            del mapa._children[k]

        capa_sat = folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri World Imagery",
            name="Satélite (Esri)",
            overlay=False,
            control=True,
        )
        capa_nombres = folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
            attr="Esri Reference",
            name="Etiquetas",
            overlay=True,
            control=False,
        )
        mapa.add_child(capa_sat)
        mapa.add_child(capa_nombres)
        mapa._children.move_to_end(capa_nombres.get_name(), last=False)
        mapa._children.move_to_end(capa_sat.get_name(), last=False)
        folium.LayerControl(collapsed=True).add_to(mapa)

    if animar and ruta:
        _, coordenadas = cargar_datos_metro()
        for (est1, linea1), (est2, _) in zip(ruta, ruta[1:]):
            if est1 != est2:
                plugins.AntPath(
                    locations=[coordenadas[est1], coordenadas[est2]],
                    color=COLORES_LINEA[linea1],
                    pulse_color="#FFFFFF",
                    weight=7,
                    delay=800,
                    dash_array=[12, 24],
                ).add_to(mapa)

    return mapa


def main():
    grafo, coordenadas = cargar_datos_metro()
    estaciones = sorted(coordenadas)

    if "origen_idx" not in st.session_state:
        st.session_state.origen_idx = estaciones.index("Talleres") if "Talleres" in estaciones else 0
    if "destino_idx" not in st.session_state:
        st.session_state.destino_idx = (
            estaciones.index("Gral. I. Zaragoza") if "Gral. I. Zaragoza" in estaciones else 1
        )
    if "estacion_clicada" not in st.session_state:
        st.session_state.estacion_clicada = None

    # Opciones de accesibilidad y tema visual
    col_acc, col_tema = st.columns([3.2, 1.3])
    with col_acc:
        with st.expander("Accesibilidad Universal (Movilidad Reducida, Visión y Audición)", expanded=False):
            c_pmr, c_voz, c_letra = st.columns(3)
            pmr = c_pmr.checkbox(
                "Silla de ruedas (PMR)",
                value=False,
                help="Evita transbordos innecesarios y suma 3 min por enlace para ascensores.",
            )
            lector_pantalla = c_voz.checkbox(
                "Texto para lector de pantalla",
                value=False,
                help="Muestra un resumen lineal sin adornos para lectores de voz.",
            )
            lectura_facil = c_letra.checkbox(
                "Tipografía lectura fácil",
                value=False,
                help="Cambia el texto a Comic Sans para facilitar la lectura.",
            )
    with col_tema:
        tema = st.radio(
            "Tema",
            ["Claro", "Modo Oscuro", "Alto Contraste"],
            horizontal=True,
            label_visibility="collapsed",
        )

    aplicar_tema_css(tema, lectura_facil)

    st.markdown(
        """
        <div class="cabecera-app">
            <h2>Metrorrey · Planificador de Rutas A*</h2>
            <span>Monterrey, Nuevo León · Líneas 1, 2 y 3</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Buscador de estaciones y preferencias
    with st.container(border=True):
        c1, c_inv, c2, c3 = st.columns([3, 0.45, 3, 2.3])

        with c1:
            origen = st.selectbox("Origen", estaciones, index=st.session_state.origen_idx)
            st.session_state.origen_idx = estaciones.index(origen)

        with c_inv:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            if st.button("⇄", help="Intercambiar origen y destino", use_container_width=True):
                st.session_state.origen_idx, st.session_state.destino_idx = (
                    st.session_state.destino_idx,
                    st.session_state.origen_idx,
                )
                st.rerun()

        with c2:
            destino = st.selectbox("Destino", estaciones, index=st.session_state.destino_idx)
            st.session_state.destino_idx = estaciones.index(destino)

        with c3:
            prioridad = st.selectbox(
                "Prioridad",
                ["Menor tiempo de viaje", "Menos transbordos"],
                index=1 if pmr else 0,
                disabled=pmr,
            )

        hora_punta = st.checkbox("Simular hora punta (mayor afluencia en transbordos)", value=False)

    if origen == destino:
        st.warning(f"Has elegido {origen} como origen y destino. Selecciona dos estaciones distintas.")
        return

    # Llamada a buscar_ruta
    criterio = "transbordos" if (pmr or "transbordos" in prioridad.lower()) else "tiempo"
    preferencias = {"criterio": criterio, "hora_punta": hora_punta}
    resultado = buscar_ruta(origen, destino, preferencias=preferencias, datos=(grafo, coordenadas))

    ruta = resultado["ruta"]
    transbordos = resultado["transbordos"]
    extra_pmr = transbordos * 3.0 if pmr else 0.0
    tiempo_total = round(resultado["tiempo"] + extra_pmr, 1)

    km_totales = distancia_total_ruta(ruta, coordenadas)
    num_paradas = len(ruta) - transbordos
    ocupacion = texto_ocupacion(ruta, hora_punta)

    salida = datetime.now()
    llegada = salida + timedelta(minutes=tiempo_total)
    h_salida = salida.strftime("%H:%M")
    h_llegada = llegada.strftime("%H:%M")

    # Tarjetas de resumen
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Duración", f"{tiempo_total} min", delta=f"{h_salida} → {h_llegada}", delta_color="off")
    m2.metric("Transbordos", f"{transbordos}", delta="+3 min/enlace PMR" if (pmr and transbordos) else None)
    m3.metric("Distancia", f"{km_totales} km")
    m4.metric("Estaciones", f"{num_paradas}")

    st.markdown(
        f"""
        <div class="barra-stats">
            <span>Salida: <b>{h_salida}</b> · Llegada estimada: <b>{h_llegada}</b></span>
            <span>Ocupación estimada: <b>{ocupacion}</b></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Esquema lineal de paradas
    paradas_html = []
    for idx, (est, lin) in enumerate(ruta):
        if idx > 0 and ruta[idx - 1][0] == est:
            continue
        paradas_html.append(
            f"<span style='color:{COLORES_LINEA[lin]}; font-weight:800;'>●</span> <small><b>{est}</b></small>"
        )
    st.markdown(
        "<div style='overflow-x:auto; white-space:nowrap; padding:6px 4px 12px 4px;'>"
        + " ── ".join(paradas_html)
        + "</div>",
        unsafe_allow_html=True,
    )

    if lector_pantalla:
        resumen = (
            f"Ruta en Metrorrey de {origen} a {destino}. Salida {h_salida}, llegada estimada {h_llegada}. "
            f"Duración {tiempo_total} minutos, distancia {km_totales} kilómetros, {transbordos} transbordos."
        )
        st.info("Resumen para lector de pantalla: " + resumen)

    # Mapa a la izquierda e itinerario paso a paso a la derecha
    col_mapa, col_pasos = st.columns([1.45, 1.0])

    with col_mapa:
        c_vista, c_anim = st.columns([2.2, 1.2])
        with c_vista:
            vista_mapa = st.radio(
                "Vista",
                ["Satélite", "Callejero", "Esquema Oficial"],
                horizontal=True,
                label_visibility="collapsed",
            )
        with c_anim:
            animar = st.checkbox(
                "Animar recorrido",
                value=True,
                disabled=(vista_mapa == "Esquema Oficial"),
            )

        if vista_mapa == "Esquema Oficial":
            ruta_plano = Path(__file__).resolve().parent / "MapaMetroMonterrey.png"
            if ruta_plano.exists():
                st.image(str(ruta_plano), caption="Plano oficial Metrorrey (L1, L2 y L3)", use_container_width=True)
            else:
                st.info("Falta MapaMetroMonterrey.png en la carpeta del proyecto.")
        else:
            mapa = construir_mapa(ruta, vista_mapa=vista_mapa, animar=animar)
            estado = st_folium(
                mapa,
                width=None,
                height=520,
                key=f"mapa_{vista_mapa}_{animar}",
                returned_objects=["last_object_clicked_tooltip"],
            )

            clic = (estado or {}).get("last_object_clicked_tooltip") or ""
            for est in estaciones:
                if (
                    f"Estación {est}" in clic
                    or f"Origen: {est}" in clic
                    or f"Destino: {est}" in clic
                    or est == clic.strip()
                ):
                    st.session_state.estacion_clicada = est
                    break

            if st.session_state.estacion_clicada:
                est_sel = st.session_state.estacion_clicada
                with st.container(border=True):
                    cb0, cb1, cb2 = st.columns([2, 1.3, 1.3])
                    cb0.markdown(f"Estación seleccionada: **{est_sel}**")
                    if cb1.button("Fijar como origen", use_container_width=True):
                        st.session_state.origen_idx = estaciones.index(est_sel)
                        st.session_state.estacion_clicada = None
                        st.rerun()
                    if cb2.button("Fijar como destino", use_container_width=True):
                        st.session_state.destino_idx = estaciones.index(est_sel)
                        st.session_state.estacion_clicada = None
                        st.rerun()

    with col_pasos:
        st.subheader("Itinerario detallado")

        for i, (estacion, linea) in enumerate(ruta):
            color = COLORES_LINEA[linea]
            acc_txt = texto_accesibilidad(estacion)
            ref = f" · <i>{PUNTOS_INTERES[estacion]}</i>" if estacion in PUNTOS_INTERES else ""

            if i == 0:
                st.markdown(
                    f"""
                    <div class="tarjeta-paso" style="border-left-color: {color};">
                        <span class="badge-linea" style="background-color: {color};">{linea}</span>
                        <strong> ORIGEN: {estacion}</strong> <span style="float:right;"><small>{acc_txt}</small></span><br>
                        <small>Salida {h_salida}{ref}</small>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            elif ruta[i - 1][0] == estacion:
                linea_ant = ruta[i - 1][1]
                t_tb = dict(grafo[(estacion, linea_ant)])[(estacion, linea)]
                extra_txt = " (+3 min ascensor PMR)" if pmr else ""
                st.markdown(
                    f"""
                    <div class="tarjeta-transbordo">
                        <strong>TRANSBORDO · {estacion}</strong><br>
                        <span style="font-size:1.05rem; font-weight:800;">{linea_ant} ➔ {linea}</span><br>
                        <small>Tiempo de enlace: {t_tb} min{extra_txt}</small>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            elif i == len(ruta) - 1:
                st.markdown(
                    f"""
                    <div class="tarjeta-paso" style="border-left-color: #CE1126;">
                        <span class="badge-linea" style="background-color: {color};">{linea}</span>
                        <strong> DESTINO: {estacion}</strong> <span style="float:right;"><small>{acc_txt}</small></span><br>
                        <small>Llegada {h_llegada}{ref}</small>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                t_tramo = dict(grafo[ruta[i - 1]])[(estacion, linea)]
                st.markdown(
                    f"""
                    <div class="tarjeta-paso" style="border-left-color: {color};">
                        <span class="badge-linea" style="background-color: {color};">{linea}</span>
                        <strong> {estacion}</strong> <small style="float:right;">+{t_tramo} min · {acc_txt}</small>
                        {f'<br><small>{PUNTOS_INTERES[estacion]}</small>' if estacion in PUNTOS_INTERES else ''}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


if __name__ == "__main__":
    main()
