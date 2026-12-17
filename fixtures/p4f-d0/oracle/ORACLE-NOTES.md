# Oracle notes: p4f-d0/counter-int32

`cases.json` was written by hand before the preview ran. Its expected values come from the contracts and
specification documents below, not from preview output. `result.json` records what the preview observed
next to the expected values. Regenerating it never changes `cases.json`.

Scope: Tyr's virtual mapping preview of one typed Int32 solution-tag input (`d0-line1-counter`) mapped
without a transform step to the Int32 member `count` with unit `1`. The binding's temporal policy is
source timestamp, maxAgeMs 5000, maxSkewMs 0, uncertainInput reject, missingInput reject, badInput
propagate, assembly latest. The evaluation instant is fixed at `2026-12-18T00:00:01Z`, and every
supplied sample is 500 ms old. The oracle makes no claim about the Ignition product's value, timing,
history or event script (n.5). Capture scope stays unknown, and there is no final-value equivalence claim.

Comparison: the preview reports a numeric result as a decimal string. The harness accepts it only if it
is an exact integer string, and then compares it as an integer. A refused case expects quality `bad`
and no result.

| case | input | expected | basis |
|---|---|---|---|
| zero | typed "0", good | good, 0, Int32, unit 1 | 0 is inside the Int32 range [-2^31, 2^31-1]. A typed input passes through unchanged when there is no transform step (contracts/2.3.0/mapping-set.schema.json allows transform []). Unit comes from the mapping's outputUnit, which equals the member unit. |
| one | typed "1", good | good, 1 | Same rule as zero. |
| int32-max | typed "2147483647", good | good, 2147483647 | 2^31-1 is the upper Int32 bound and is inclusive. |
| int32-min | typed "-2147483648", good | good, -2147483648 | -2^31 is the lower Int32 bound and is inclusive. |
| missing | no sample for the source | bad, no result | docs/P3-D-TIME-QUALITY.md: missingInput is fixed to reject, so a missing input gives bad/null. |
| bad-quality | typed "5", quality bad | bad, no result | docs/P3-D-TIME-QUALITY.md: badInput is fixed to propagate, so a bad input makes the whole result bad/null. |
| above-int32 | typed "2147483648", good | bad, no result | 2^31 is outside Int32. docs/P3-B-PREVIEW.md: an overflow or range violation gives no result and quality bad. |
| below-int32 | typed "-2147483649", good | bad, no result | -2^31-1 is outside Int32. Same rule as above-int32. |

Typed numeric samples are decimal strings, as docs/P3-B-PREVIEW.md asks for typed values. The sample
envelope `{value, quality, sourceTimestamp, serverTimestamp, sequence}` follows docs/P3-D-TIME-QUALITY.md.
