#!/bin/bash
# s174 install: each live file must still be the file the tests compared against (the old copy); back it up, copy the
# tested file, check its checksum against CHECKSUMS.txt. Stops at the first mismatch.
set -e
N=/tmp/s174; L=$HOME/mnt; S=$HOME/mnt/helm/_s174/CHECKSUMS.txt; B=bak-20261204-s174
dst(){ case $1 in helm/*) echo $L/helm/${1#helm/};; helm-pg/*) echo $L/helm-pg/${1#helm-pg/};; esac; }
old(){ case $1 in helm/*) echo $N/old/helm/${1#helm/};; helm-pg/*) echo $N/old/helm-pg/${1#helm-pg/};; esac; }
while read sum f; do
  D=$(dst $f); O=$(old $f)
  if [ -e "$D" ]; then
    cmp -s "$D" "$O" || { echo "STOP: $D changed since the tests -- not installed"; exit 1; }
  fi
done < $S
while read sum f; do
  D=$(dst $f)
  [ -e "$D" ] && cp -p "$D" "$D.$B"
  cp "$N/$f" "$D"
  got=$(sha256sum "$D" | cut -c1-16)
  [ "$got" = "$sum" ] || { echo "STOP: $D checksum $got, tested $sum"; exit 1; }
  echo "installed $D ($got)"
done < $S
echo "all installed"
