FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg vlc-bin vlc-plugin-base iproute2 iputils-ping tcpdump procps \
    && rm -rf /var/lib/apt/lists/*

# VLC se niega a correr como root; este ajuste lo permite dentro del contenedor.
RUN sed -i 's/geteuid/getppid/' /usr/bin/vlc

RUN pip install --no-cache-dir scapy

WORKDIR /lab
