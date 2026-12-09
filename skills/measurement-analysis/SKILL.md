---
name: measurement-analysis
description: Domain knowledge for measuring and analysing recorded data (sensor recordings, sample rates, spectra, ratios, throughput and latency figures, A/B comparisons) and for tools that produce figures from them. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing analysis code, framing a measurement task or reviewing a measured claim.
---

# Measurement and analysis

A number in a report is a claim. This skill holds how to make it trustworthy, for any project.

## Before measuring

- Compute what is needed beforehand: the smallest effect to detect, the run length and the
  number of repeats that detect it. Calculated, not hoped.
- A control runs at the same time as what it controls for, under the same conditions.
- Take a reference pair with nothing changed: it gives the noise of the method itself.
- Write down the setup (build, configuration, wiring, date) with the result.

## The data

- Measure the sample rate from the recording, never trust the nominal one. Count whole
  seconds that have both neighbours; dividing by the span is fooled by gaps.
- Build time axes from sample index and measured rate, never from coarse timestamps.
- Refuse a recording with holes (a share missing, a second more than half empty, a rate far
  from nominal). A flag may force the analysis, and then labels the output "unreliable".
- Bound queries by default (the last hour); an unbounded one pulls millions of rows.
- Order records by arrival, not by device clocks, which drift; clamp impossible dates.

## The analysis

- Spectra: average (Welch), state window and resolution; integrate a peak over a band rather
  than reading one bin, which drifts.
- Only compute a ratio where both signals are above their noise floor: noise over noise draws a
  convincing line at 1.
- Report the spread within a run and across runs, not only a mean.
- A checker is written from the format's specification, independent of the code it checks:
  reusing the decoder only shows it agrees with itself.
- A self-test feeds signals of known content through the real code path; keep the old faulty
  method beside it as a regression check.

## Reporting

- Every figure carries what is needed to judge it (rate, window, floors, run length, verdict):
  images travel without their console.
- A result goes in the criterion it proves, with the number, the threshold, the date and the
  commit. An ambiguous criterion: write how it was interpreted.
- A test that only proves the test machinery is named as such, so it is not read as coverage.
- Say what is still unmeasured (a cost, a side effect) instead of leaving it out.
- Write the analysis to a file the day it is made.

## Demander

- The threshold or the effect size that decides, when the task does not state it.
- Dropping data as outliers.
- Changing the method between a baseline and a comparison.

## Refus automatique

- A nominal sample rate assumed, or a time axis from coarse timestamps.
- An analysis of a gappy recording presented as reliable.
- A ratio drawn below the noise floor; a single-bin peak reading.
- A checker that reuses the code under check.
- A figure without its parameters; a measured claim without number, threshold and commit.
- A comparison without a control or a reference run.
