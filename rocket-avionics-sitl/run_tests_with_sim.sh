#!/bin/bash
# Run tests against Python avionics simulator (no QEMU/ARM toolchain needed)
cd "$(dirname "$0")"
echo "Starting avionics simulator on 127.0.0.1:5555..."
python3 simulation/avionics_sim.py &
SIM_PID=$!
sleep 1
echo "Running autotest_suite.py..."
python3 tests/autotest_suite.py
RESULT=$?
kill $SIM_PID 2>/dev/null || true
exit $RESULT
