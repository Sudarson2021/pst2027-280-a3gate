#!/usr/bin/env bash
# Extract frame references from a saved lab capture.
set -euo pipefail

if (( $# != 1 )); then
  printf 'Usage: %s INPUT.pcap[ng] > e2_control_frames.csv\n' "$0" >&2
  exit 2
fi
if ! command -v tshark >/dev/null; then
  printf 'TShark is required. Record its version in the run manifest.\n' >&2
  exit 2
fi
if [[ ! -f "$1" || ! -r "$1" ]]; then
  printf 'Input must be a readable, saved capture file.\n' >&2
  exit 2
fi

capture=$(realpath -- "$1")
request=e2ap.RICcontrolRequest_element
ack=e2ap.RICcontrolAcknowledge_element
failure=e2ap.RICcontrolFailure_element

exec tshark -n -2 -r "$capture" -Y "$request || $ack || $failure" \
  -T fields -E header=y -E separator=, -E quote=d -E occurrence=a -E 'aggregator=|' \
  -e frame.number -e frame.time_epoch -e sctp.assoc_index \
  -e e2ap.ricRequestorID -e e2ap.ricInstanceID -e e2ap.RANfunctionID \
  -e e2ap.RICcallProcessID -e "$request" -e "$ack" -e "$failure"
