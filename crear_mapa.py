from buscar_ruta import buscar_ruta
from pathlib import Path
import csv
import folium

CARPETA = Path(__file__).resolve().parent   #Directorio para los archivos CSV
COLORES = {"L1": "#E3B700", "L2": "#219653", "L3": "#D83B43"}    #Colores que corresponden a cada línea de metro
ASCENSORES = {          #Estaciones que tienen ascensor (accesibilidad)
    "Cuauhtémoc": 1,
    "Félix U. Gómez": 5,
    "Eloy Cavazos": 2,
    "Sendero": 1,
    "Santiago Tapia": 1,
    "San Nicolás": 2,
    "Anáhuac": 1,
    "Universidad": 1,
    "Niños Héroes": 1,
    "Regina": 2,
    "Santa Lucía": 6,
    "Colonia Obrera": 3,
    "Metalúrgicos": 3,
    "Colonia Moderna": 3,
    "Ruiz Cortines": 3,
    "Los Ángeles": 6,
    "Hospital Metropolitano": 6
}


def leer_tabla(nombre, columnas):
    csv_path = CARPETA / f"{nombre}.csv"   #Lee los CSV con los datos
    if not csv_path.exists():
        raise FileNotFoundError(f"Falta {nombre}.CSV en {CARPETA}")
    
    with csv_path.open(encoding="utf-8-sig", newline="") as archivo:  #Almacena cada fila
        filas = list(csv.DictReader(archivo))
    
    for columna in columnas:   #Comprueba que hay las columnas necesarias
        if filas and columna not in filas[0]:
            raise ValueError(f"Falta la columna '{columna}' en {nombre}")
    return filas


def cargar_datos():   #Carga las estaciones, tramos y trasbordos
    filas = leer_tabla("estaciones", ("nombre", "lat", "lon"))
    estaciones = {f["nombre"]: (float(f["lat"]), float(f["lon"])) for f in filas}
    if len(estaciones) != len(filas):   #Comprueba que no hay estaciones repetidas
        raise ValueError("Hay estaciones con nombres duplicados")
    tramos = leer_tabla("tramos", ("linea", "origen", "destino", "tiempo_min"))
    transbordos = leer_tabla("transbordos", ("estacion", "linea_a", "linea_b", "tiempo_a_b", "tiempo_b_a"))
    for t in tramos:
        if t["linea"] not in COLORES or t["origen"] not in estaciones or t["destino"] not in estaciones:
            raise ValueError(f"Tramo incorrecto: {t}")
    for t in transbordos:
        if t["estacion"] not in estaciones:
            raise ValueError(f"Transbordo incorrecto: {t}")
    return estaciones, tramos, transbordos


