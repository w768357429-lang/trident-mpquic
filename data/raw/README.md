# Raw data

The simulator is deterministic: given `(scenario, scheduler, seed)` it
generates its own channel trace, so there is no raw capture to archive.  The
scenario definitions live in `code/mpquic/model.py` and `code/mpquic/sim.py`.

The only external input is the Verizon-LTE throughput trace used by the
`trace` scenario (sampled at 200 ms, rescaled to the scenario mean rate).  It
comes from the public Mahimahi trace collection:

- Mahimahi trace collection, MIT: https://github.com/ravinet/mahimahi/tree/master/traces
- reference: R. Netravali et al., "Mahimahi: accurate record-and-replay for
  HTTP", USENIX ATC 2015.

If you want to rerun with the original trace, download `Verizon-LTE-short` from
that collection and place it in this directory; the simulator looks for it in
`code/mpquic/model.py` (`TRACE_FILE`).  Without it, the trace scenario falls
back to a smoothed version of the same trace stored in the code.

Nothing here is personal or confidential; no data was removed for privacy or
copyright reasons.
