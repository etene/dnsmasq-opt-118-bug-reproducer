#!/bin/bash
ip route flush dev eth0
echo "Adding eth0.211"
ip link add link eth0 name eth0.211 type vlan id 211
ip link set eth0.211 up
echo "Starting tcpdump"
CAPTURE_FILE=/tmp/pcaps/dhcp-requests-$(date +%s).pcap
tcpdump --packet-buffered -i eth0.211 -w "$CAPTURE_FILE" udp port 67 or udp port 68 &
# give some time for tcpdump to start
sleep 1
./fake_dhcp_client.py eth0.211 --expected-net 10.188.0.0/16 --subnet-selection 10.0.0.0
# give some time for tcpdump to get all packets
sleep 1
kill -INT %1
echo "The DHCP traffic on vlan 211 has been written to pcaps/$(basename "$CAPTURE_FILE")"
