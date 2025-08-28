FROM debian:bookworm-slim
RUN apt update && apt install -y --no-install-recommends iproute2 python3-pip
RUN pip install --break-system-packages https://github.com/svinota/pyroute2/archive/dhcp-subnet-selection-option.zip
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh
COPY fake_dhcp_client.py .
RUN chmod +x fake_dhcp_client.py

ENTRYPOINT /entrypoint.sh
