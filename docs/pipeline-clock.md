# DM to Doris clock regression

Capture independent SQL snapshots after each full load, CDC insert, update and replay barrier. Use synthetic integer IDs. Select ID, LT and ZL ordered by ID. Split source ZL into its clock and explicit offset. Keep target strings intact, including trailing zeros. Preserve SQL NULL as JSON null.

Run the comparator on each pair of snapshots.

```sh
python3 scripts/pipeline_clock.py <<'JSON'
{"timezone":"+08:00","source":[[1,"00:15:00.123456","00:15:00.123456","+05:45"]],"target":[[1,"16:15:00.123456","18:30:00.123456"]]}
JSON
```

An empty DM timezone uses UTC. LT uses the configured fixed offset. ZL uses its own offset. This contract covers TIME(6) clocks stored as UTC strings, excluding durations and named zones. Change the last target value to 18:30:00 as a negative control. Exit 1 indicates differences. Empty or duplicate input is invalid. Save the model path and target DDL separately.

For one correlated event, call `diagnose(source, layers, timezone)` with all five snapshots named `source_event`, `pdk`, `engine`, `binding` and `readback`. Project each representation independently into the target UTC clock format before comparing. Keep the raw traces separately. The result identifies the first observed divergence per key and field. Missing layers invalidate diagnosis. A divergence alone does not assign ownership.
