#! /bin/bash

for pattern in "app.py" "rosmaster_main.py"; do
    pids=$(ps -ef | grep "$pattern" | grep -v grep | awk '{print $2}')
    if [ -z "$pids" ]; then
        echo "$pattern is not running"
    else
        echo "$pattern killed, PID: $pids"
        kill -9 $pids
    fi
done
sleep .1
