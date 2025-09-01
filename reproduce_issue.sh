#!/bin/bash -e

function cleanup {
    echo "Cleaning up"
    docker compose down --remove-orphans
}

trap cleanup EXIT

cleanup
echo "Building & starting containers"
docker compose up --build -d
echo "Tailing logs"
docker compose logs -f | tee all_containers.log
