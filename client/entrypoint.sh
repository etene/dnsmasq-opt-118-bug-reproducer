#!/bin/bash -ex

ip link add link eth0 name eth0.211 type vlan id 211
ip link set eth0.211 up
exec /fake_dhcp_client.py