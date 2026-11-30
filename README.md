# Tarea 3 – Taller de Redes 2026-2
Modificación de flujos RTMP y desempeño del servicio con SRS y VLC.
Grupo RTMP – Sección 1: Felipe Irribarra, Benjamin Aliaga

# Contenido
- Casos F1–F2 (entradas generadas con Scapy fuzz()) y M1–M3 (relé de republicación).
- Barridos de retardo y pérdida con netem (ventanas de 15 s y 60 s).

## Requisitos
- Windows con Docker Desktop (contenedores Linux).
- Imágenes: ossrs/srs:5; cliente con FFmpeg 5.1.9, VLC 3.0.24, Scapy 2.8.0.

## Ejecución
.\Iniciar_ambas.cmd              # casos + barridos de 15 s
.\Buscar_cotas_60s\Ejecutar.cmd  # barrido de 60 s

Los lanzadores guardan las mediciones.

## Limitaciones
No se realizó la intercepción activa con Scapy (NFQUEUE).
