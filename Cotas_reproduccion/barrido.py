"""Barridos de retardo y perdida con netem. Parametrizable (ventana de 15 s o 60 s)."""
import argparse
import random
import statistics
import sys
import time

sys.path.insert(0, "/lab/cliente")
from comun import (Captura, Vlc, analizar, detener, escribir_csv, mbit_s, netem,
                   netem_off, nueva_serie, publicar_fuente, url)

TITULO = "Patron de referencia"


def corrida(metrica, nivel, rep, serie, a):
    nombre = f"{metrica}-{nivel}-{rep}"
    d = serie / nombre
    d.mkdir(parents=True, exist_ok=True)
    nota = ""
    with Captura(d) as cap:
        fuente = publicar_fuente("live", nombre, TITULO, d / "ffmpeg.log")
        time.sleep(4)
        vlc = Vlc(url("live", nombre), d / "muestras")
        vlc.iniciar(d / "vlc.log")
        calentado = vlc.esperar_muestras(a.calentamiento, 60)
        t_ini = time.time()
        ffmpeg_vivo = vlc_vivo = False
        if calentado:
            netem(retardo_ms=nivel if metrica == "retardo" else 0,
                  perdida_pct=nivel if metrica == "perdida" else 0)
            time.sleep(a.ventana)
            ffmpeg_vivo = fuente.poll() is None
            vlc_vivo = vlc.activo()
        else:
            nota = "sin calentamiento"
        t_fin = time.time()
        netem_off()
        mtimes = vlc.muestras()
        vlc.detener()
        detener(fuente)

    n, primera, pausa = analizar(mtimes, t_ini, a.ventana)
    degradada = (not calentado) or pausa > a.pausa_max or not vlc_vivo or not ffmpeg_vivo
    return {
        "corrida": nombre, "metrica": metrica, "nivel": nivel,
        "mbit_s": round(mbit_s(cap.paquetes, t_ini, t_fin), 3) if calentado else "",
        "muestras": n,
        "primera_s": "" if primera is None else round(primera, 3),
        "pausa_s": round(pausa, 3),
        "ffmpeg_activo": "si" if ffmpeg_vivo else "no",
        "vlc_activo": "si" if vlc_vivo else "no",
        "degradada": "si" if degradada else "no",
        "nota": nota,
    }


def resumen(filas, metrica):
    niveles = sorted({f["nivel"] for f in filas if f["metrica"] == metrica})
    cota = None
    print(f"\n== {metrica} ==")
    for nv in niveles:
        grupo = [f for f in filas if f["metrica"] == metrica and f["nivel"] == nv]
        valores = [f["mbit_s"] for f in grupo if f["mbit_s"] != ""]
        mediana = statistics.median(valores) if valores else float("nan")
        degr = sum(1 for f in grupo if f["degradada"] == "si")
        print(f"nivel {nv}: mediana {mediana:.3f} Mbit/s, degradadas {degr}/{len(grupo)}")
        if cota is None and degr >= 2:
            cota = nv
    print("primer nivel con >=2 degradadas:", cota if cota is not None else "ninguno")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ventana", type=float, default=15)
    ap.add_argument("--calentamiento", type=int, default=4)
    ap.add_argument("--retardo", default="0,50,150,350,700")
    ap.add_argument("--perdida", default="0,1,3,7,15")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--semilla", type=int, default=2110)
    ap.add_argument("--pausa-max", type=float, default=3.0)
    ap.add_argument("--prefijo", default="medicion")
    ap.add_argument("--modo", default="metricas")
    a = ap.parse_args()

    pruebas = [("retardo", int(n), r) for n in a.retardo.split(",") for r in range(1, a.reps + 1)]
    pruebas += [("perdida", int(n), r) for n in a.perdida.split(",") for r in range(1, a.reps + 1)]
    random.Random(a.semilla).shuffle(pruebas)  # orden mezclado, semilla fija

    serie = nueva_serie(a.prefijo)
    filas = []
    for i, (metrica, nivel, rep) in enumerate(pruebas, 1):
        print(f"[{i}/{len(pruebas)}] {metrica}-{nivel}-{rep}", flush=True)
        filas.append(corrida(metrica, nivel, rep, serie, a))
        escribir_csv(serie / "resultados.csv", filas)
        time.sleep(2)

    resumen(filas, "retardo")
    resumen(filas, "perdida")
    print(f"\nlisto: {serie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
