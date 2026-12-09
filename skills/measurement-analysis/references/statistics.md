# Repeats, A/B comparisons, uncertainty and figures

## Repeats and n

- n counts independent repeats: separate runs, ideally separate setups or days. Samples,
  bins or frames inside one run are correlated; using them as n gives error bars far too
  narrow.
- Technical replicates (the same run analysed twice, the same recording split) check the
  method, not the effect.
- Plan n from the smallest effect that matters and the spread of the reference pair:
  roughly `n per arm = 2 * ((z_a + z_b) * sd / effect)^2` (about `16 * (sd/effect)^2` for 5 %
  significance and 80 % power). Three repeats detect only large effects.
- Decide the number of runs and the stopping rule before looking at results; adding runs
  until the difference looks significant inflates false positives.

## Comparing A and B

- Interleave (ABAB or randomised order), never all A then all B: warm-up, drift and battery
  state then masquerade as the effect.
- Report the difference with its confidence interval, not only a p-value: the interval says
  whether the effect is large enough to matter.
- Two independent groups: Welch's t (unequal variances, Welch-Satterthwaite degrees of
  freedom) is the safe default; `scipy.stats.ttest_ind(a, b, equal_var=False)`.
- Paired runs (same unit, same conditions, A then B): analyse the per-pair differences; it
  removes the unit-to-unit spread.
- Few runs or a skewed metric (latency tails): bootstrap the difference
  (`scipy.stats.bootstrap`) or compare medians, and say so.
- Many metrics compared at once: some cross the threshold by chance. Name the primary
  metric beforehand.
- No effect detected is not proof of no effect: give the interval, it bounds what was ruled
  out.

## Uncertainty (GUM basics)

- Standard uncertainty `u`: an uncertainty expressed as a standard deviation.
- Type A: evaluated statistically from repeated observations; for a mean of n readings,
  `u = s / sqrt(n)`, with n - 1 degrees of freedom.
- Type B: evaluated by other means (datasheet accuracy, calibration certificate, resolution).
  A bound `+-a` with no other information is a rectangular distribution: `u = a / sqrt(3)`.
  A display resolution `r` gives `a = r/2`.
- Combined `u_c`: root-sum-of-squares of each input's `u` times its sensitivity coefficient
  (partial derivative), plus covariance terms when inputs are correlated (same instrument,
  same reference). For products and ratios, combine relative uncertainties.
- Expanded `U = k * u_c`: `k = 2` gives about 95 % coverage and `k = 3` more than 99 %, if
  the result is near-normal and `u_c` is reliable. With few degrees of freedom use a
  Student-t factor instead of 2.
- Report `y = value +- U (k = 2)` with the unit, and list the main contributions; one or two
  significant digits for the uncertainty, the value rounded to match.
- A specification limit is met only if the value plus its uncertainty stays inside it; say
  how a result within `U` of the limit is judged.

## Figures

- Axis labels with quantity and unit; ticks readable at the size the figure is shown.
- Say what error bars are (SD, SE, CI and its level) and give n in the caption or legend.
  SD shows spread, SE and CI show precision of the mean: they answer different questions.
- Show the individual runs as points beside the summary when n is small.
- Figures compared side by side share axes limits and scales; never let each autoscale.
- Spectra: log frequency or log magnitude (dB) axis as the content spans decades; label the
  scaling (unit^2/Hz or unit/sqrt(Hz)) and the resolution bandwidth.
- Time series: plot against measured time, mark gaps instead of joining across them.
- Distinguishable by more than colour (markers, line styles): figures get printed in grey
  and read by colour-blind people.
- Write the parameters, data source, commit and date into the figure or its file name.

## Sources

- https://physics.nist.gov/cuu/Uncertainty/basic.html
- https://physics.nist.gov/cuu/Uncertainty/typeb.html
- https://physics.nist.gov/cuu/Uncertainty/combination.html
- https://physics.nist.gov/cuu/Uncertainty/coverage.html
- https://www.bipm.org/en/committees/jc/jcgm/publications (JCGM 100, the GUM)
- https://www.itl.nist.gov/div898/handbook/eda/section3/eda353.htm
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html
- https://pmc.ncbi.nlm.nih.gov/articles/PMC2064100/ (error bars: what they show, what n is)
