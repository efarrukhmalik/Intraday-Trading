# Replay

`analysis/replay.py` provides replay slices that include only rows up to the selected bar. Tests verify that future rows are excluded. Structure components are designed around confirmed pivots so a replay pass can audit lookahead risk.
