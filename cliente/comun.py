"""Utilidades compartidas del laboratorio (se ejecutan dentro del contenedor cliente)."""
import csv
import json
import secrets
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from scapy.all import AsyncSniffer, wrpcap
from scapy.layers.inet import IP, TCP

SRS = "172.18.0.2"
CLIENTE = "172.18.0.3"
PUERTO = 1935
IFACE = "eth0"
RESULTADOS = Path("/lab/resultados")


def sh(cmd, timeout=None):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)


def url(app, flujo):
    return f"rtmp://{SRS}:{PUERTO}/{app}/{flujo}"


@dataclass(frozen=True)
class Caso:
    app: str = "live"
    flujo: str = "principal"
    titulo: str = "Patron de referencia"
    ancho: int = 640
    hz: int = 44100
    rele: bool = False


def lanzar(args, log):
    return subprocess.Popen(args, stdout=open(log, "wb"), stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL)


def detener(*procesos):
    for p in procesos:
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


# ---------- Fuente y relé (FFmpeg) ----------
def publicar_fuente(app, flujo, titulo, log):
    """Patron 640x360 a 30 fps, H.264 + AAC 44.100 Hz."""
    return lanzar([
        "ffmpeg", "-nostdin", "-re",
        "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency",
        "-g", "30", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2",
        "-metadata", f"title={titulo}",
        "-f", "flv", url(app, flujo)], log)


def rele(caso, origen, log):
    """Lee la publicacion en vivo y la republica con las modificaciones del caso."""
    args = ["ffmpeg", "-nostdin", "-i", origen]
    if caso.ancho != 640:
        args += ["-vf", f"scale={caso.ancho}:360", "-c:v", "libx264",
                 "-preset", "veryfast", "-tune", "zerolatency", "-g", "30",
                 "-pix_fmt", "yuv420p"]
    else:
        args += ["-c:v", "copy"]
    if caso.hz != 44100:
        args += ["-c:a", "aac", "-ar", str(caso.hz)]
    else:
        args += ["-c:a", "copy"]
    args += ["-f", "flv", url(caso.app, caso.flujo)]
    return lanzar(args, log)


# ---------- VLC: una muestra de imagen cada 30 fotogramas ----------
class Vlc:
    def __init__(self, destino, carpeta):
        self.destino = destino
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.p = None
        self.t0 = None

    def iniciar(self, log):
        self.t0 = time.time()
        self.p = lanzar([
            "cvlc", "-v", "-I", "dummy", "--no-xlib",
            "--vout", "dummy", "--aout", "dummy",
            "--video-filter", "scene", "--scene-ratio", "30",
            "--scene-format", "png", "--scene-path", str(self.carpeta),
            "--scene-prefix", "m", self.destino], log)

    def activo(self):
        return self.p is not None and self.p.poll() is None

    def muestras(self):
        return sorted(f.stat().st_mtime for f in self.carpeta.glob("*.png"))

    def esperar_muestras(self, n, timeout):
        limite = time.time() + timeout
        while time.time() < limite:
            if len(self.muestras()) >= n:
                return True
            if not self.activo():
                return False
            time.sleep(0.2)
        return False

    def detener(self):
        detener(self.p)


def analizar(mtimes, t_ini, ventana):
    """Devuelve (n_muestras, primera_muestra_s, pausa_maxima_s) dentro de la ventana."""
    en = sorted(t - t_ini for t in mtimes if t_ini < t <= t_ini + ventana)
    if not en:
        return 0, None, ventana
    puntos = [0.0] + en + [float(ventana)]
    pausa = max(b - a for a, b in zip(puntos, puntos[1:]))
    return len(en), en[0], pausa


# ---------- netem ----------
def netem_off():
    sh(f"tc qdisc del dev {IFACE} root")


def netem(retardo_ms=0, perdida_pct=0):
    netem_off()
    parametros = ""
    if retardo_ms:
        parametros += f" delay {retardo_ms}ms"
    if perdida_pct:
        parametros += f" loss {perdida_pct}%"
    if parametros:
        sh(f"tc qdisc add dev {IFACE} root netem{parametros}")


# ---------- Captura con Scapy ----------
class Captura:
    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.paquetes = []

    def __enter__(self):
        self.filtro = f"host {CLIENTE} and host {SRS}"
        self.sniffer = AsyncSniffer(iface=IFACE, filter=self.filtro, store=True)
        self.sniffer.start()
        time.sleep(1)
        return self

    def __exit__(self, *exc):
        netem_off()
        self.sniffer.stop()
        self.paquetes = list(self.sniffer.results or [])
        wrpcap(str(self.carpeta / "trafico.pcap"), self.paquetes)
        with open(self.carpeta / "capture-v.log", "w") as f:
            f.write(f"iface={IFACE} filtro={self.filtro} paquetes={len(self.paquetes)}\n")
            for i, p in enumerate(self.paquetes, 1):
                f.write(f"{i} {float(p.time):.6f} {p.summary()}\n")
        return False


def mbit_s(paquetes, t_ini, t_fin):
    """Throughput SRS -> cliente: 8 * bytes de tramas TCP/1935 / (ventana * 1e6)."""
    total = 0
    for p in paquetes:
        if IP in p and TCP in p and p[IP].src == SRS and p[TCP].sport == PUERTO \
                and t_ini <= float(p.time) <= t_fin:
            total += len(p)
    return 8 * total / ((t_fin - t_ini) * 1e6)


# ---------- ffprobe ----------
def sondear(destino):
    try:
        r = sh("ffprobe -v error -show_entries "
               "stream=codec_type,width,sample_rate:format_tags=title "
               f"-of json {destino}", timeout=40)
        d = json.loads(r.stdout or "{}")
    except Exception:
        return {}
    ancho = hz = None
    for s in d.get("streams", []):
        if s.get("codec_type") == "video":
            ancho = s.get("width")
        if s.get("codec_type") == "audio":
            hz = s.get("sample_rate")
    return {"ancho": ancho, "hz": hz, "titulo": d.get("format", {}).get("tags", {}).get("title")}


# ---------- Series de medicion ----------
def nueva_serie(prefijo):
    serie = RESULTADOS / f"{prefijo}-{secrets.token_hex(4)}"
    serie.mkdir(parents=True, exist_ok=True)
    return serie


def escribir_csv(ruta, filas):
    if not filas:
        return
    with open(ruta, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
