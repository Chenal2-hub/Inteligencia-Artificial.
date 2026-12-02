# Carga los CSV del Metro de Monterrey y monta el grafo para usar en A*.
# Cada nodo es (estacion, linea) para poder diferenciar los transbordos entre líneas.

import csv
from collections import deque
from pathlib import Path

CARPETA_DATOS = Path(__file__).resolve().parent


def leer_csv(carpeta, nombre):
    with open(Path(carpeta) / nombre, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def comprobar_estacion(nombre, coordenadas, archivo):
    if nombre not in coordenadas:
        raise ValueError(f"'{nombre}' aparece en {archivo}, pero no en estaciones.csv")


def leer_minutos(texto, descripcion):
    minutos = float(texto)
    if minutos <= 0:
        raise ValueError(f"tiempo no valido ({texto}) en {descripcion}: tiene que ser mayor que 0")
    return minutos


def cargar_grafo(carpeta=CARPETA_DATOS): #lee los 3 CSV, construye el grafo y devuelve el grafo y sus coordeandas
    #grafo(estacion,linea)
    #(grafo,coordenadas)
    coordenadas = {}
    for fila in leer_csv(carpeta, "estaciones.csv"):
        nombre = fila["nombre"]
        if nombre in coordenadas:
            raise ValueError(f"estacion repetida en estaciones.csv: {nombre}")
        coordenadas[nombre] = (float(fila["lat"]), float(fila["lon"]))
    grafo = {}

    #Tarda lo mismo en los dos sentidos.
    for fila in leer_csv(carpeta, "tramos.csv"):
        comprobar_estacion(fila["origen"], coordenadas, "tramos.csv")
        comprobar_estacion(fila["destino"], coordenadas, "tramos.csv")

        origen = (fila["origen"], fila["linea"])
        destino = (fila["destino"], fila["linea"])
        minutos = leer_minutos(fila["tiempo_min"],f"tramos.csv ({fila['origen']} - {fila['destino']})")
        grafo.setdefault(origen, []).append((destino, minutos))
        grafo.setdefault(destino, []).append((origen, minutos))

    #Los transbordos tiene tiempos distintos según el sentido y la frecuencia 
    for fila in leer_csv(carpeta, "transbordos.csv"):
        est = fila["estacion"]
        comprobar_estacion(fila["estacion"], coordenadas, "transbordos.csv")
        nodo_a = (fila["estacion"], fila["linea_a"])
        nodo_b = (fila["estacion"], fila["linea_b"])
        if nodo_a not in grafo or nodo_b not in grafo:
            raise ValueError(f"faltan tramos en el transbordo de {est}")
        
        t_ab = leer_minutos(fila["tiempo_a_b"], f"transbordo {est}")
        t_ba = leer_minutos(fila["tiempo_b_a"], f"transbordo {est}")

        grafo[nodo_a].append((nodo_b, t_ab))
        grafo[nodo_b].append((nodo_a, t_ba))

    return grafo, coordenadas


def nodos_alcanzables(grafo, inicio):
    visitados = {inicio}
    pendientes = deque([inicio])
    while pendientes:
        for vecino, _ in grafo[pendientes.popleft()]:
            if vecino not in visitados:
                visitados.add(vecino)
                pendientes.append(vecino)
    return visitados


def comprobar_datos(carpeta=CARPETA_DATOS):
    grafo, coordenadas = cargar_grafo(carpeta)
    num_tramos = len(leer_csv(carpeta, "tramos.csv"))
    num_transbordos = len(leer_csv(carpeta, "transbordos.csv"))

    assert len(coordenadas) == 38, f"estaciones: {len(coordenadas)}, se esperaban 38"
    assert num_tramos == 38, f"tramos: {num_tramos}, se esperaban 38"
    assert num_transbordos == 3, f"Transbordos: {num_transbordos}, se esperaban 3"
    assert len(grafo) == 41, f"nodos: {len(grafo)}, se esperaban 41"

    for nodo in grafo:
        alcanzables = nodos_alcanzables(grafo, nodo)
        assert len(alcanzables) == len(grafo), f"Desde {nodo} no se llega a todos los nodos"

    print("Estaciones:", len(coordenadas))
    print("Tramos:", num_tramos)
    print("Transbordos:", num_transbordos)
    print("Nodos:", len(grafo))
    print("Desde cualquier nodo se llega a todos los demás: sí")


if __name__ == "__main__":
    comprobar_datos()
