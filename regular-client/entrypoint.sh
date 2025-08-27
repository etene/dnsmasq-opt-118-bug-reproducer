#!/bin/bash -ex
ip route flush dev eth0
ip link add link eth0 name eth0.211 type vlan id 211
ip link set eth0.211 up

# don't start all clients at the same time
sleep $(($RANDOM/300))
exec udhcpc -R -f -i eth0.211