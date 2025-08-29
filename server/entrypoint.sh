#!/bin/bash -ex

ip link add link eth0 name eth0.211 type vlan id 211
ip link set eth0.211 up
ip addr add 10.188.0.1/16 dev eth0.211
exec dnsmasq --conf-file=dnsmasq.conf
