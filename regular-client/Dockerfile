FROM debian:bookworm-slim
RUN apt update && apt install -y --no-install-recommends iproute2 udhcpc
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

ENTRYPOINT /entrypoint.sh
