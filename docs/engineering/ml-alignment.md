# Automatic alignment: how it would be judged

**State: BLOCKED (G-01).** Nothing was installed, trained or measured. LyriTTY offers tapping and clearly labelled estimates instead.

## Why it is not simply added
An aligner that is wrong by 300 ms on one line in five costs more time to repair than tapping the song. That can only be known by measuring, and measuring needs recordings we may use together with word times made by hand.

## Test set needed
- At least 20 excerpts of 30 to 60 s, half English and half Brazilian Portuguese, with written permission for this use.
- Sung, rapped and spoken; with and without dense accompaniment; one instrumental gap.
- Word starts marked by hand twice, by different people. Their disagreement is the best result any tool can be asked for.
- Kept outside Git.

## Measurements
- Word start error: median, 90th percentile, share within 100 ms and within 300 ms.
- Lines completely misplaced.
- Minutes a person needs to correct the result, compared with tapping from nothing. **This decides.**
- Download size, memory and time on a computer without a graphics card.

## Adoption rule
Adopt only if correcting takes less than half the time of tapping in both languages, the model licence allows it, and everything runs on the user's computer. It would be an optional extra, its times marked as estimated until someone confirms them.
