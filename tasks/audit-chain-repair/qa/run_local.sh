#!/bin/bash
# Grade one auditchain package with the task's verifier image, without Harbor.
# Usage: qa/run_local.sh PACKAGE_DIR   (a directory named auditchain)
# Needs the images built from environment/ and tests/ as acr-env and acr-verifier.
set -eu
package=$(cd "$1" && pwd)
docker run --rm --network none \
    -v "$package":/submitted/auditchain:ro \
    acr-verifier bash -c '
        cp -r /submitted/auditchain /app/auditchain
        bash /tests/test.sh > /tmp/test.log 2>&1
        status=$?
        grep -E "^(PASSED|FAILED|ERROR) " /tmp/test.log | sed -E "s/ - .{0,160}.*//" | sort | uniq -c | sort -rn | head -40
        tail -1 /tmp/test.log
        echo "test.sh exit=$status reward=$(cat /logs/verifier/reward.txt 2>/dev/null || echo none)"
    '
