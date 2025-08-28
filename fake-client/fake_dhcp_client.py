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


def random_bad_ip() -> str:
    """An IP that's not in 10.188.0.0/16, but in 10.0.0.0/8"""
    return f"10.{randint(1, 180)}.{randint(1, 254)}.{randint(1, 254)}"

def spurious_request() -> messages.SentDHCPMessage:
    """A dhcp request for a bad IP"""
    dhcp_msg = dhcp4msg(
        {
            'op': enums.bootp.MessageType.BOOTREQUEST,
            'flags': enums.bootp.Flag.BROADCAST,
            'options': {
                'message_type': enums.dhcp.MessageType.REQUEST,
                'parameter_list': PARAMETERS,
            },
        }
    )
    # request a bad ip
    dhcp_msg['ciaddr'] = random_bad_ip()
    # T1 timer expired, send a request directly to the known server
    dhcp_msg['flags'] = enums.bootp.Flag.UNICAST
    return messages.SentDHCPMessage(
        dhcp=dhcp_msg,
    )


async def send_and_recv(sock: AsyncDHCP4Socket, to_send: messages.SentDHCPMessage, expect: enums.dhcp.MessageType) -> messages.ReceivedDHCPMessage:
    """Send a message, wait for its response, and return it."""
    xid = to_send.dhcp['xid'] = randint(0xFF, 0xFFFFFFFF)
    to_send.dhcp["options"]["subnet_selection"] = "10.0.0.0"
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


async def reproduce_bug(interface_name: str = "eth0.211", good_network: IPv4Network = IPv4Network("10.188.0.0/16")):
    bad_request = spurious_request()
    async with AsyncDHCP4Socket(interface_name) as sock:
        # send a bad request, expect a NAK
        print("Sending request for bad IP", bad_request.dhcp["ciaddr"])
        await send_and_recv(sock, to_send=bad_request, expect=enums.dhcp.MessageType.NAK)
        # now send a discover and wait for an offer
        discover = messages.discover(parameter_list=PARAMETERS)
        offer = await send_and_recv(sock, to_send=discover, expect=enums.dhcp.MessageType.OFFER)
        offered_ip = IPv4Address(offer.dhcp["yiaddr"])
        # if the bug happens, the offered ip is outside of the expected range
        if offered_ip in good_network:
            return False
        else:
            print("BUG REPRODUCED ! GOT OFFERED", offered_ip)
            print(json.dumps(dataclasses.asdict(offer), indent=2))
            return True

async def main():
    while True:
        wait_time = randint(2, 20)
        await asyncio.sleep(wait_time)
        bug_reproduced = await reproduce_bug()
        if bug_reproduced:
            break
        print(f"Did not reproduce the bug, retrying later..")


if __name__ == "__main__":
    asyncio.run(main())
