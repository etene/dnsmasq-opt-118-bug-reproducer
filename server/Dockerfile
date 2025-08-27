FROM debian:bookworm-slim
RUN apt update && apt install -y --no-install-recommends iproute2 dnsmasq
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh
COPY dnsmasq.conf .

ENTRYPOINT /entrypoint.sh