def crear_mapa(ruta=None, archivo=None):  #Crea el mapa
    estaciones, tramos, transbordos = cargar_datos()
    latitud = sum(c[0] for c in estaciones.values()) / len(estaciones)   #Latitud del mapa
    longitud = sum(c[1] for c in estaciones.values()) / len(estaciones)  #Longitud del mapa
    centro = [latitud, longitud]
    mapa = folium.Map(location=centro, zoom_start=12, tiles=None)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",  #Carga el mapa de fondo
        attr="Tiles © Esri",
        name="Mapa de Monterrey",
        overlay=False,
        control=True
    ).add_to(mapa)
    
    capas = {linea: folium.FeatureGroup(name=f"Línea {linea[-1]}") for linea in COLORES}   #Crea una capa para cada línea de metro
    conexiones = []
    for tramo in tramos:
        est_a = tramo["origen"]
        est_b = tramo["destino"]
        linea = tramo["linea"]
        conexiones.append((est_a, est_b, linea))
        conexiones.append((est_b, est_a, linea))
        folium.PolyLine([estaciones[est_a], estaciones[est_b]], color=COLORES[linea], weight=6,
                        opacity=0.85, tooltip=f"{linea}: {est_a} → {est_b} ({tramo['tiempo_min']} min)").add_to(capas[linea])
    for capa in capas.values():
        capa.add_to(mapa)

    cambios = {t["estacion"]: t for t in transbordos}   #Estaciones con trasbordos disponibles
    capa_estaciones = folium.FeatureGroup(name="Estaciones")
    for nombre, coordenadas in estaciones.items():
        t = cambios.get(nombre)
        descripcion = f"<b>Estación {nombre}</b><hr>"
        descripcion += "<b>♿ Accesibilidad</b><br>"
        if nombre in ASCENSORES:   #Comprueba si hay ascensores 
            descripcion += f"🛗 {ASCENSORES[nombre]} ascensor(es) operativo(s)<br>"
        else:
            descripcion += "Sin informacion<br>"
        if t:   #Añade tiempo de transbordos
            descripcion += (f" | Transbordo {t['linea_a']} → {t['linea_b']}: {t['tiempo_a_b']} min"
                            f" | {t['linea_b']} → {t['linea_a']}: {t['tiempo_b_a']} min")
        folium.CircleMarker(coordenadas, radius=8 if t else 5,
                            color="#202020" if t else "white", weight=2,
                            fill=True, fill_color="white" if t else "#315B89", fill_opacity=1,
                            tooltip=f'<b><i class="fa fa-train"></i> Estación {nombre}</b>', popup=descripcion).add_to(capa_estaciones)
    capa_estaciones.add_to(mapa)

    if ruta is not None:
        ruta = list(ruta)
        if not ruta:
            raise ValueError("La ruta no puede estar vacía")
        nodos = []
        for x in ruta:
            if isinstance(x, (tuple, list)) and len(x) == 2:   #Nodos = (estación, línea)
                nodos.append((x[0], x[1]))
            else:
                nodos.append((x, None))
        for nombre, linea in nodos:   #Comprueba que existen las estaciones y las líneas
            if nombre not in estaciones:
                raise ValueError(f"Estación desconocida: {nombre}")
            if linea is not None and linea not in COLORES:
                raise ValueError(f"Línea desconocida: {linea}")
        capa_ruta = folium.FeatureGroup(name="Ruta seleccionada")   
        for (a, linea_a), (b, linea_b) in zip(nodos, nodos[1:]):
            if a == b:
                if linea_a == linea_b or a not in cambios:   #Comprueba que se puede cambiar de línea
                    raise ValueError(f"Cambio de línea no válido en {a}")
                pares = {cambios[a]["linea_a"], cambios[a]["linea_b"]}
                if {linea_a, linea_b} != pares:
                    raise ValueError(f"Transbordo no permitido en {a}: {linea_a} → {linea_b}")
                folium.Marker(estaciones[a],   #Crea el icono para el transbordo
                                    tooltip=f"Transbordo: {a} ({linea_a} → {linea_b})",
                                    popup=f"Cambiar de {linea_a} a {linea_b} en {a}",
                                    icon=folium.DivIcon(
                                    html="""
                                    <div style="
                                         background-color: #F59E0B;
                                         color: white;
                                         width: 32px;
                                         height: 32px;
                                         border: 2px solid white;
                                         border-radius: 50%;
                                         display: flex;
                                         align-items: center;
                                         justify-content: center;
                                         font-size: 22px;
                                         font-weight: bold;
                                         box-shadow: 0 2px 6px #555;
                                    ">&#8646;</div>
                                    """,
                                    icon_size=(36, 36),
                                    icon_anchor=(18, 18)
                                )).add_to(capa_ruta)
            else:
                if linea_a is not None and linea_b is not None and linea_a != linea_b:
                    raise ValueError(f"Cambio de línea sin transbordo: {a} → {b}")
                linea = linea_a or linea_b
                posibles = []
                for est_a, est_b, linea_tramo in conexiones:
                    if est_a == a and est_b == b:
                        posibles.append(linea_tramo)
                if not posibles or (linea is not None and linea not in posibles):
                    raise ValueError(f"Tramo no válido: {a} → {b} ({linea})")
                color = COLORES[linea or posibles[0]]   #Resalta los colores de la ruta
                folium.PolyLine([estaciones[a], estaciones[b]], color=color, weight=12,
                                opacity=0.95, tooltip=f"Ruta: {a} → {b}").add_to(capa_ruta)
        origen = nodos[0][0]
        destino = nodos[-1][0]

        folium.Marker(   #Crea el icono para el origen (símbolo play)
            estaciones[origen],
            tooltip=f"Origen: {origen}",
            popup=f"Origen: {origen}",
            icon=folium.Icon(color="green", icon="play", prefix="glyphicon")
        ).add_to(capa_ruta)

        folium.Marker(   #Crea el icono para el destino (bandera)
            estaciones[destino],
            tooltip=f"Destino: {destino}",
            popup=f"Destino: {destino}",
            icon=folium.Icon(color="red", icon="flag", prefix="glyphicon")
        ).add_to(capa_ruta)
        capa_ruta.add_to(mapa)
        mapa.fit_bounds([estaciones[n] for n, _ in nodos], padding=(35, 35))
    else:
        mapa.fit_bounds(list(estaciones.values()), padding=(25, 25))   #Si no hay ruta muestra la red de metro

    #Diseño de la leyenda (abajo izquierda)
    leyenda = """                        
    <div style=" 
        position: fixed;
        bottom: 30px;
        left: 30px;
        width: 220px;
        background-color: white;
        border: 2px solid #555;
        border-radius: 10px;
        padding: 12px;
        z-index: 9999;
        front-size: 13px;
        box-shadow: 0 2px 8px #999;
    ">
        <b>Metro de Monterrey</b> 
        <hr>
        <span style="color:#E38700;">&#9473;&#9473;&#9473;&#9473</span> Línea 1<br>
        <span style="color:#219653;">&#9473;&#9473;&#9473;&#9473</span> Línea 2<br>
        <span style="color:#D83B43;">&#9473;&#9473;&#9473;&#9473</span> Línea 3<br>
        <hr>
        🟢 Origen<br>
        🔴 Destino<br>
        🟡 Estación de Transbordo
    </div>
    """
    mapa.get_root().html.add_child(folium.Element(leyenda))  #Añade la leyenda al mapa
    
    folium.LayerControl(collapsed=True).add_to(mapa)   #Activa el desplegable (arrriba derecha)
    if archivo is not None:
        mapa.save(str(CARPETA / archivo))
    return mapa


if __name__ == "__main__":   #Caso de prueba: Origen: Talleres, Destino: Hospital Metropolitano
    crear_mapa(archivo="mapa.html")   #Mapa sin ruta

    resultado = buscar_ruta(
        "Talleres",
        "Hospital Metropolitano",
        {"criterio": "tiempo"}
    )

    if resultado is not None:
        crear_mapa(
            ruta=resultado["ruta"],
            archivo="mapa_ejemplo.html"   #Mapa con la ruta del ejemplo
        )

        print("Ruta calculada correctamente")
        print("Tiempo:", resultado["tiempo"], "minutos")
        print("Transbordos", resultado["transbordos"])
    else:
        print("No se ha encontrado ruta")
