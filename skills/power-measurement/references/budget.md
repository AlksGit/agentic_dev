# Power budget and battery life

## The budget table

One row per state, one table per operating mode (stored, deployed, active use):

| State | Current (datasheet, typ / max) | Current (measured) | Duration per event | Events per cycle | Charge per cycle |
|---|---|---|---|---|---|
| Deep sleep (RTC on, RAM retained) | 2.5 / 6 µA | | rest of cycle | 1 | |
| Sensor read | 0.9 / 1.5 mA | | 4 ms | 60 | |
| Radio advertising event | 6 mA peak, 15 µC per event | | 3 ms | 60 | |
| Battery report | ... | | ... | 1 | |

The numbers above are invented to show the form. Rules for filling it:

- Charge per cycle = current × duration × events. Average current = Σ charge / cycle length.
  The deep-sleep row takes the remaining time of the cycle.
- Prefer charge per event (µC) for short events: read it from the analyser's integrated trace,
  which includes the wake-up and settling tails a current × duration product misses.
- Add rows for the board, not only the controller: regulator quiescent current, pull-ups,
  dividers on a battery sense line (a 1 MΩ divider on 3 V is 3 µA, always), sensors in standby,
  a level shifter, an LED, self-discharge of the cell.
- Use the datasheet values at the board's supply voltage and the worst specified temperature
  for the maximum column.
- Keep the table as a script or a sheet beside the task; the report quotes its output.
- When a measured row differs from its datasheet row by more than about 2×, write why before
  moving on (a part not in its low-power mode, a floating pin, a leaking path).

## From average current to life

- Life (hours) = usable capacity (mAh) / average current (mA). Convert to days or years only at
  the end.
- Usable capacity = rated capacity × derating for: the load profile (pulses, average current),
  the temperature range, the device's cutoff voltage, and ageing over the target life.
- Subtract or add self-discharge as a constant current over the life.
- Give a range, not a single figure: typical currents with nominal derating, and maximum
  currents with worst derating.
- State what the estimate excludes (storage before deployment, rare events, firmware updates).

## Battery effects

- Rated capacity is measured under a specific light, steady load to a specific end voltage;
  the device's own load and cutoff decide what it gets. Use the cell maker's discharge curves
  at the device's load and temperature.
- Cells of the same type vary between makers; one evaluation of small coin cells found some
  delivering about half their rated capacity under pulsed loads.
- High-impedance cells (lithium coin cells): internal resistance rises as the cell drains, so
  the voltage under the peak falls first. End of life is when the peak drags the voltage below
  the device's minimum, long before the open-circuit voltage drops. A bulk capacitor in
  parallel can supply the peak and recover part of that capacity on weak cells.
- For such cells the average current matters more than the peak; a peak limit alone does not
  give a life.
- Cold raises internal resistance and lowers usable capacity; heat raises leakage of the
  electronics and self-discharge. Measure or derate at both ends of the range.
- Battery voltage is a poor proxy for charge left: it is non-linear and shifts with temperature
  and load. A fuel estimate needs separate charge and discharge curves, voltage sampled away
  from high-current events and averaged.

## Checking the estimate

- Replay the measured cycle on a battery emulator, or a profiled cell model, to find the point
  where the device resets; use that capacity, not the rated one.
- An accelerated test (a shorter cycle with the same events) checks the arithmetic, not the
  battery: the cell does not age the same way.
- Only a full discharge in the field profile proves a life; until then the figure is an
  estimate and is reported as one.
- In the field, report the change in charge per interval with the firmware version; leave out
  charging periods.
- A debug build changes the answer: in one published comparison, leaving a UART console on
  took an estimate from years to days. Gate such features behind build options and include a
  current check in the test plan.

## Sources

- https://www.ti.com/lit/pdf/swra349
- https://docs.qoitech.com/en/use-cases/battery-emulation
- https://interrupt.memfault.com/blog/monitoring-battery-life
- https://www.digikey.com/en/blog/uart-for-embedded-device-debugging
- https://academy.nordicsemi.com/courses/designing-low-power-bluetooth-le-products/lessons/lesson-3-tools-and-best-practices-for-power-measurement/topic/measurement-setup-validation-and-error-mitigation/
