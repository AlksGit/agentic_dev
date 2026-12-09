# Spectra, sampling and resampling

Defaults below are scipy's; check them against the installed version.

## Welch parameters (`scipy.signal.welch`)

- Defaults: periodic Hann window, `nperseg=256`, `noverlap=nperseg//2` (50 %),
  `detrend='constant'` (mean removed per segment), `scaling='density'`, `average='mean'`,
  one-sided for real input.
- Choose `nperseg` from the resolution you need: bin spacing `df = fs / nfft`, with
  `nfft = nperseg` by default. Zero-padding (`nfft > nperseg`) interpolates the plot; it does
  not resolve closer tones.
- More segments mean less variance and coarser resolution: state both. The number of
  averages sets how much the noise floor wobbles.
- 50 % overlap suits Hann; narrower windows need more. `noverlap=0` is Bartlett's method.
- `average='median'` resists short bursts of disturbance; say when you use it.
- Pass `fs`, or the frequencies come out in cycles per sample.

## Scaling: density, spectrum, band power

- `density` gives unit^2/Hz: right for noise; its level does not depend on `nperseg`.
- `spectrum` gives unit^2 per bin: right for reading a tone's power at its peak; with Hann
  the peak still loses up to about 1.4 dB between bins (scalloping).
- Band power = sum of the density bins over the band x `df`. It holds for any window,
  provided the band covers the whole main lobe (a few bins each side).
- The bridge is the equivalent noise bandwidth: `ENBW = fs * sum(w^2) / sum(w)^2`;
  `density = spectrum / ENBW`. Normalised to bins: rectangular 1.0, Hann 1.5, Blackman-Harris
  (4-term) about 2.0, flat-top about 3.8.
- Tone amplitude: flat-top window, `spectrum` scaling, `sqrt` of the peak gives RMS. Or
  integrate the density over the lobe, with any window.
- Noise floor: average the density over bins free of tones; quote it as unit/sqrt(Hz) or
  unit^2/Hz, saying which.

## Leakage and windows

- A finite record smears every tone; the window trades main-lobe width against side-lobe
  height. Hann for general use, flat-top for amplitude, Blackman-Harris for a weak tone near
  a strong one.
- Leakage from a DC offset or a slow drift buries the low bins: detrend first (`'linear'`
  for a drifting baseline).
- Two tones closer than about two bins of the window are one peak: raise `nperseg`.
- Use a log (dB) magnitude axis: a linear one hides everything below the main peak.

## Aliasing

- Content above `fs/2` folds back to `|f - k*fs|` and is indistinguishable from real content
  once sampled. Only an analog filter before the converter prevents it.
- Check the device's anti-alias filter (cut-off, order) against `fs`; a sensor's internal
  filter often depends on its configured rate.
- A tone that moves the wrong way when the source frequency rises is an alias.
- Downsampling digitally needs a low-pass first: `scipy.signal.decimate` (order-8
  Chebyshev I, zero-phase by default; chain calls for factors above 13) or `resample_poly`.

## Clock drift and resampling

- Two devices' sample clocks differ by tens of ppm; over an hour that is a fraction of a
  second, enough to smear a cross-spectrum or misalign events.
- Estimate each rate against one reference (a shared event at both ends, or the host's
  arrival time over the whole run); a fit over a long span beats any local estimate.
- Resample onto a common rate with `resample_poly(x, up, down)` (polyphase, zero-phase FIR,
  Kaiser window by default). `scipy.signal.resample` is FFT-based and assumes a periodic
  signal: the ends wrap.
- `resample_poly` pads with zeros by default: discard the filter length at each end, or set
  `padtype='line'` or `'mean'`.
- Record the ratio and the reference used with the result.

## Sources

- https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html
- https://docs.scipy.org/doc/scipy/tutorial/signal.html
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.decimate.html
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html
- https://holometer.fnal.gov/GH_FFT.pdf (spectrum and spectral density estimation by the
  DFT: window table, ENBW)
