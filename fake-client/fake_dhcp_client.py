#!/usr/bin/python3 -u
import dataclasses
from random import randint
from typing import Iterable
from pyroute2.dhcp.dhcp4socket import AsyncDHCP4Socket
from pyroute2.dhcp import messages, enums
import json
from pyroute2.dhcp.dhcp4msg import dhcp4msg
import asyncio
from ipaddress import IPv4Address, IPv4Network
from argparse import ArgumentParser, ArgumentDefaultsHelpFormatter
import sys


PARAMETERS: Iterable[enums.dhcp.Option] = (
    enums.dhcp.Option.SUBNET_MASK,
    enums.dhcp.Option.ROUTER,
    enums.dhcp.Option.NAME_SERVER,
    enums.dhcp.Option.DOMAIN_NAME,
    enums.dhcp.Option.LEASE_TIME,
    enums.dhcp.Option.RENEWAL_TIME,
    enums.dhcp.Option.REBINDING_TIME,
    enums.dhcp.Option.SUBNET_SELECTION,
)


async def send_and_recv(sock: AsyncDHCP4Socket, to_send: messages.SentDHCPMessage, expect: enums.dhcp.MessageType) -> messages.ReceivedDHCPMessage:
    """Send a message, wait for its response, and return it."""
    xid = to_send.dhcp['xid'] = randint(0xFF, 0xFFFFFFFF)
    print("->", to_send)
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
    interface: str,
    subnet_selection: IPv4Address,
) -> messages.ReceivedDHCPMessage:
    async with AsyncDHCP4Socket(interface) as sock:
        # send a discover and wait for an offer
        discover = messages.discover(parameter_list=PARAMETERS)
        discover.dhcp["options"]["subnet_selection"] = str(subnet_selection)
        offer = await send_and_recv(sock, to_send=discover, expect=enums.dhcp.MessageType.OFFER)
        return offer


def get_args():
    psr = ArgumentParser(
        formatter_class=ArgumentDefaultsHelpFormatter,
        description="Tries to get a DHCP offer on the wrong subnet from dnsmaq by using the subnet selection DHCP option.",
        epilog="Exits with 0 if the offered IP is on the expected subnet, 1 otherwise."
    )
    psr.add_argument("interface", help="Interface to request on")
    psr.add_argument("-x", "--expected-net", type=IPv4Network, default=IPv4Network("10.188.0.0/16"),
                     help="Expected (correct) subnet for the DHCP lease", metavar="A.B.C.D/E")
    psr.add_argument("-s", "--subnet-selection", type=IPv4Address, default=IPv4Address("10.0.0.0"),
                     help="Value for DHCP option 118 (RFC 3011)", metavar="A.B.C.D")
    # check pyroute2 supports option 118
    supported_options = [i[0] for i in dhcp4msg.options]
    if enums.dhcp.Option.SUBNET_SELECTION not in supported_options:
        psr.error("Your pyroute2 version does not support option 118")
    return psr.parse_args()


async def main():
    args = get_args()
    offer = await get_offer(interface=args.interface, subnet_selection=args.subnet_selection)
    offered_ip = IPv4Address(offer.dhcp["yiaddr"])
    if offered_ip in args.expected_net:
        print("Bug not reproduced: offered ip", offered_ip, "is in expected subnet", args.expected_net)
        sys.exit(0)
    else:
        print("Bug reproduced: offered ip", offered_ip, "is NOT in expected subnet", args.expected_net)
        print(json.dumps(dataclasses.asdict(offer), indent=2))
        sys.exit(1)    


if __name__ == "__main__":
    asyncio.run(main())
