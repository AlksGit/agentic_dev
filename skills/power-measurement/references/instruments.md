# Current instruments and their limits

Figures below are from the makers' documents at the time of writing; check the manual of the
unit and firmware on the bench before relying on one.

## Choosing

- List what the budget needs: lowest current to resolve (sleep), highest peak (radio TX,
  inrush), shortest state to see (a wake-up, a radio event), supply voltage range.
- An instrument fits when its lowest range resolves the sleep current to about 10 %, its top
  range holds the peak without saturating, and its sample rate gives several samples in the
  shortest state.
- Prefer one that also logs digital inputs or UART on the same time base: states are then
  named by the firmware, not guessed.

## Example instruments (as documented by their makers)

| Instrument | Range | Sampling | Burden / supply | Sync |
|---|---|---|---|---|
| Nordic PPK2 | about 200 nA (overview says 500 nA) to 1 A, 5 auto ranges, resolution to 0.2 µA, average accuracy better than ±20 % | 100 kS/s | source mode 0.8–5.0 V; above 400 mA a second USB supply of at least 1 A | 8 digital inputs |
| Joulescope JS220 | 6 shunts, 0.01 Ω to 1111 Ω | 2 MS/s at 16 bits, 1 MS/s delivered; bandwidth about 310 kHz | 25 mV typical, 35 mV max at 1 A; shunt drop held to about ±20 mV | general-purpose inputs |
| Otii (Qoitech) | source and measure | depends on model | source mode, battery emulation from a measured profile | UART log and GPIO on the trace |

## Source meter or ammeter

- Source-meter mode: the analyser supplies the target and regulates after its own shunt, so the
  burden voltage does not reach the target. Use it whenever the target can run from it.
- Ammeter mode: the target keeps its own supply and the meter is in series; the burden voltage
  is subtracted from what the target sees. On the PPK2 the external voltage passes unregulated
  and must stay within 0.8–5.0 V.
- Nordic recommends a lab supply rather than USB power for the external source, for accuracy.

## Burden voltage

- A meter in series drops voltage proportional to current on a given range. Example from a
  handheld meter: 1.8 mV/mA on a 400 mA range, so 100 mA from 3 V drops 0.18 V (6 %) and the
  true current, about 106 mA without the meter, reads 100 mA.
- Compare the worst-case drop with the target's minimum supply: a radio peak through a high
  range resistor can brown the target out, and the "bug" is the meter.
- Multimeters switch range more slowly than the load changes: they also lose or distort duty
  cycles. Use them for a steady state only.

## Range switching

- Auto-ranging analysers change shunts as current changes. A good one switches in about a
  microsecond with no gap (the JS220 connects the new shunt before releasing the old one,
  0.8 µs typical).
- The switch must be faster than the target's capacitance can hold the voltage: t = C·ΔV/ΔI
  (10 µF, 3 % of 3.3 V, a 1 A step: about 1 µs).
- Switching injects charge: a spike of a few hundred nanoseconds can appear on the trace; the
  target's own capacitors also draw a real current that averages out. Do not read either as a
  firmware event.
- On overcurrent an analyser may jump to its top range and lose resolution; a device that
  never exceeds a known peak can have its maximum range capped, as long as nothing exceeds it.
- With wake-ups closer than about 100 ms, Nordic reports the PPK2 idle reading too low
  (668 nA shown for about 3 µA real): measure sleep with wake-ups spaced out, or on a fixed
  range.

## Sample rate and peaks

- A short event shorter than the sample period is missed or smeared; its charge, not its peak,
  is what the average needs. Read the charge (µC) of an event from the integrated trace.
- The power-on peak is mostly capacitor charging: with a slower supply ramp the peak falls
  (Nordic example: 47 mA with a 1 ms ramp, 9.5 mA with 10 ms) while the charge stays the
  same. Do not size the battery on it, nor mistake it for boot current.

## Shunt and scope

- Size the shunt for the drop accepted at the peak (often under 1–2 % of the supply); the
  sleep current then gives microvolts, below most scope and amplifier floors.
- A current-sense amplifier's input offset sets the smallest shunt: with 100 µV offset and a
  10 mA signal, the shunt cannot be much under 10 mΩ.
- Measure differentially (a differential probe or a sense amplifier); a single-ended probe
  grounded on the wrong side of the shunt shorts it or adds a ground loop.
- State the probe's bandwidth limit and the amplifier's gain and offset with the result.

## Setup validation

- Validate the chain on a known state first: a controller in its documented off state (for
  example a system-off mode with no RAM retention) should read near its datasheet value
  (about 1 µA or less for small radio SoCs). A higher floor is the setup.
- A floor above expectation between events is leakage: 3 µA extra at 3 V is about a 1 MΩ path
  (a pull-up, a divider, a floating input). A floating input can drift to over 100 µA.
- Disconnect the debugger: the debug port leaks and can keep the core out of deep sleep.
- Example firmware often enables UART logging, LEDs and full RAM retention: strip them before
  measuring a figure for the product.
- Keep the instrument's wires short and twisted in pairs; keep instruments about one
  wavelength from a radio under test (about 12 cm at 2.4 GHz).
- Zero the instrument with nothing connected and record the offset.

## Sources

- https://docs.nordicsemi.com/r/bundle/ug_ppk2/page/ug/ppk/ppk_user_guide_intro.html
- https://docs.nordicsemi.com/r/bundle/ug_ppk2/page/ug/ppk/ppk_power_supply.html
- https://docs.nordicsemi.com/r/bundle/ug_ppk2/page/ug/ppk/measure_current_ampere_meter.html
- https://academy.nordicsemi.com/courses/designing-low-power-bluetooth-le-products/lessons/lesson-3-tools-and-best-practices-for-power-measurement/topic/measurement-setup-validation-and-error-mitigation/
- https://assets.testequity.com/te1/Documents/pdf/joulescope/Joulescope_JS220_Users_Guide-v1_9_0125.pdf
- https://docs.qoitech.com/en/use-cases/battery-emulation
- https://www.fluke.com/en-us/learn/blog/electrical/can-you-live-with-the-burden
- https://ti.com/lit/pdf/sszt799 (shunt sizing against amplifier offset; not re-read)
