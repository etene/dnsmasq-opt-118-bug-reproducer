# dnsmasq wrong IP bug "reproducer"

*(did not reproduce yet...)*

- starts a dnsmasq server like described in https://lists.thekelleys.org.uk/pipermail/dnsmasq-discuss/2025q3/018292.html
- starts a bunch of fake clients that send an invalid `REQUEST`, expect a `NAK`, and then send a `DISCOVER`, hoping to get a wrong IP in the `OFFER`.
- starts a lot of regular (`udhcpc`) clients too

## How to run

The `run_forever.sh` script:

- builds the docker containers
- starts the environment
- reads all the logs and puts them into `all_containers.log`

Since the fake client prints `BUG REPRODUCED !` in all caps if that happens, you can grep from time to time.

I did not have any luck yet.
