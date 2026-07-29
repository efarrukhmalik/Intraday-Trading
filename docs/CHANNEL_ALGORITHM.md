# Channel Algorithm

The channel engine detects confirmed pivots with left/right confirmation windows. Pivot points are not usable until `confirmed_at_index`, which avoids lookahead during replay.

A parallel channel is drawn only when there is enough pivot structure. It records direction, width, quality, score, and rejection reason. Up channels render green, down channels render red, and flat channels render blue.
