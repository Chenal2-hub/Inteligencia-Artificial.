# Búsqueda de rutas en el Metro de Monterrey usando A*.
# Soporta optimizar por tiempo o por menor número de transbordos, y ajuste por hora punta.

import heapq
import math

from cargar_grafo import cargar_grafo

CRITERIOS = ("tiempo", "transbordos")

# Penalizacion para que con criterio="transbordos" primero evite cambiar de línea
PENALIZACION_TRANSBORDO = 1000
RADIO_TIERRA_KM = 6371.0
EXTRA_TRANSBORDO_TIEMPO = 5.0
EXTRA_TRANSBORDO_HORA_PUNTA = 3.0
FACTOR_HORA_PUNTA = 1.25
EXTRA_TRANSBORDOS_H = 2.0

def distancia_km(coord_1, coord_2):
    lat1 = math.radians(coord_1[0])
    lon1 = math.radians(coord_1[1])
    lat2 = math.radians(coord_2[0])
    lon2 = math.radians(coord_2[1])

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))


def velocidad_maxima(grafo, coordenadas):
    maxima = 0.0
    for (estacion, linea), vecinos in grafo.items():
        for (vecina, linea_vecina), minutos in vecinos:
            if linea == linea_vecina:
                km = distancia_km(coordenadas[estacion], coordenadas[vecina])
                vel = km / minutos
                if vel > maxima:
                    maxima = vel
    return maxima

def coste_arista(nodo, vecino, minutos, preferencias):
    coste = minutos
    # Si cambia la línea, aplicamos el extra correspondiente al transbordo
    if nodo[1] != vecino[1]:
        if preferencias.get("criterio") == "transbordos":
            coste += PENALIZACION_TRANSBORDO
        else:
            coste += EXTRA_TRANSBORDO_TIEMPO

        if preferencias.get("hora_punta"):
            coste += EXTRA_TRANSBORDO_HORA_PUNTA

    return coste


def heuristica(nodo, destino, coordenadas, vmax, preferencias):
    dist = distancia_km(coordenadas[nodo[0]], coordenadas[destino])
    estimacion = dist / vmax

    # En hora punta multiplicamos por 1.25
    if preferencias.get("hora_punta"):
        estimacion *= FACTOR_HORA_PUNTA

    if preferencias.get("criterio") == "transbordos":
        estimacion += EXTRA_TRANSBORDOS_H

    return estimacion

def reconstruir_camino(nodo_final, padre, grafo):
    ruta = []
    actual = nodo_final
    while actual is not None:
        ruta.append(actual)
        actual = padre[actual]
    ruta.reverse()

    tiempo = 0.0
    transbordos = 0
    for i in range(len(ruta) - 1):
        origen_tramo = ruta[i]
        destino_tramo = ruta[i + 1]
        for vecino, minutos in grafo[origen_tramo]:
            if vecino == destino_tramo:
                tiempo += minutos
                break
        if origen_tramo[1] != destino_tramo[1]:
            transbordos += 1

    return {"ruta": ruta, "tiempo": round(tiempo, 1), "transbordos": transbordos}
