# Danfoss Ally Coordinator

[![Lint](https://github.com/k3mpaxl/danfoss-ally-coordinator/actions/workflows/lint.yml/badge.svg)](https://github.com/k3mpaxl/danfoss-ally-coordinator/actions/workflows/lint.yml)
[![Validate](https://github.com/k3mpaxl/danfoss-ally-coordinator/actions/workflows/validate.yml/badge.svg)](https://github.com/k3mpaxl/danfoss-ally-coordinator/actions/workflows/validate.yml)

### Danfoss Ally + ZHA? This integration is a must.

Run your Danfoss Ally radiator thermostats on ZHA **the way Danfoss designed them – without the Danfoss gateway.**

Everything is found by area and set up in the UI. Works with the Danfoss Ally eTRV (`eTRV0100`, `eTRV0101`, `eTRV0103`) and its Hive (`TRV001`, `TRV003`) and Popp (`eT093WRO`, `eT093WRG`) versions. CI runs against Home Assistant 2026.12.

![Sources are found by area](docs/images/auto-discovery.svg)

## Features

- **Room temperature from your own thermometers** – median of all sensors in the room, written to every valve on Danfoss's cadence
- **Window state** – any open contact in the room tells all valves
- **One target per room** – turn one valve, the others follow
- **Shared load** (optional) – valves in one room balance their load
- **Clock and summer time** kept right
- **Adaptation run** only when the heating can serve it
- **Valve exercise** staggered, so not all valves move at once
- **Boiler link** – tell the valves when heat is available (e.g. from an ECL Comfort 310)
- **House overview** – does any room need heat? Radiators and floor heating apart
- **Calibration** – one-shot offset from the measured room gap
- **Safe by default** – nothing is written until you switch synchronization on

## Why you need it

ZHA alone gives you the datapoints, but nothing drives them. A valve on ZHA alone:

- ❌ regulates on its own sensor next to the radiator, not on the room
- ❌ does not know whether a window is open
- ❌ runs on a clock that is unset or wrong, without summer time
- ❌ starts its nightly adaptation even when the boiler is off – and fails
- ❌ does not know that its neighbour in the same room exists

With the coordinator:

- ✅ the room temperature decides, from sensors you already have
- ✅ windows, targets, clock, adaptation run and load follow one plan per room
- ✅ no unnecessary Zigbee traffic: values are sent on change or when Danfoss requires a refresh

Based on Danfoss's [Feature Catalogue](https://assets.danfoss.com/documents/latest/602270/AU417130778872en-000201.pdf), which assigns exactly these duties to the gateway (datapoints as in [Zigbee2MQTT](https://www.zigbee2mqtt.io/devices/014G2461.html)). Details: [Datapoints: ZHA alone vs. with the coordinator](#datapoints-zha-alone-vs-with-the-coordinator).

## Screenshots

Screenshots of a German Home Assistant; room names other than the office are replaced.

| | |
| :--- | :--- |
| **Setup:** select the areas to coordinate and set the options (gear icon on the integration). | ![Setup dialog](docs/images/setup-dialog.png) |
| **Room device:** room temperature, number of valid sources, each valve's deviation, and one switch per source. | ![Room device](docs/images/room-device.png) |
| **Room temperature** with its history. | ![Room temperature](docs/images/room-temperature.jpg) |
| **House device:** whether any room needs heat, radiators and floor heating apart, highest valve demand. | ![House device](docs/images/house-device.png) |

## Supported devices

| Device | Zigbee model | Status |
| :--- | :--- | :--- |
| Danfoss Ally eTRV (014G2461), newer hardware | `eTRV0103` | tested by the maintainer |
| Danfoss Ally eTRV (014G2461), earlier hardware | `eTRV0100` | reported working ([#1](https://github.com/k3mpaxl/danfoss-ally-coordinator/issues/1)) |
| Danfoss Ally eTRV (014G2461) | `eTRV0101` | accepted, same quirk, not yet reported |
| Hive-branded Ally valve | `TRV001`, `TRV003` | same quirk and entities, not yet reported |
| Popp-branded Ally valve | `eT093WRO`, `eT093WRG` | same quirk and entities, not yet reported |

Temperature sensors and window contacts can come from **any** Home Assistant integration.

## Quick start

1. In HACS, add `https://github.com/k3mpaxl/danfoss-ally-coordinator` as a custom repository of category **Integration**.
2. Install **Danfoss Ally Coordinator**, then restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**, select the areas, and turn on **Enable Zigbee synchronization** when the discovered sources look right.

Manual install: copy `custom_components/danfoss_ally_coordinator` into `/config/custom_components/` and restart.

### Requirements

- Home Assistant with ZHA (CI: 2026.12; in daily use on 2026.11)
- Danfoss Ally valves (order no. 014G2461) and their Hive and Popp versions, paired to ZHA with **ZHA's built-in Danfoss quirk** (`zhaquirks.danfoss.thermostat`). Supported: `eTRV0100`, `eTRV0101`, `eTRV0103` (Danfoss), `TRV001`, `TRV003` (Hive) and `eT093WRO`, `eT093WRG` (Popp). The Danfoss model name follows the hardware revision: `eTRV0100` is the earlier microcontroller revision, `eTRV0103` the newer one (serial number with a `G` in front), and Danfoss states that radio software and behaviour are the same ([Danfoss notice](https://assets.danfoss.com/documents/latest/239337/AB444052258856cs-CZ0101.pdf), in Czech). No custom quirk is needed; everything the integration uses comes from the entities ZHA creates itself.
- **Tested on `eTRV0103` only**, the maintainer's own valves. A user reported `eTRV0100` working ([#1](https://github.com/k3mpaxl/danfoss-ally-coordinator/issues/1)). The other models are accepted because ZHA's quirk handles them with the same clusters, but nobody has reported them yet – please open an issue with your experience.
- Correct HA area assignments for each valve, temperature sensor and opening contact

### Coming from the former overlay quirk

Earlier versions shipped an optional ZHA overlay (`danfoss_ally_optimized.py`). It has been removed: it added only display entities and a slow-setpoint input, and it replaced ZHA's own clusters. If you installed it, delete `/config/zha_custom_quirks/danfoss_ally_optimized.py` (keep `custom_quirks_path` only if other custom quirks remain there) and restart. ZHA then applies its built-in Danfoss quirk again; entity IDs of the regular entities stay the same. Remove the overlay's leftover entities, now shown as *not provided*: *Scheduled heating setpoint*, *Programming operation mode*, *Status externes Raumthermometer*, *Ventilübungszeit*, *Status der Raumlastverteilung*, *Absolute maximum heating setpoint* and *Danfoss system status*.

## How it works

![Target temperature sync between two valves](docs/images/setpoint-sync.svg)

Each valve can only talk about *itself*. This integration is the messenger:

- finds the room's thermometers and window contacts by **Home Assistant area**
- combines the room temperature and the window signal
- passes both to every valve in the room, at the pace each valve's mode requires
- shows room temperature, valid sensor count, window state and per-valve diagnostics in HA

ZHA's *Prioritize external temperature sensor* switch is Danfoss's **covered-radiator mode** (`0x4016`): the valve then regulates on the external room temperature instead of its own sensor.

## Operation

- **Discovery:** every ZHA device with a supported manufacturer and model (`Danfoss`: `eTRV0100`, `eTRV0101`, `eTRV0103`, `TRV001`, `TRV003`; `D5X84YU` (Popp): `eT093WRO`, `eT093WRG`) and a climate entity is found by its device, not by individual entities. Room membership comes from the entity/device/area registries, never from names. The area selector shows `TRV` (valves), `T` (temperature candidates) and `W` (contacts) counts.
- **Valves without control entities:** ZHA sometimes marks a valve's Danfoss attributes as unsupported during pairing and then does not create the *external temperature sensor* or *external window sensor* entity. Such a valve is counted as `⚠` in the area selector, listed in the room's `incomplete_valves` attribute and reported under **Settings → Repairs**; it is never written. Fix: enable the entity if it is disabled, otherwise **ZHA → device → ⋮ → Reconfigure** and restart Home Assistant.
- **After a Home Assistant restart:** the Zigbee mesh re-forms and sleepy valves check in over several minutes, so no valve is written during a start-up delay (default **10 min**, option; the mean sensor shows `writes_resume_at`). Whenever ZHA reports a valve as unavailable, it is skipped and retried in the next round (`online: false` in the `valves` attribute).
- **Room temperature:** temperature sensors in the area, excluding the valves' own entities and ZHA `device_temperature` diagnostics. Unavailable, non-numeric and unsupported-unit readings are dropped; °F is converted. The remaining readings are combined by **median** (default; a single outlier such as a sensor near the radiator does not pull the value) or **mean** (option). A sensor counts as long as Home Assistant reports it as available, however long its temperature has stayed the same: Zigbee sensors only report changes, and ZHA marks a silent device `unavailable` itself (its keep-alive timeout). Optionally (**Configure → Hint when a sensor stays silent**, default off) a hint appears under **Settings → Repairs** when an available sensor has sent no temperature for longer than the silence limit (default **120 min**, 15–720 min); the value still counts.
- **Window contacts:** `window`, `opening` and `door` binary sensors. Any available `on` contact opens the room. Unavailable contacts are ignored; if *no* contact is available, the state is unknown and nothing is written.
- **Which sources a room uses:** each room device (*Danfoss Ally – Room*) has one **source switch** per discovered sensor and contact under *Configuration*. On = used, off = ignored; the change applies immediately without reloading. The icon shows the status (used, ignored, or unusable because unavailable/unsupported unit). The mean sensor's `sources` attribute and the window sensor's `contacts` attribute list every source with its status (and value). The same ignore list is editable under **Configure → Ignored sources**. To add a sensor from elsewhere, assign it to the room's area.
- **Write cadence:** each valve's covered-radiator switch selects the cadence (see table). The mean sensor's `valves` attribute shows each valve's mode, reachability, active error bits from ZHA's *software error* sensor (for example `Invalid_clock_information` after the valve lost its time) and last confirmed write.
- **Room switches** (on the room device, rooms with two or more valves):
  - *Synchronize target temperature* (on by default): after a valve's target has settled for 3 s, the other valves in the room get it, limited to each valve's own min/max setpoint. The integration's own writes are recognised and never start another round. A valve in the middle of an adaptation run is left alone, because a setpoint command would cancel the run (catalogue §1.6). Existing differences are not changed until the next change.
  - *Load balancing* (off by default): see the table above. Its attributes show each valve's load estimate and the last mean sent.
- **Valve window sharing (optional, off by default):** requires window writeback. A valve's own `Open` report closes all valves in the area; `External` (the shared signal) is never treated as a new detection, and an unknown report never means closed.
- **Local sensor calibration (explicit action only):** ZHA's `local_temperature_calibration` number is the valve's **configured offset**; the coordinator's per-valve *temperature gap* sensor is *room mean − valve reading*. The `danfoss_ally_coordinator.calibrate_local_sensor` action writes `old offset + gap`, rounded to 0.1 °C and limited to the number entity's range, and returns the values used. The gap sensor shows a value whenever the room has a mean and Home Assistant reports the valve as available, however long the valve's temperature has stayed the same (ZHA drops unchanged reports and marks a silent valve unavailable itself). The action needs the same, and it waits for a *new* valve reading after each write, because the valve's reading still carries the old offset until it reports again. It is refused in covered-radiator mode, where the local sensor does not control the valve. With external temperature sync on an exposed radiator, the valve already applies its own adaptive offset; calibration matters mostly without sync.
- **House demand (signals only):** a *Danfoss Ally – House* device keeps the two systems apart. *Radiators:* the highest PI heating demand of the valves (%) and whether any valve reports *heat required*. *Floor heating (optional):* whether a thermostat added under **Configure → Additional demand sources** is *heating*. *Together:* whether any room needs heat, and how many and which rooms – each with its source, e.g. `Büro (radiator 45 %)`, `Bad (floor heating)`. Nothing is switched by these sensors. A valve in its adaptation run is left out: it moves on its own then (15–20 % PI even at a 5 °C setpoint), so its demand says nothing about the room. The rooms sensor lists such rooms under `adapting_rooms`; when every valve is adapting, the radiator demand is unknown.
- **Rooms that are no longer coordinated:** deselecting a room, or replacing its area (a new area ID after renaming it), removes its room device and entities at the next start. A room device can also be deleted by hand once its room is no longer selected.
- **Diagnostics:** **Download diagnostics** on the integration exports configuration, discovered rooms (including incomplete valves), source status, valve modes, errors and the last confirmed writes.

## Safety

### Configuration toggles

The Config Flow and Options Flow expose a **master synchronization** toggle plus temperature writeback, window writeback, valve-window sharing and the room-temperature method. Master synchronization and valve-window sharing default to **off**; nothing is written while master synchronization is off, including setpoint sync and load balancing. With synchronization off, the integration calculates and displays everything but writes nothing. No valve is written before Home Assistant has fully started.

The integration never changes covered-radiator mode, heating-system mode, frost protection or contacts. It changes setpoints only through the per-room target synchronization. It enables load balancing only when you switch it on for a room with multiple valves, and disables it automatically if fewer than two supported valves remain. The old `prioritize_external_sensor` option, which wrongly toggled covered-radiator mode, is ignored. `danfoss_ally_coordinator.refresh` rediscovers sources and evaluates them; it writes only if synchronization is enabled. Calibration is a separate, explicit one-valve action.

Writes are serialized, suppressed when unchanged, and recorded as successful only after the target entity reports the requested value; the successful-write history survives restarts.

A valve that answers no write (ZHA: "device did not respond") is paused for 5 minutes, doubling up to one hour, so its timeouts cannot hold up the other rooms; the pause ends as soon as the valve answers a write. Diagnostics show `paused_until` per valve and `unresponsive_valves` per room. Setpoint sync between a room's valves runs on its own and never waits for writes to other rooms.

### Controlled window-signal test

Only when you explicitly want a live test: choose **one** valve, turn on its external-window switch, wait for the entity state, turn it off again, and confirm the final `off` state and room aggregate. A ZHA switch may acknowledge a service call before its entity state updates.

## Datapoints: ZHA alone vs. with the coordinator

All datapoints of the eTRV as listed by [Zigbee2MQTT](https://www.zigbee2mqtt.io/devices/014G2461.html) and specified in the Danfoss [Feature Catalogue](https://assets.danfoss.com/documents/latest/602270/AU417130778872en-000201.pdf). *ZHA* means the entity ZHA's built-in quirk creates; *coordinator* means what this integration does with it.

| Datapoint (Z2M name) | Catalogue | ZHA alone | With the coordinator |
| :--- | :--- | :--- | :--- |
| `occupied_heating_setpoint`, `setpoint_change_source` | §2.1 | target per valve | kept equal across the valves of a room; never during an adaptation run |
| `external_measured_room_sensor` | §2.3/§2.4 | number, stays at −80 (off) | room median/mean written on the catalogue cadence (30 min/2 h 45 exposed, 5/25 min covered) |
| `radiator_covered` | §2.4 | switch | read to pick the write cadence |
| `window_open_external` | §3.3 | switch | set from the room's contacts |
| `window_open_internal`, `window_open_feature` | §3.3 | sensor / switch | one valve's own detection optionally shared with the room |
| `load_estimate`, `load_room_mean`, `load_balancing_enable` | §2.2 | sensor / number / switch | room mean calculated and sent every 15 min; released (−8000) when off |
| `heat_available` | §2.7 | switch, never set | forwarded from the heating system (e.g. ECL Comfort 310), re-sent every 3 h |
| `heat_required`, `pi_heating_demand` | §2.7 | per valve | combined into house demand sensors (with floor heating) |
| `adaptation_run_status`, `adaptation_run_control`, `adaptation_run_settings` | §1.6 | nightly run, also without heat | nightly run off; started once heat is available, only where the characteristic is missing |
| `trigger_time`, `day_of_week` (exercise) | §3.7 | per valve | one day for all valves, staggered by 10 min |
| Time cluster (time, time zone, DST) | §1.2 | written once at pairing, no summer time | all six attributes weekly and after *Invalid clock information* |
| `system_status_code` (SW error code) | §1.5 | sensor | shown per valve; a lost clock triggers the time sync |
| `local_temperature`, `running_state`, `battery` | – | sensors | used for diagnostics and availability |
| `algorithm_scale_factor`, `keypad_lockout`, `max_heat_setpoint_limit`, `min_heat_setpoint_limit` | §3.8, §3.5, §3.4 | per valve | respected (setpoint sync stays inside each valve's limits); set them per valve |
| `regulation_setpoint_offset`, local temperature calibration | §2.5/§2.6 | per valve | optional one-shot calibration action from the measured room gap |
| `mounted_mode_*`, `thermostat_orientation`, `viewing_direction` | §1.7, §1.4, §1.3 | per valve | installation settings – not touched |
| `programming_operation_mode`, `occupied_heating_setpoint_scheduled`, `preheat_status`, `preheat_time` | §3.1/§3.2 | per valve | schedules and pre-heat stay with the valve or Home Assistant – not managed |

### Compared with Danfoss's Feature Catalogue

Checked against Danfoss, [*Feature Catalogue Ally electronic Radiator Thermostat (eTRV)*](https://assets.danfoss.com/documents/latest/602270/AU417130778872en-000201.pdf), document `AU417130778872en-000201` (June 2022). The table describes **only the implemented subset**, not gateway equivalence.

| Catalogue feature | What this installation provides |
| :--- | :--- |
| §2.3 external room sensor, exposed radiator (`0x4015`) | **Integration:** mean of fresh sensors in the *same area*, written to each valve's external-temperature number. The valve derives its own adaptive offset. Writes at most every 30 min for a change ≥ 0.1 °C and refreshes after 2 h 45 min, inside the catalogue's 3-hour timeout. |
| §2.4 external room sensor, covered radiator (`0x4015` + `0x4016`) | **Integration:** when a valve's covered-radiator switch is on, the same mean is written at most every 5 min for a change ≥ 0.1 °C and refreshed after 25 min, inside the catalogue's 35-minute timeout. The integration only **reads** the mode; you choose it per valve. If room sensors fail, nothing stale is written and the valve returns to its own sensor when the value times out. |
| §3.3 window open (`0x4003`) | **Integration:** any available open contact in the area opens the room; optionally, a valve's own `Open` detection is shared with the other valves and released once no valve reports a local opening (catalogue deactivation rule). In covered-radiator mode the valve's own detection is disabled by Danfoss. |
| §2.1 setpoints | **Integration, per room (on by default):** when one valve's target changes — at the dial, from HA, an automation or a valve schedule — the other valves in the area get the same target (ZHA sends it as a user-interaction setpoint command). |
| Local temperature offset (`0x0010`) | **Optional, one-shot action:** set one valve's offset from the measured room gap; see *Operation*. |
| §2.2 load balancing (`0x404A`, `0x4040`, `0x4032`) | **Integration, per room (off by default), rooms with ≥ 2 valves:** averages the valves' own load estimates (discarding values below −500 and older than 90 min) and sends the mean to every valve every 15 min. Turning it off clears the mean (−8000) and switches off each valve's load-balancing mode. If a room has fewer than two supported valves, any saved room opt-in and active load-balancing mode on its remaining valve are automatically turned off. The catalogue recommends it for rooms with several covered radiators. |
| §3.2 adaptive preheat | **Not implemented** (needs a schedule in the valves). |
| §1.6 adaptation run (`0x404C`, `0x404D`, `0x404E`) | **Integration, optional (on by default, needs a heat source):** the valves' own nightly run is switched off; the coordinator starts the run once the heat source has reported heat for 30 min – only on valves that have not found their valve characteristic and are not running one, at most once a day. Without heat the run cannot succeed (catalogue: "the heating must be on"). |
| §3.7 valve exercise (`0x4010`, `0x4011`) | **Integration, optional (on by default):** every coordinated valve gets the same exercise day (default Wednesday), staggered by 10 min from the start time (default 10:00), so they do not all move at night or at once. Written only when a valve differs. |
| §1.2 time/DST | **Integration:** writes all six Time cluster attributes (time, status `0x02`, standard time zone, DST start/end of the current year, DST shift – from Home Assistant's time zone) weekly and at once when a valve reports *Invalid clock information*. ZHA's quirk only writes time, status and a time zone on binding. |
| §3.1 weekly schedules | **Not managed.** |
| §2.7 boiler integration (`0x4030` HeatAvailable) | **Integration, optional:** pick a binary sensor that is on while the heating system supplies heat (for example the [ECL Comfort 310](https://github.com/k3mpaxl/ecl310-hacs) integration's *Heat available*). Its state is written to every coordinated valve's *heat available* switch on each change and re-sent every 3 h. Told that no heat is available, the valve enters boiler mode for 48 h and stops requesting heat the system is not supplying. An unknown or unavailable source writes nothing. |
| §3.9 OTA | **Not managed** by this integration. |

The integration reacts to source-state changes and evaluates locally every 5 minutes, but suppresses redundant writes (§1.1). Its HA entity-state readback is **not** proof of a Zigbee-cluster acknowledgement.

## Languages

UI, entity names and actions are available in **English** (default) and **German**. Existing entity IDs stay unchanged when the UI language switches.

## Development

```sh
scripts/test
```

`tests/test_init.py` runs config flow, setup, writes, options reload, room switches, start-up delay, repairs, actions, diagnostics and unload against a real Home Assistant core (`pytest-homeassistant`); the other tests cover discovery, planning, coordinator decisions and translations. The **Lint** workflow runs Ruff; **Validate** runs the tests, compile checks and HACS validation. No production valve is used in CI. Report bugs with HA/ZHA versions, the integration's diagnostics download and redacted logs; never publish access tokens.

## License

Apache-2.0; see [LICENSE](LICENSE).
