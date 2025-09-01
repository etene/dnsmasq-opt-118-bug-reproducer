# dnsmasq option 118 bug reproducer

This repository contains the necessary files to reproduce a dnsmasq bug that's been nagging us for a while.

## Bug description

The bug causes dnsmasq to hand out IP addresses on an incorrect range.

The following conditions must be present in order to trigger it:

- dnsmasq is started with a range configured on a missing interface + a range on a working interface
  - both ranges are configured without an explicit netmask
  - Examples (where `eth0.2395` does not exist, but `eth0.211` does):
    - `eth0.2395,10.191.95.2,10.191.95.254,120`
    - `eth0.211,10.188.1.1,10.188.255.254,120`
  - the range associated with the missing interface is declared before the working interface in the configuration file;
- a client sends a request (a `DISCOVER` is enough) with DHCP option 118 (subnet selection, [RFC 3011](https://www.rfc-editor.org/rfc/rfc3011.html)) set to a subnet that matches the missing's interface range;
  - In our example, that would be `10.0.0.0`

When these conditions are met, dnsmasq will start handing out IPs on `10.191.95.2,10.191.95.254` (the range associated with the missing interface) to all requests coming from `eth0.211`, even though we expect it to offer IPs on `10.188.1.1,10.188.255.254` (which is configured for this interface).

## Mitigation

- The best way: declare an explicit netmask when configuring ranges (see [dnsmasq's maintainer email on the subject](https://lists.thekelleys.org.uk/pipermail/dnsmasq-discuss/2025q3/018292.html))
- Ignore requests with option 118 (who uses that anyway?), using the following options:
  ```
  dhcp-match=set:rfc3011,118
  dhcp-ignore=tag:rfc3011
  ```

## Included reproducer environment

I've included in this repository a `docker compose` based environment that automatically reproduces the bug, producing detailed logs and a packet capture.

It is made of:

- A docker container that starts dnsmasq with a configuration that enables triggering the issue. The commented configuration file is in [server/dnsmasq.conf](server/dnsmasq.conf).
- Another container, that starts a [custom Python reproducer script](#standalone-reproducer-script) based on the [pyroute2](https://pyroute2.org) DHCP client code, and also captures packets to the `pcaps` directory.
The script is located at [fake-client/fake_dhcp_client.py](./fake-client/fake_dhcp_client.py), and while it is not production-grade code, since it's written in Python and fairly well commented, it can help with understanding the issue.

All the traffic between containers is happening on vlan 211.

### Running it

You can run the [`reproduce_issue.sh`](./reproduce_issue.sh) script, it starts all the containers, tries to reproduces the issue, and writes all logs to `all_containers.log`.

The client exits when it has reproduced the issue (or failed to do it), but the server keeps running, should you want to inspect it.

When exiting the script (i.e. through Ctrl-C), the docker compose environnment is stopped and cleaned up.

#### Log output

Here is what you should see in the logs when the issue is reproduced.

Note that the logs from the container running dnsmasq are prefixed with `dnsmasq`, and the logs from the container running tcpdump & the reproducer script are prefixed with `client`.

```
client   | Adding eth0.211
client   | Starting tcpdump
client   | tcpdump: listening on eth0.211, link-type EN10MB (Ethernet), snapshot length 262144 bytes
dnsmasq  | + ip link add link eth0 name eth0.211 type vlan id 211
dnsmasq  | + ip link set eth0.211 up
dnsmasq  | + ip addr add 10.188.0.1/16 dev eth0.211
dnsmasq  | + exec dnsmasq --conf-file=dnsmasq.conf
dnsmasq  | Aug 29 02:55:05 dnsmasq[8]: started, version 2.90 cachesize 150
dnsmasq  | Aug 29 02:55:05 dnsmasq[8]: compile time options: IPv6 GNU-getopt DBus no-UBus i18n IDN2 DHCP DHCPv6 no-Lua TFTP conntrack ipset nftset auth cryptohash DNSSEC loop-detect inotify dumpfile
dnsmasq  | Aug 29 02:55:05 dnsmasq[8]: warning: interface eth0.2395 does not currently exist
dnsmasq  | Aug 29 02:55:05 dnsmasq[8]: warning: no upstream servers configured
dnsmasq  | Aug 29 02:55:05 dnsmasq-dhcp[8]: DHCP, IP range 10.188.1.1 -- 10.188.255.254, lease time 2m
dnsmasq  | Aug 29 02:55:05 dnsmasq-dhcp[8]: DHCP, IP range 10.191.95.2 -- 10.191.95.254, lease time 2m
dnsmasq  | Aug 29 02:55:05 dnsmasq[8]: cleared cache
client   | Sending a regular DISCOVER, expecting an IP in 10.188.0.0/16
client   | -> DISCOVER to ff:ff:ff:ff:ff:ff/255.255.255.255:67 (xid 0x8e9ee032)
dnsmasq  | Aug 29 02:55:07 dnsmasq-dhcp[8]: 2392776754 available DHCP range: 10.188.1.1 -- 10.188.255.254
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 DHCPDISCOVER(eth0.211) 02:42:c0:a8:60:03
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 tags: eth0.211
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 DHCPOFFER(eth0.211) 10.188.80.32 02:42:c0:a8:60:03
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 requested options: 1:netmask, 3:router, 6:dns-server, 15:domain-name,
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 requested options: 51:lease-time, 58:T1, 59:T2
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 next server: 10.188.0.1
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 broadcast response
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  1 option: 53 message-type  2
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option: 54 server-identifier  10.188.0.1
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option: 51 lease-time  2m
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option: 58 T1  1m
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option: 59 T2  1m45s
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option:  1 netmask  255.255.0.0
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option: 28 broadcast  10.188.255.255
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option:  3 router  10.188.0.1
dnsmasq  | Aug 29 02:55:10 dnsmasq-dhcp[8]: 2392776754 sent size:  4 option:  6 dns-server  10.188.0.1
client   | <- OFFER from 02:42:c0:a8:60:02/10.188.0.1:67 (xid 0x8e9ee032)
client   | Got 10.188.80.32
client   | Changing MAC for eth0.211 to 02:cd:ef:3f:17:3d
client   | Sending a DISCOVER with option 118 (subnet selection) set to 10.0.0.0, expecting an IP outside of 10.188.0.0/16
client   | -> DISCOVER to ff:ff:ff:ff:ff:ff/255.255.255.255:67 (xid 0x8522b2d4)
dnsmasq  | Aug 29 02:55:12 dnsmasq-dhcp[8]: 2233643732 available DHCP range: 10.191.95.2 -- 10.191.95.254
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 DHCPDISCOVER(eth0.211) 02:cd:ef:3f:17:3d
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 tags: eth0.2395, eth0.211
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 DHCPOFFER(eth0.211) 10.191.95.189 02:cd:ef:3f:17:3d
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 requested options: 1:netmask, 3:router, 6:dns-server, 15:domain-name,
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 requested options: 51:lease-time, 58:T1, 59:T2
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 next server: 10.188.0.1
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 broadcast response
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  1 option: 53 message-type  2
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option: 54 server-identifier  10.188.0.1
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option: 51 lease-time  2m
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option:118 subnet-select  0a:00:00:00
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option: 58 T1  1m
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option: 59 T2  1m45s
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option:  1 netmask  255.0.0.0
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option: 28 broadcast  10.255.255.255
dnsmasq  | Aug 29 02:55:15 dnsmasq-dhcp[8]: 2233643732 sent size:  4 option:  6 dns-server  10.188.0.1
client   | <- OFFER from 02:42:c0:a8:60:02/10.188.0.1:67 (xid 0x8522b2d4)
client   | Got 10.191.95.189
client   | Changing MAC for eth0.211 to 02:8b:3c:12:da:30
client   | Sending a regular DISCOVER again to check dnsmasq internal state's has been messed up by the last one
client   | -> DISCOVER to ff:ff:ff:ff:ff:ff/255.255.255.255:67 (xid 0x9f44184f)
dnsmasq  | Aug 29 02:55:16 dnsmasq-dhcp[8]: 2672040015 available DHCP range: 10.191.95.2 -- 10.191.95.254
dnsmasq  | Aug 29 02:55:16 dnsmasq-dhcp[8]: 2672040015 available DHCP range: 10.188.1.1 -- 10.188.255.254
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 DHCPDISCOVER(eth0.211) 02:8b:3c:12:da:30
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 tags: eth0.2395, eth0.211
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 DHCPOFFER(eth0.211) 10.191.95.166 02:8b:3c:12:da:30
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 requested options: 1:netmask, 3:router, 6:dns-server, 15:domain-name,
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 requested options: 51:lease-time, 58:T1, 59:T2
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 next server: 10.188.0.1
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 broadcast response
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  1 option: 53 message-type  2
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option: 54 server-identifier  10.188.0.1
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option: 51 lease-time  2m
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option: 58 T1  1m
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option: 59 T2  1m45s
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option:  1 netmask  255.0.0.0
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option: 28 broadcast  10.255.255.255
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option:  3 router  10.188.0.1
dnsmasq  | Aug 29 02:55:19 dnsmasq-dhcp[8]: 2672040015 sent size:  4 option:  6 dns-server  10.188.0.1
client   | <- OFFER from 02:42:c0:a8:60:02/10.188.0.1:67 (xid 0x9f44184f)
client   | Got 10.191.95.166
client   | dnsmasq offered us an IP outside of 10.188.0.0/16! The issue has been reproduced.
client   | 6 packets captured
client   | 6 packets received by filter
client   | 0 packets dropped by kernel
client   | The DHCP traffic on vlan 211 has been written to pcaps/dhcp-requests-1756436106.pcap
```

#### Packet capture contents

The DHCP traffic will be dumped to a pcap in the `pcaps` directory.

Here's what it looks like:

- First regular `DISCOVER` + expected IP in `OFFER`
- Second `DISCOVER`, with option 118 set + matching `OFFER`
- Third `DISCOVER` without option 118 but with unexpected IP in `OFFER`

```
16:25:57.052146 IP (tos 0x0, ttl 128, id 0, offset 0, flags [none], proto UDP (17), length 292)
    0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:42:c0:a8:50:03, length 264, xid 0xb6bdfe6e, Flags [Broadcast]
          Client-Ethernet-Address 02:42:c0:a8:50:03
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Discover
            Parameter-Request (55), length 7:
              Subnet-Mask (1), Default-Gateway (3), Domain-Name-Server (6), Domain-Name (15)
              Lease-Time (51), RN (58), RB (59)
            Client-ID (61), length 9: "6c591b5d"
16:26:00.059272 IP (tos 0xc0, ttl 64, id 22563, offset 0, flags [none], proto UDP (17), length 328)
    10.188.0.1.67 > 255.255.255.255.68: BOOTP/DHCP, Reply, length 300, xid 0xb6bdfe6e, Flags [Broadcast]
          Your-IP 10.188.60.16
          Server-IP 10.188.0.1
          Client-Ethernet-Address 02:42:c0:a8:50:03
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Offer
            Server-ID (54), length 4: 10.188.0.1
            Lease-Time (51), length 4: 120
            RN (58), length 4: 60
            RB (59), length 4: 105
            Subnet-Mask (1), length 4: 255.255.0.0
            BR (28), length 4: 10.188.255.255
            Default-Gateway (3), length 4: 10.188.0.1
            Domain-Name-Server (6), length 4: 10.188.0.1
16:26:01.072918 IP (tos 0x0, ttl 128, id 0, offset 0, flags [none], proto UDP (17), length 298)
    0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:94:18:e6:bc:5f, length 270, xid 0xe7a21371, Flags [Broadcast]
          Client-Ethernet-Address 02:94:18:e6:bc:5f
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Discover
            Parameter-Request (55), length 7:
              Subnet-Mask (1), Default-Gateway (3), Domain-Name-Server (6), Domain-Name (15)
              Lease-Time (51), RN (58), RB (59)
            SUBNET (118), length 4: 10.0.0.0
            Client-ID (61), length 9: "62760385"
16:26:04.078779 IP (tos 0xc0, ttl 64, id 23414, offset 0, flags [none], proto UDP (17), length 328)
    10.188.0.1.67 > 255.255.255.255.68: BOOTP/DHCP, Reply, length 300, xid 0xe7a21371, Flags [Broadcast]
          Your-IP 10.191.95.20
          Server-IP 10.188.0.1
          Client-Ethernet-Address 02:94:18:e6:bc:5f
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Offer
            Server-ID (54), length 4: 10.188.0.1
            Lease-Time (51), length 4: 120
            SUBNET (118), length 4: 10.0.0.0
            RN (58), length 4: 60
            RB (59), length 4: 105
            Subnet-Mask (1), length 4: 255.0.0.0
            BR (28), length 4: 10.255.255.255
            Domain-Name-Server (6), length 4: 10.188.0.1
16:26:05.090415 IP (tos 0x0, ttl 128, id 0, offset 0, flags [none], proto UDP (17), length 292)
    0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:9e:4e:c6:15:27, length 264, xid 0xf3a8eaea, Flags [Broadcast]
          Client-Ethernet-Address 02:9e:4e:c6:15:27
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Discover
            Parameter-Request (55), length 7:
              Subnet-Mask (1), Default-Gateway (3), Domain-Name-Server (6), Domain-Name (15)
              Lease-Time (51), RN (58), RB (59)
            Client-ID (61), length 9: "92d32bb9"
16:26:08.097112 IP (tos 0xc0, ttl 64, id 24314, offset 0, flags [none], proto UDP (17), length 328)
    10.188.0.1.67 > 255.255.255.255.68: BOOTP/DHCP, Reply, length 300, xid 0xf3a8eaea, Flags [Broadcast]
          Your-IP 10.191.95.66
          Server-IP 10.188.0.1
          Client-Ethernet-Address 02:9e:4e:c6:15:27
          Vendor-rfc1048 Extensions
            Magic Cookie 0x63825363
            DHCP-Message (53), length 1: Offer
            Server-ID (54), length 4: 10.188.0.1
            Lease-Time (51), length 4: 120
            RN (58), length 4: 60
            RB (59), length 4: 105
            Subnet-Mask (1), length 4: 255.0.0.0
            BR (28), length 4: 10.255.255.255
            Default-Gateway (3), length 4: 10.188.0.1
            Domain-Name-Server (6), length 4: 10.188.0.1
```

## Standalone reproducer script

The [`fake-client/fake_dhcp_client.py`](./fake-client/fake_dhcp_client.py) script could also be used to reproduce the issue with another dnsmasq server.

It needs support for the subnet selection DHCP option in pyroute2, or it won't work.
The needed code has not yet been released, but it has been merged, so you can pull from the merge commit:

```
pip install https://github.com/svinota/pyroute2/archive/2295046.zip
```

Here is what the script does:

- Send a first `DISCOVER`, to ensure we get an offer for an address on `10.188.0.0/16`;
- Randomize the MAC address to pretend we're another client;
- Send a second `DISCOVER` with option 118 set to `10.0.0.0`, and check we get an offer for an address on another subnet.
  This request is supposed to trigger the issue.
- Randomize the MAC again;
- Send a third `DISCOVER` without option 118, and check whether the issue has been triggered (i.e. whether we've been offered an IP outside of `10.188.0.0/16`)

Assuming the correct pyroute2 version is installed, here's how to use it:

```
usage: fake_dhcp_client.py [-h] [-x A.B.C.D/E] [-s A.B.C.D]
                           interface

Sends a series of crafted DHCPDISCOVERs to trigger a dnsmasq
internal state issue.

positional arguments:
  interface             Interface to request on

options:
  -h, --help            show this help message and exit
  -x A.B.C.D/E, --expected-net A.B.C.D/E
                        Expected (correct) subnet for the
                        DHCP lease (default: 10.188.0.0/16)
  -s A.B.C.D, --subnet-selection A.B.C.D
                        Value for DHCP option 118 (RFC 3011)
                        (default: 10.0.0.0)
```
