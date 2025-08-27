#!/bin/bash

docker compose up --build -d
docker compose logs -f | tee all_containers.log
