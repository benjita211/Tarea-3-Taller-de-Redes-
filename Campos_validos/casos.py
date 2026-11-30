"""Casos F1, F2 (entradas validas sorteadas con Scapy) y M1-M3 (relé de republicación)."""
import random
import string
import sys
import time
from dataclasses import replace

sys.path.insert(0, "/lab/cliente")
from comun import (Caso, Captura, Vlc, analizar, detener, escribir_csv, mbit_s,
                   nueva_serie, publicar_fuente, rele, sondear, url)
from scapy.volatile import RandString

SEMILLA = 2110
VENTANA = 15
BASE = Caso()  # live/principal, 640x360, 44.100 Hz, "Patron de referencia"


# ---- Funciones de los cinco casos ----
def nombre_aleatorio(base):
    """F1: nombre de flujo valido sorteado con RandString de Scapy."""
    valor = bytes(RandString(8, string.ascii_lowercase.encode())).decode()
    return replace(base, flujo="patron-" + valor)


def titulo_aleatorio(base, rng):
    """F2: titulo de tres palabras sorteadas."""
    palabras = ("rojo", "verde", "azul", "ambar", "gris")
    return replace(base, titulo="Muestra " + " ".join(rng.sample(palabras, 3)))


def cambiar_app(base):
    """M1: aplicacion RTMP live/entrada -> seminario/principal."""
    return replace(base, app="seminario", flujo="principal", rele=True)


def cambiar_ancho(base):
    """M2: ancho 640 -> 320 px (alto conservado)."""
    return replace(base, ancho=320, rele=True)


def cambiar_audio(base):
    """M3: frecuencia de muestreo 44.100 -> 48.000 Hz."""
    return replace(base, hz=48000, rele=True)


def lista_de_casos(rng):
    return [
        ("control", BASE),
        ("control_rele", replace(BASE, rele=True)),
        ("F1_nombre", nombre_aleatorio(BASE)),
        ("F2_titulo", titulo_aleatorio(BASE, rng)),
        ("M1_app", cambiar_app(BASE)),
        ("M2_ancho", cambiar_ancho(BASE)),
        ("M3_audio", cambiar_audio(BASE)),
    ]


def ejecutar_caso(nombre, caso, serie):
    d = serie / nombre
    d.mkdir(parents=True, exist_ok=True)
    entrada = salida = {}
    with Captura(d) as cap:
        if caso.rele:
            fuente = publicar_fuente("live", "entrada", BASE.titulo, d / "ffmpeg-fuente.log")
            time.sleep(3)
            relay = rele(caso, url("live", "entrada"), d / "ffmpeg-rele.log")
            procesos = [relay, fuente]
        else:
            fuente = publicar_fuente(caso.app, caso.flujo, caso.titulo, d / "ffmpeg-fuente.log")
            procesos = [fuente]
        time.sleep(4)

        vlc = Vlc(url(caso.app, caso.flujo), d / "muestras")
        vlc.iniciar(d / "vlc.log")
        t_ini = vlc.t0
        time.sleep(VENTANA)
        t_fin = time.time()
        terminaron = any(p.poll() is not None for p in procesos) or not vlc.activo()
        mtimes = vlc.muestras()

        if caso.rele:
            entrada = sondear(url("live", "entrada"))
        salida = sondear(url(caso.app, caso.flujo))
        vlc.detener()
        detener(*procesos)

    n, primera, pausa = analizar(mtimes, t_ini, VENTANA)
    degradada = (primera is None or primera > 6) or n < 7 or terminaron
    return {
        "ensayo": nombre,
        "app": caso.app,
        "flujo": caso.flujo,
        "mbit_s": round(mbit_s(cap.paquetes, t_ini, t_fin), 4),
        "muestras": n,
        "primera_s": "" if primera is None else round(primera, 3),
        "degradada": "si" if degradada else "no",
        "ancho_entrada": entrada.get("ancho", ""),
        "ancho_salida": salida.get("ancho", ""),
        "hz_entrada": entrada.get("hz", ""),
        "hz_salida": salida.get("hz", ""),
        "titulo_salida": salida.get("titulo", ""),
    }


def main():
    random.seed(SEMILLA)
    rng = random.Random(SEMILLA)
    serie = nueva_serie("medicion")
    filas = []
    for nombre, caso in lista_de_casos(rng):
        print(f"[casos] {nombre}", flush=True)
        filas.append(ejecutar_caso(nombre, caso, serie))
        time.sleep(2)
    escribir_csv(serie / "resultados.csv", filas)
    print(f"[casos] listo: {serie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
