#!/bin/sh -e

echo "Cleaning up"
docker compose down --remove-orphans
echo "Building & starting containers"
docker compose up --build -d
echo "Tailing logs"
docker compose logs -f | tee all_containers.log
