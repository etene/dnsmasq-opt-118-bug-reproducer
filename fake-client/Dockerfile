FROM debian:bookworm-slim
# Install iproute2 to configure interfaces and tcpdump to capture DHCP traffic
RUN apt update && apt install -y --no-install-recommends iproute2 python3-pip tcpdump
# Install pyroute2 from the commit where my PR that adds support for option 118 whas merged
RUN pip install --break-system-packages https://github.com/svinota/pyroute2/archive/2295046.zip
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh
COPY fake_dhcp_client.py .
RUN chmod +x fake_dhcp_client.py

ENTRYPOINT /entrypoint.sh
