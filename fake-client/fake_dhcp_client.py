#!/usr/bin/python3 -u
from random import randbytes, randint
from typing import Iterable
from pyroute2.dhcp.dhcp4socket import AsyncDHCP4Socket
from pyroute2.dhcp import messages, enums
from pyroute2.dhcp.dhcp4msg import dhcp4msg
import asyncio
from pyroute2 import AsyncIPRoute
from ipaddress import IPv4Address, IPv4Network
from argparse import ArgumentParser, ArgumentDefaultsHelpFormatter
import sys


# A set of regular DHCP options
PARAMETERS: Iterable[enums.dhcp.Option] = (
    enums.dhcp.Option.SUBNET_MASK,
    enums.dhcp.Option.ROUTER,
    enums.dhcp.Option.NAME_SERVER,
    enums.dhcp.Option.DOMAIN_NAME,
    enums.dhcp.Option.LEASE_TIME,
    enums.dhcp.Option.RENEWAL_TIME,
    enums.dhcp.Option.REBINDING_TIME,
)


async def send_and_recv(sock: AsyncDHCP4Socket, to_send: messages.SentDHCPMessage, expect: enums.dhcp.MessageType) -> messages.ReceivedDHCPMessage:
    """Send a message, wait for its response, and return it."""
    xid = to_send.dhcp['xid'] = randint(0xFF, 0xFFFFFFFF)
    to_send.dhcp['options']['client_id'] = {'type': 0, 'key': randbytes(4).hex().encode()}
    print("->", to_send)
    # print(json.dumps(dataclasses.asdict(to), indent=2))
    await sock.put(to_send)
    while True:
        recvd = await sock.get()
        if recvd.dhcp["xid"] != xid:
            continue
        print("<-", recvd)
        msgtype = recvd.dhcp["options"]["message_type"]
        if msgtype != expect:
            raise RuntimeError(f"Got {msgtype}, expected {expect}")
        return recvd


async def get_offer(
    sock: AsyncDHCP4Socket,
    subnet_selection: IPv4Address | None = None,
) -> IPv4Address:
    """Send a discover and wait for an offer, return the offered IP"""
    discover = messages.discover(parameter_list=PARAMETERS)
    if subnet_selection:
        discover.dhcp["options"]["subnet_selection"] = str(subnet_selection)
    offer = await send_and_recv(sock, to_send=discover, expect=enums.dhcp.MessageType.OFFER)
    offered_ip = IPv4Address(offer.dhcp["yiaddr"])
    print(f"Got", offered_ip)
    return offered_ip


async def randomize_mac(interface: str):
    random_mac = (b"\x02" + randbytes(5)).hex(sep=":", bytes_per_sep=1)
    print(f"Changing MAC for {interface} to {random_mac}")
    async with AsyncIPRoute(strict_check=True, ext_ack=True) as ipr:
        ifindex = (await ipr.link("get", ifname=interface))[0]["index"]
        await ipr.link("set", index=ifindex, address=random_mac)
    # give some time for the system to take the change into account
    await asyncio.sleep(1)


def get_args():
    psr = ArgumentParser(
        formatter_class=ArgumentDefaultsHelpFormatter,
        description="Sends a series of crafted DHCPDISCOVERs to trigger a dnsmasq internal state issue.",
    )
    psr.add_argument("interface", help="Interface to request on")
    psr.add_argument("-x", "--expected-net", type=IPv4Network, default=IPv4Network("10.188.0.0/16"),
                     help="Expected (correct) subnet for the DHCP lease", metavar="A.B.C.D/E")
    psr.add_argument("-s", "--subnet-selection", type=IPv4Address, default=IPv4Address("10.0.0.0"),
                     help="Value for DHCP option 118 (RFC 3011)", metavar="A.B.C.D")
    # check pyroute2 supports option 118, needs at least commit 2295046
    supported_options = [i[0] for i in dhcp4msg.options]
    if enums.dhcp.Option.SUBNET_SELECTION not in supported_options:
        psr.error("Your pyroute2 version does not support option 118")
    return psr.parse_args()


async def main():
    args = get_args()
    correct_subnet: IPv4Network = args.expected_net
    async with AsyncDHCP4Socket(args.interface) as sock:

        # This assumes dnsmasq is configured to hand out IPs in in correct_subnet, on an existing interface.
        print(f"Sending a regular DISCOVER, expecting an IP in {correct_subnet}")
        first_offered_ip = await get_offer(sock=sock, subnet_selection=None)
        if first_offered_ip not in correct_subnet:
            print("The offered IP is not in the expected subnet ! Please use a freshly started dnsmasq.")
            sys.exit(1)

        # Pretend to be another client (the client_id is also randomized)
        await randomize_mac(args.interface)
        # This assumes dnsmasq has a configured range in the selected subnet, associated to an interface that does not exist.
        print(f"Sending a DISCOVER with option 118 (subnet selection) set to {args.subnet_selection}, expecting an IP outside of {correct_subnet}")
        second_offered_ip = await get_offer(sock=sock, subnet_selection=args.subnet_selection)
        assert second_offered_ip not in correct_subnet

        # Pretend to be yet another client
        await randomize_mac(args.interface)
        # We assume dnsmasq's internal state has been corrupted by the previous request
        # and it will offer us an IP on the range that's configured on an inexistant interface.
        # Testing shows that the aforementioned range also has to be first in its config file.
        print(f"Sending a regular DISCOVER again to check dnsmasq internal state's has been messed up by the last one")
        third_offered_ip = await get_offer(sock=sock, subnet_selection=None)
        if third_offered_ip in correct_subnet:
            print(f"dnsmasq offered us an IP in {correct_subnet}, did not reproduce the issue.")
            sys.exit(1)
        else:
            # since we change mac address & client identifier we're not supposed to get the same IP
            assert second_offered_ip != third_offered_ip
            print(f"dnsmasq offered us an IP outside of {correct_subnet} ! The issue has been reproduced.")
            sys.exit(0)

if __name__ == "__main__":
    asyncio.run(main())