def buscar_ruta(origen, destino, preferencias=None, datos=None, usar_heuristica=True):
    if preferencias is None:
        preferencias = {}

    criterio = preferencias.get("criterio", "tiempo")
    hora_punta = preferencias.get("hora_punta", False)

    if criterio not in CRITERIOS:
        raise ValueError(f"criterio '{criterio}' no válido. Usa uno de {CRITERIOS}")
    if not isinstance(hora_punta, bool):
        raise ValueError(f"hora_punta debe ser True o False, no {hora_punta}")

    grafo, coordenadas = datos if datos is not None else cargar_grafo()
    for nombre in (origen, destino):
        if nombre not in coordenadas:
            raise ValueError(f"no existe la estación '{nombre}'")

    vmax = velocidad_maxima(grafo, coordenadas)
    prefs_actuales = {"criterio": criterio, "hora_punta": hora_punta}

    def h(nodo):
        if not usar_heuristica:
            return 0.0
        return heuristica(nodo, destino, coordenadas, vmax, prefs_actuales)

    contador = 0
    lista_abierta = []
    lista_cerrada = set()
    g = {}
    padre = {}

    # Si el origen tiene varias lineas, añadimos todos sus nodos iniciales
    for nodo in grafo:
        if nodo[0] == origen:
            g[nodo] = 0.0
            padre[nodo] = None
            heapq.heappush(lista_abierta, (h(nodo), contador, nodo))
            contador += 1

    while lista_abierta:
        _, _, nodo = heapq.heappop(lista_abierta)
        if nodo in lista_cerrada:
            continue
        if nodo[0] == destino:
            return reconstruir_camino(nodo, padre, grafo)
        lista_cerrada.add(nodo)

        for vecino, minutos in grafo[nodo]:
            if vecino in lista_cerrada:
                continue
            nuevo_g = g[nodo] + coste_arista(nodo, vecino, minutos, prefs_actuales)
            if nuevo_g < g.get(vecino, math.inf):
                g[vecino] = nuevo_g
                padre[vecino] = nodo
                heapq.heappush(lista_abierta, (nuevo_g + h(vecino), contador, vecino))
                contador += 1

    return None

#comprobaciones
def coste_total(resultado, grafo, preferencias):
    ruta = resultado["ruta"]
    total = 0.0
    for i in range(len(ruta) - 1):
        a = ruta[i]
        b = ruta[i + 1]
        for vecino, minutos in grafo[a]:
            if vecino == b:
                total += coste_arista(a, b, minutos, preferencias)
                break
    return round(total, 6)


def comprobar_a_estrella(): #compara A* con Dijkstra en todos los pares de estaciones y preferencias
    datos = cargar_grafo()
    grafo, coordenadas = datos
    estaciones = sorted(coordenadas)
    casos = 0
    fallos = []

    for criterio in CRITERIOS:
        for hora_punta in (False, True):
            preferencias = {"criterio": criterio, "hora_punta": hora_punta}
            for origen in estaciones:
                for destino in estaciones:
                    a_estrella = buscar_ruta(origen, destino, preferencias, datos)
                    dijkstra = buscar_ruta(origen, destino, preferencias, datos, usar_heuristica=False)
                    coste_a = coste_total(a_estrella, grafo, preferencias)
                    coste_d = coste_total(dijkstra, grafo, preferencias)
                    if coste_a != coste_d:
                        fallos.append((origen, destino, preferencias, coste_a, coste_d))
                    casos += 1

    if fallos:
        print(f"A* no coincide con Dijkstra en {len(fallos)} de {casos} casos:")
        for origen, destino, preferencias, coste_a, coste_d in fallos[:5]:
            print(f"  {origen} -> {destino} {preferencias}: A*={coste_a}, Dijkstra={coste_d}")
    else:
        print(f"A* coincide con Dijkstra en los {casos} casos probados")


def mostrar(origen, destino, preferencias):
    resultado = buscar_ruta(origen, destino, preferencias)
    paradas = " -> ".join(f"{estacion} ({linea})" for estacion, linea in resultado["ruta"])
    print(f"{origen} -> {destino} {preferencias}: {resultado['tiempo']} min, "
          f"{resultado['transbordos']} transbordo(s)")
    print("  ", paradas)


if __name__ == "__main__":
    mostrar("Talleres", "Hospital Metropolitano", {"criterio": "tiempo"})
    mostrar("Sendero", "Exposición", {"criterio": "tiempo"})
    mostrar("Sendero", "Exposición", {"criterio": "transbordos"})
    mostrar("Santa Lucía", "Regina", {"criterio": "tiempo", "hora_punta": True})
    comprobar_a_estrella()