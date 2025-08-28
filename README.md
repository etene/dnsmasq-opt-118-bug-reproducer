# dnsmasq wrong IP bug reproducer

- starts a dnsmasq server like described in https://lists.thekelleys.org.uk/pipermail/dnsmasq-discuss/2025q3/018292.html
  - `eth0.211` is up and    has `10.188.0.1/16`; dnsmasq is configured to serve addresses on the `10.188.0.0/16` range on it
  - dnsmasq is also configured to serve addresses on `eth0.2395`, which does not exist, using the `10.191.95.2-10.191.95.254` range (without explicit subnet mask)
- starts a fake client on vlan 211 that requests an address in the `10.0.0.0` subnet with DHCP option 118 (subnet selection, [RFC 3011](https://www.rfc-editor.org/rfc/rfc3011.html))


## Expected outcome

The subnet selection option + missing interface causes dnsmasq to allocate an address on the subnet associated with the missing interface, instead of allocating an address on `10.188.0.0/16` as expected (since we're on VLAN 211).

## Batteries-included standalone docker reproducer

The `run_forever.sh` script:

- builds the docker containers
- starts the environment
- reads all the logs and puts them into `all_containers.log`

If the issue happens (which it should), the client should exit immediately with code 1 and print info about the offered lease:

```
fake-client-1  | -> DISCOVER to ff:ff:ff:ff:ff:ff/255.255.255.255:67 (xid 0xb7515397)
fake-client-1  | <- OFFER from 02:42:c0:a8:20:02/10.188.0.1:67 (xid 0xb7515397)
fake-client-1  | Bug reproduced: offered ip 10.191.95.135 is NOT in expected subnet 10.188.0.0/16
fake-client-1  | {
fake-client-1  |   "dhcp": {
fake-client-1  |     "op": 2,
fake-client-1  |     "htype": 1,
fake-client-1  |     "hlen": 6,
fake-client-1  |     "hops": 0,
fake-client-1  |     "xid": 3075560343,
fake-client-1  |     "secs": 0,
fake-client-1  |     "flags": 32768,
fake-client-1  |     "ciaddr": "0.0.0.0",
fake-client-1  |     "yiaddr": "10.191.95.135",
fake-client-1  |     "siaddr": "10.188.0.1",
fake-client-1  |     "giaddr": "0.0.0.0",
fake-client-1  |     "chaddr": "02:42:c0:a8:20:03",
fake-client-1  |     "sname": "",
fake-client-1  |     "file": "",
fake-client-1  |     "cookie": "63:82:53:63",
fake-client-1  |     "options": {
fake-client-1  |       "message_type": 2,
fake-client-1  |       "server_id": "10.188.0.1",
fake-client-1  |       "lease_time": 120,
fake-client-1  |       "subnet_selection": "10.0.0.0",
fake-client-1  |       "renewal_time": 60,
fake-client-1  |       "rebinding_time": 105,
fake-client-1  |       "subnet_mask": "255.0.0.0",
fake-client-1  |       "broadcast_address": "10.255.255.255",
fake-client-1  |       "name_server": [
fake-client-1  |         "10.188.0.1"
fake-client-1  |       ]
fake-client-1  |     }
fake-client-1  |   },
fake-client-1  |   "eth_src": "02:42:c0:a8:20:02",
fake-client-1  |   "eth_dst": "ff:ff:ff:ff:ff:ff",
fake-client-1  |   "ip_src": "10.188.0.1",
fake-client-1  |   "ip_dst": "255.255.255.255",
fake-client-1  |   "sport": 67,
fake-client-1  |   "dport": 68
fake-client-1  | }
```

## Standalone reproducer script

The `fake-client/fake_dhcp_client.py` script can also be used to reproduce the issue with another dnsmasq server.

It needs support for the subnet selection DHCP option in pyroute2, or it won't work. The branch is currently not merged, you can instead do:

```
pip install https://github.com/svinota/pyroute2/archive/dhcp-subnet-selection-option.zip
```

Then, assuming the correct pyroute2 version is installed, here's how to use it:

```
usage: fake_dhcp_client.py [-h] [-x A.B.C.D/E] [-s A.B.C.D]
                           interface

Tries to get a DHCP offer on the wrong subnet from dnsmaq by
using the subnet selection DHCP option.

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

Exits with 0 if the offered IP is on the expected subnet, 1 otherwise.
```
