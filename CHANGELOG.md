# Changelog

## [3.2.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v3.1.0...v3.2.0) (2027-01-01)

This release adds custom cleaning buttons on the X20 Max, reports the vacuum's location on the Map entity and fixes X20+ map problems.

### New features

- On the X20 Max, each custom cleaning saved in Mi Home now has its own button, which follows additions, renames and deletions in the app. ([#245](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/245))
- The Map entity now reports where the vacuum and dock are, the vacuum's current room and the path cleaned, for use in automations and cards. ([#240](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/240))

### Improvements

- The name options of the xiaomi_vacuum.start_custom_cleaning action now follow changes made in Mi Home without a restart. ([#245](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/245))
- The xiaomi-vacuum-sdk library is updated to version 0.1.6. ([#248](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/248))

### Bug fixes

- On the X20+ with several saved maps, the map and rooms now follow the current map, not the first; check room area assignments. ([#248](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/248))
- On the X20+, a map name with accented or non-English letters no longer leaves the vacuum without a map and rooms. ([#248](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/248))

## [3.1.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v3.0.0...v3.1.0) (2026-12-29)

### New features

- On the X20 Max, the Map entity now shows the zones being cleaned while a custom cleaning saved in Mi Home runs. ([#243](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/243))

### Improvements

- The integration now requires Home Assistant 2026.12.4 or newer. ([#243](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/243))
- Updated xiaomi-vacuum-sdk to 0.1.5. ([#243](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/243))

## [3.0.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.20.0...v3.0.0) (2026-12-26)

This release requires Home Assistant 2026.12.3, starts without waiting for the vacuum or cloud, and makes Xiaomi account sessions and error reporting more reliable.

### Breaking changes

- Home Assistant 2026.12.3 or newer is now required; update it before installing this version. Existing setups do not need to be configured again. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))

### New features

- The integration now follows the vacuum to a new network address assigned by the router, once the vacuum answers there. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Reconfigure now updates the vacuum's address, token and region, and can sign in with another Xiaomi account. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- The battery sensor now keeps long-term statistics. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))

### Improvements

- Home Assistant no longer waits for a configured vacuum or the Xiaomi cloud at startup; an offline vacuum shows as unavailable until it responds. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- The integration sends fewer requests to the Xiaomi cloud, and waits progressively longer after a failed session renewal. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Diagnostics now omit addresses, device identifiers and room names, and can be downloaded even when setup has failed. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- The last map is now written to disk after updates stop instead of every 20 seconds, and is deleted when the integration is removed. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Debug logging now includes the communication with the vacuum, and an unreachable vacuum or cloud is no longer logged as an error. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))

### Bug fixes

- Server errors or reloads during session renewal no longer force a new QR sign-in. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Xiaomi session secrets and signed addresses no longer appear in logs, including the debug log. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- A vacuum missing from the account or paired again now raises an explanatory repair notice instead of repeated sign-in requests. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Failed commands now show a translated reason instead of an unknown error, and the vacuum's state is read again. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- A busy vacuum or one that refuses a request is no longer reported as unreachable. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Setup now retries when the network is not yet available at startup, instead of remaining failed until reloaded. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Reloads and setup forms no longer leave connections to the vacuum or the Xiaomi cloud open. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- The setup form no longer requests QR codes endlessly when Xiaomi does not provide one. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Fault descriptions that Xiaomi publishes late are now retrieved, instead of remaining missing until a restart. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))
- Saved custom cleanings are now offered when a vacuum that was off at startup comes back online. ([#238](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/238))

## [2.20.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.19.0...v2.20.0) (2026-12-24)

Adds support for the Xiaomi Robot Vacuum 5 Pro and the first-generation Mi Robot Vacuum, and makes the Last fault sensor reliably keep the last fault.

### New features

- Support for the first-generation Xiaomi Mi Robot Vacuum (rockrobo.vacuum.v1): start, pause, stop, return to dock, locate, fan speed, battery, status, consumable life and lifetime statistics. It has no map yet. ([#218](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/218), [#224](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/224))
- New Sensor cleaning time left sensor and Reset sensor cleaning button for models that report the sensor-cleaning countdown, currently the first-generation Mi Robot Vacuum. ([#218](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/218))
- Support for the Xiaomi Robot Vacuum 5 Pro (xiaomi.vacuum.ov21gl), which no longer raises an unsupported model repair; custom cleanings and fault history are not available for it. ([#232](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/232))

### Improvements

- Setup now lists registered models outside the xiaomi.vacuum prefix, such as rockrobo.vacuum.v1. ([#218](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/218))

### Bug fixes

- The Last fault sensor now keeps the last fault shown by the Error code sensor, with its text, across restarts, instead of reading a property that missed faults. ([#233](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/233))
- The log warning for a new fault now follows the live fault, and faults that appear and clear between two readings are not seen. ([#233](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/233))
- The status sensor no longer lists duplicate options when several status codes share the same state. ([#218](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/218))
- On the 5 Pro, fault 100028 raised when leaving the dock to clean no longer puts the vacuum in the error state. ([#232](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/232))

## [2.19.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.18.0...v2.19.0) (2026-12-22)

Adds Last fault and Station status sensors, polls the vacuum faster while cleaning, and fixes failed map refreshes during cleaning jobs.

### New features

- New diagnostic Last fault sensor keeps the last fault code after it clears, with its text as an attribute, and logs each new fault as a warning. Available on the X20 Max, S40 Pro and S40C. ([#230](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/230))
- New diagnostic Station status sensor shows the working mode code reported by the auto-wash dock, with its runtime and total_time counters as attributes, on the X20 Max. ([#230](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/230))

### Improvements

- The vacuum state is now read every 10 seconds while a cleaning job runs, instead of every 30, so short-lived faults and dock steps are less likely to be missed. ([#230](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/230))
- Updated the required xiaomi-vacuum-sdk library to version 0.1.4. ([#228](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/228))

### Bug fixes

- The map now refreshes every 20 seconds during a cleaning job instead of 15, which stops refreshes from failing with connection reset errors. ([#231](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/231))

## [2.18.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.17.0...v2.18.0) (2026-12-20)

### New features

- New xiaomi_vacuum.remote_control action drives the vacuum by hand, like the Mi Home remote control, with enter, exit and press/lift commands for forward, left and right; confirmed on the X20 Max, expected on the S40 Pro and S40C. ([#223](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/223))

## [2.17.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.16.0...v2.17.0) (2026-12-14)

Adds a Current map sensor for multi-floor homes, French and Basque translations, and stops false error states on the S40 Pro during mid-job recharges.

### New features

- New Current map sensor shows the id of the map the vacuum is on, so multi-floor homes can tell which floor it is cleaning; available on the X20 Max, S40 Pro and S40C. ([#217](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/217))
- The integration is now translated into French and Basque. ([#216](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/216), [#222](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/222))

### Bug fixes

- On the S40 Pro, the vacuum no longer briefly switches to the error state when it leaves a cleaning job to recharge; the code still shows on the error sensors. ([#215](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/215))

## [2.16.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.15.1...v2.16.0) (2026-12-08)

The map now refreshes every 15 seconds during cleaning, and the S40 Pro cleaning path is drawn without travel legs.

### New features

- The map image now refreshes every 15 seconds while a cleaning job runs, instead of every 60, so the vacuum's position and path follow it almost live. ([#211](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/211))

### Bug fixes

- The cleaning path now appears on the map for the S40 Pro, which previously showed no path (xiaomi-vacuum-sdk updated to 0.1.3). ([#214](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/214))
- The map no longer draws legs the vacuum drives without cleaning, such as leaving the dock or moving between rooms, on models that tag their path points. ([#214](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/214))

## [2.15.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.15.0...v2.15.1) (2026-11-26)

### Bug fixes

- The cleaning-in-progress binary sensor is now added when the integration is set up while the vacuum is offline, instead of missing until the entry is reloaded. ([#202](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/202))

## [2.15.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.14.0...v2.15.0) (2026-11-22)

Adds automatic renewal of expired Xiaomi cloud sessions, fault diagnostics with an on-demand cloud fault history action, and a Spanish translation.

### New features

- Added a Spanish translation of the integration. ([#192](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/192))
- An expired Xiaomi cloud session is now renewed automatically, so the map no longer stops updating and a new QR scan is rarely needed; existing entries need one last QR scan to enable this. ([#193](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/193))
- The error code sensor now exposes raw, active and ignored fault codes plus the localized fault text, which helps diagnose several simultaneous faults. ([#178](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/178))
- Added the refresh_fault_history action, which reads up to 50 recent fault events from the Xiaomi cloud on demand, on models where the fault event is known. ([#178](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/178))

### Bug fixes

- The S40 Pro dust bin removal notice is now recognized under its correct fault code (210013), so it no longer forces the vacuum into an error state. ([#177](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/177))

## [2.14.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.13.0...v2.14.0) (2026-11-16)

Adds support for the Xiaomi Robot Vacuum S40C, aligns entity names with the Xiaomi Home app, and reorganizes entity categories on the device page.

### New features

- Added support for the Xiaomi Robot Vacuum S40C (xiaomi.vacuum.e101gb), including room cleaning, zone cleaning, selects, and consumable sensors. ([#181](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/181))

### Improvements

- Entity names, select options, fan speeds and status labels now match the wording of the Xiaomi Home app; entity IDs, history and automations are unaffected. ([#190](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/190))
- Dock and carpet settings of the X20 Max were renamed to the Xiaomi Home app wording, such as Auto mop cleaning and Automatic dust collection. ([#190](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/190))
- The Cleanup mode and Cleanup times selects now appear under Controls instead of Configuration on the device page. ([#191](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/191))
- The battery, error and consumable life sensors now appear under Sensors instead of Diagnostic; entity IDs are unchanged. ([#191](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/191))

## [2.13.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.12.0...v2.13.0) (2026-11-16)

The X20 Max gains many dock and robot settings from the Mi Home app, and the S40 Pro gets several of them.

### New features

- X20 Max: new controls for the dock, including mop washing on/off, its frequency, area and time intervals, mop drying time, auto-empty dust bin and auto-dry mop. ([#182](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/182))
- X20 Max: new selects for mop washing water, mop washing water temperature, auto-empty frequency and carpet cleaning method. ([#182](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/182))
- X20 Max and S40 Pro now offer carpet boost, resume after charging, child lock, do not disturb and voice volume settings; the S40 Pro also offers the carpet cleaning method. ([#182](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/182))

## [2.12.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.11.1...v2.12.0) (2026-11-12)

The S40 Pro gains rectangle zone cleaning, and the integration adds Russian translations.

### New features

- The Xiaomi Robot Vacuum S40 Pro can now clean selected rectangular zones through the xiaomi_vacuum.clean_zone service, confirmed on a physical device. ([#176](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/176))
- The integration now includes Russian translations for its setup flow, entities, services and status messages. ([#170](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/170))

## [2.11.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.11.0...v2.11.1) (2026-11-08)

### Improvements

- Setup of cloud-connected vacuums is faster, since the cloud device lookup and map download no longer delay it. The map is refreshed in the background. ([#165](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/165))

## [2.11.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.10.0...v2.11.0) (2026-11-08)

### New features

- The X20 Max and S40 Pro now show the hours left on the mop, main brush, side brush and filter, and can reset each consumable's life after replacement. ([#163](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/163))

## [2.10.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.9.0...v2.10.0) (2026-11-08)

Adds support for the Xiaomi Robot Vacuum X20+ with room cleaning, a map and new entities, and fixes a warning logged after QR login.

### New features

- Adds support for the Xiaomi Robot Vacuum X20+ (xiaomi.vacuum.c102gl), with start, pause, stop, dock, locate, fan speed and mop water level control. ([#156](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/156))
- The X20+ can clean selected rooms and shows its saved floor plan and dock on the map. Room names come from the Xiaomi cloud, so the cloud login is needed. ([#156](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/156))
- The X20+ adds a cleaning mode select, consumable and cleaning time sensors, mop washing and drying buttons, switches and a volume control. ([#156](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/156))
- The Xiaomi Robot Vacuum X20 Max gets buttons to wash and dry the mop pads in the dock, and to stop washing or drying them. ([#156](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/156))

### Improvements

- Updates the xiaomi-vacuum-sdk library to version 0.1.2, which the X20+ map and room support depends on. ([#156](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/156))

### Bug fixes

- Fixes a Home Assistant warning that the integration closes the shared web session after a Xiaomi QR login during setup or reauthentication. ([#157](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/157))

## [2.9.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.8.0...v2.9.0) (2026-11-05)

Vacuums with an unsupported model now get a repair that links to a prefilled support request form.

### New features

- The unsupported model repair now links to a model support request form with the model ID already filled in, making it easier to ask for support. ([#153](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/153))

## [2.8.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.7.0...v2.8.0) (2026-11-03)

### New features

- Adds Serbian translations in Cyrillic and Latin scripts, covering the interface, cloud region names, repair issues and the custom cleaning service. ([#131](https://github.com/roquerodrigo/ha-xiaomi-vacuum/pull/131))

## [2.7.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.6.1...v2.7.0) (2026-10-19)


### Features

* **vacuum:** add start_custom_cleaning action ([a91368e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/a91368ed93367570012bcce03b579d282754b2f6))
* **vacuum:** list custom cleanings in the start_custom_cleaning name field ([496adcb](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/496adcb46779f7fb1f02f34fa94efa97090d02c7))


### Miscellaneous Chores

* **release:** keep only user-facing changes in the changelog ([f3e9c82](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/f3e9c82a6252b2d69a8d4943641eea8b6e97bc79))

## [2.6.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.6.0...v2.6.1) (2026-09-30)


### Bug Fixes

* **spec:** do not flag s40 pro dust bin and water tank notices as errors ([097e9de](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/097e9de574104cfc5e9eece7b38bd4867836345c))


### Build System

* **release:** bump uv.lock through release-please ([0ffddbd](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/0ffddbd2e5b0dd73ccfcdf7a40952707f195b47c))


### Continuous Integration

* **release:** sync uv.lock on the release pull request ([1279d0d](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/1279d0da0e1b9f1bb196ef1f9dd56d3ff09b81d2))

## [2.6.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.5.0...v2.6.0) (2026-09-30)


### Features

* **vacuum:** add a clean_zone action for rectangle cleaning on the X20 Max ([86393a7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/86393a7fba1ce32be9b05522837c7c50035c1dfd)), closes [#119](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/119)


### Documentation

* **api:** document the start-zone-sweep block payload ([a91c430](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/a91c430f65308b5afea3c73db131cf6a5f04c60f)), closes [#119](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/119)

## [2.5.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.4.1...v2.5.0) (2026-09-28)


### Features

* **binary_sensor:** add a cleaning in progress sensor ([d505d37](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d505d37a8657c02dd8e71f525309402258330418))
* **binary_sensor:** list the cleaning sensor under diagnostics ([711f123](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/711f123c35c45e583034508f1d6b5519260fac77))


### Bug Fixes

* **spec:** align status activities and translations with the Mi Home app ([2ed898f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2ed898ff508a7f6dac65ba8bc0f8e6e6ec7dc50e))


### Development Dependencies

* **deps-dev:** bump ruff in the python-development group ([eecdedc](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/eecdedcbf4a45e86f7d40d4875069aea430d4326))

## [2.4.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.4.0...v2.4.1) (2026-09-23)


### Bug Fixes

* **api:** read the room list in a request of its own ([325aa9d](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/325aa9df7a071d11e3eee4a10cbeaf87a7f7ad5d)), closes [#102](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/102) [#112](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/112)


### Development Dependencies

* **deps-dev:** bump ruff ([45acfa4](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/45acfa471686badbdd7a1802a6af4f77361050a1))

## [2.4.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.3.2...v2.4.0) (2026-09-21)


### Features

* **map:** expose calibration points on the map image ([3f6d99b](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3f6d99bc806f03662cb4a13c5a94d1d96c22e2bb))
* **spec:** add xiaomi robot vacuum s40 pro ([1219fdd](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/1219fdd617a04fbcdb849611fdb41056f7cf193b))


### Bug Fixes

* **image:** keep a calibration that arrives with an unchanged map ([d76f54e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d76f54ea18985e0d0a3dc270e309c0f500e17866))


### Performance Improvements

* **map:** parse the map blob once via the SDK render API ([2b5d038](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2b5d0380941366dd61803dc262b3ef4d0bb0d290))


### Dependencies

* **deps:** bump anyio from 4.13.0 to 4.14.2 ([acae007](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/acae007bc37fc5a077d1e21b2823f5d9e8864b89))


### Development Dependencies

* **deps-dev:** bump ruff in the python-development group ([12584e9](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/12584e983b4a2b4f6c2d412b7fbd43574f19b597))


### Documentation

* close the second zone-cleaning lead ([80afebc](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/80afebc035db77c2369c39ca6e50789140c60fee))
* complete the local zone-cleaning negative result ([b3e7a7b](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b3e7a7b591882302797ede8520cd81f0300fdc0d))
* **coordinator:** fix the dangling line in the fault docstring ([bf66dce](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/bf66dce37fda354a311926631e5c6999f2903c03))
* **readme:** mark the map card setup as display-only ([6ff52eb](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/6ff52ebe111807f1fea958eb627c2822c9040627))
* record that spot cleaning is inert on the s40 pro ([9b518a7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/9b518a703877448f2244dc76b753ed5a6ad556fc))
* record what a real s40 pro reports during a zone clean ([5940cd2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5940cd20d594e3ee49ff6149dba8160e61f6844f))


### Tests

* **coordinator:** cover the empty live fault list ([fe6059f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/fe6059ff7e395611c41f3e52321004eb81c9bcda))
* **ov71:** pin the s40 pro addresses instead of the x20 max mapping ([e9899cc](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/e9899cc9216c4282d483df570166bed8e445a9c4))

## [2.3.2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.3.1...v2.3.2) (2026-09-08)


### Bug Fixes

* prompt reauth when the Xiaomi cloud reports an expired session ([3c5dae2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3c5dae2f22db48b223730cd9485d51e5ee18214f))


### Dependencies

* **deps:** bump pip from 26.1.1 to 26.2 ([5a2fb84](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5a2fb847bd3c104548b28f38ef8cc16afde79591))


### Development Dependencies

* **deps-dev:** bump ruff ([912a656](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/912a65601890dabb606d20491717ec0d8e9f7f24))


### Documentation

* add GitHub Sponsors button and support section ([b62015a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b62015a8ffa46d10680a982068fad273a63b551d))
* tell users to scan the login QR code with the phone camera ([4980ad0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/4980ad0ab1e93c57048b4bf462485cb52e2e1dda))

## [2.3.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.3.0...v2.3.1) (2026-08-31)


### Bug Fixes

* keep session material out of the log ([cfc8c9a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/cfc8c9a29989542e89156e4c93c75b9cec704ac8))

## [2.3.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.2.0...v2.3.0) (2026-08-24)


### Features

* **hacs:** ship the install zip with every release ([98ae49a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/98ae49a9d866fcd3a3be4e97fb2eec5a600106b2))


### Development Dependencies

* **deps-dev:** bump the python-development group across 1 directory with 3 updates ([2d4aca8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2d4aca845af3b9da869a9a8772ca396e386d7c47))

## [2.2.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.1.0...v2.2.0) (2026-08-09)


### Features

* replace python-miio and vacuum-map-parser-xiaomi with xiaomi-vacuum-sdk ([952655f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/952655f658e5a4add1833aa1ba9ea78a70cafc53))


### Miscellaneous Chores

* add an editorconfig with the shared formatting rules ([b69efd8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b69efd86d1a148ac25295c7c2ea1d0e92fe9d42c))

## [2.1.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.0.1...v2.1.0) (2026-08-07)


### Features

* add config entry diagnostics with credential redaction ([34d72bb](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/34d72bb12bf0ca36c1258e79389d8c51b76c59b1))


### Bug Fixes

* drop the finished QR task before requesting a fresh login ([d7856f1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d7856f10841cbb8768bd427fec9d6433f32417fb))


### Code Refactoring

* expose a public session API on the cloud connector ([33cec18](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/33cec1894516c4812fa4670c2c8a69d4deb2738c))
* make icons.json the single source of entity icons ([f9a280a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/f9a280a7423f8d1eb3f70eb4580f3cfcf19e5edf))
* name binary sensor classes after their platform ([27ee7c0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/27ee7c02fe18c616cf9975874ec71ec6a8d5f49e))
* replace bare type and object annotations with precise types ([70398b8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/70398b8fef7d9c9811db47e5a380927d726288e0))


### Documentation

* describe the reauth flow and the uv-based pre-commit hooks ([d9539fa](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d9539fa9492bc5e9c1be6a0083c0a585e503f00c))


### Continuous Integration

* run checks on pull requests targeting any branch ([aa813d9](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/aa813d96fe818f7db3cb5517aabb46f32bb62602))
* run code scanning on pull requests targeting any branch ([68256c0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/68256c0035aff94a87de723bfa5bf3e61c012da9))


### Tests

* enforce translation parity across locales and entities ([c0e9bc7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c0e9bc704fc02913e0a2c721776e6fa0a53dd1e8))
* use English fixture and entity names ([ba367d2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ba367d285014c594cc6f204533c684de25236119))


### Miscellaneous Chores

* run pre-commit through uv and refresh the lock file ([1f3cd72](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/1f3cd7227a21c63c066ee33790a5e1c899a71492))

## [2.0.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v2.0.0...v2.0.1) (2026-08-04)


### Bug Fixes

* clear repair issues when the config entry is removed ([1096940](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/1096940177617b46cab675890e98f23b75545a13))
* derive the charging state from the model spec ([0ec7dd8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/0ec7dd8818474d240e81942a855db82e77594b85))
* drop quotes around translation placeholders ([09951c3](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/09951c3d3522d71719df5472fea8072eea3ce045))
* drop stale QR state before refreshing the login code ([d4b0108](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d4b01086a551bfbf8eeb007ced2920ff30fd0d65))
* expose the X20 Max off mop-water level ([38e8bb7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/38e8bb7efe3529e747431810003f1718ce51d8a9))
* fall back to local transport when the cloud rejects the session mid-action ([475c77a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/475c77ac08ccc6af4e9526bd202aa32ffa5356e9))
* isolate the QR login cookies in a dedicated client session ([32bdbed](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/32bdbed713862b63dc0f028a8f51e4e5f6ef03ee))
* prompt reauth when the fault-text feed rejects the session ([bff738a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/bff738a34d8619e187429efb1502215dce4afe76))
* raise the cannot_connect repair only for communication errors ([3d3fb1d](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3d3fb1d67eb4352e40f391da4343873eddf3f4df))
* redact the signed query string from cloud connection errors ([308c5ea](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/308c5ea746a5ee1ce3e68fe970c7d8b65f9f96c0))
* reject send_command parameters instead of silently dropping them ([8da150a](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/8da150a534fa2c38ba3578159acacff4f2c118f4))
* rename the pt-BR mop pad sensor to "Mop" ([61ea9b8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/61ea9b8f561a4d5d5b20ed5ed67fd5d0e6a0a3a9))
* request a fresh login when the cloud session is rejected during discovery ([6759f00](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/6759f00be7dd297374dac9f0f03d3edc0cd10cfc))
* retry map parsing when rendering a new blob fails ([197c6d2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/197c6d2666774358a8032b60a5a469443d20ed20))
* retry setup when the Xiaomi cloud is unreachable ([60c09fd](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/60c09fd0a7011cfcadc07aee09e2be7118e8eab6))
* return no segments while the vacuum has been offline since startup ([c7c3eb0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c7c3eb0e2f6f7fae027a6953e3d7ba0eb5a1e408))
* route fan speed writes through the guarded property setter ([2d7bb55](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2d7bb55949a25e5b47c012388bc7a936b39d8271))
* separate transient Xiaomi cloud failures from session errors ([e61fd18](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/e61fd18c0c18a2bcfcad46cdcedfe5b4a4181f2b))
* tie the optimistic refresh task to the config entry ([e2899f0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/e2899f0ca5b0d611df6d42554195a503a473422b))
* translate the unknown send_command error ([faa4553](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/faa455378a34282df616ef7a9ee1e8593b806712))
* wrap malformed cloud responses in the cloud error hierarchy ([b49b410](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b49b41069fac5ef512068417d52dbd3fe269d4cf))


### Code Refactoring

* compute fan speed list and device info as properties ([8d68ece](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/8d68ece770e1bd4174ec400eb718351fd71d9666))
* drop the redundant entry reload listener ([0a7c87e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/0a7c87e74b03178f12e9f38c36f7ef410768d335))
* expose the resolved cloud device through a public property ([76a81cd](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/76a81cda4675a249f0ce96eefdddb53c3ceb66c8))


### Documentation

* document the region selector, reconfigure and reauth flows ([ba72c30](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ba72c30dc46cb70e131523f7d24f0097c1d0aaa8))
* document the status sensor, binary sensors and the mop-pad guard ([9702fbe](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/9702fbe6a0cf86dd0510314fd370de3086e3b345))
* drop the dead spec JSON reference ([36233a4](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/36233a40194ff69ac159bfebf37c04f302ad816e))
* point the CI notes at the shared workflows repository ([5ea8f2e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5ea8f2eebadbc22db02a11f8f716269f56570c89))
* point the mapped fault property at Fault Ids ([d7a910c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d7a910ca9942bfc24e27c661ed8aafd1f00801a9))
* replace the broken scripts/setup instruction with uv sync ([8be5c18](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/8be5c1879ffda745e2ff1542a58356d464bebc5f))
* state the enforced 90% coverage gate in CODE_STYLE.md ([870dac0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/870dac02c7a708001c448e775aa8b4b2dbfd0ca1))


### Miscellaneous Chores

* align the map parser upper bound with the manifest ([edd8c56](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/edd8c56045ca472c5fec777ac047f35ff525e719))
* sync uv.lock project version with the 2.0.0 release ([4848b88](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/4848b88e79913dad34cdc7daa552c134454e7e5b))

## [2.0.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.6.0...v2.0.0) (2026-08-03)


### ⚠ BREAKING CHANGES

* ModelSpec constructor signature changed. Use a single `status: dict[int, StatusDef]` instead of separate `status_to_activity` / `status_slugs` / `idle_statuses` arguments; drop `has_dust_arrest` / `has_sweep_route` / `has_obstacle_avoidance` (now derived from `actions.*` and `property_mapping`). Read access via the legacy names still works (computed properties).

### Features

* expose mop-pad status, refuse mop modes without it ([181b586](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/181b5868c56151caeaa7c521a16369c98f156e6d))
* support more vacuum models ([0aeccb4](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/0aeccb4fb0ad42343bfda1668b759bfd88a12bde))


### Bug Fixes

* address PR [#61](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/61) review blockers ([33bf4f8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/33bf4f8c8f87a2ee1eacf406eab8f6ba4c3ba635))
* refuse mop modes when the pad is reported as 0 ([8a6a3cc](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/8a6a3cc6867d71060efd3018dd0afa1f306fa5eb))


### Code Refactoring

* address PR [#61](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/61) review follow-ups ([#4](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/4)-[#10](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/10)) ([3cf0c65](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3cf0c6597a65c917b608240d2cf2370503d547e4))
* self-review fixes for mop-pad feature ([#1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/1)-4, 6) ([77ed781](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/77ed781ee3e5fde54e9dd6656b42e8f2f71ac630))
* split the model spec into a package ([5cf7001](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5cf70017b93a8fd4a9f021432c8a262388599cb4))


### Development Dependencies

* **deps-dev:** bump pre-commit ([4e24b8c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/4e24b8c432d3de194cb2c6e29e8ae6d55df0724d))
* **deps-dev:** bump ruff ([251e72e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/251e72e3e2f4daf2aabd5205f5234607865f9f31))
* **deps-dev:** bump ruff in the python-development group ([ddb7cb7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ddb7cb71e57dfe95f236da75760769cf7a074cbe))
* **deps-dev:** bump the python-development group with 2 updates ([3f7444f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3f7444f0cf3ec5f9a957f3847d863f50e6c2d22c))


### Documentation

* add CLAUDE.md ([6b3e04d](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/6b3e04d05bc99a449c3a6eed339d62a6b6c18d3f))
* correct the CI and repairs sections ([b3effba](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b3effba49eb8c7ac8b9db335ffec063b00fdaaaa))
* **test:** address self-review items [#1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/1)-[#3](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/3) ([414f5d6](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/414f5d671013eb71045d9d1759c170ea4350f175))


### Continuous Integration

* assign open issues and pull requests to the repository owner ([9b0e132](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/9b0e132ce6cf8bb0852227a32ddec03184351a0f))
* call the shared auto-assign workflow instead of duplicating it ([234798f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/234798fae3fc947b4725779e2bf0afc7663381cf))
* drop the auto-assign job now handled by its own workflow ([6539271](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/65392715326f9c9cc82075f6a4f1974dadceeb59))
* drop the blank line left by the removed job ([b3dcdad](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/b3dcdade893be91bf77ad9815040c432356ba042))
* split the CI workflow into one file per concern ([112cff6](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/112cff6945b6b3f91bd0b4a9b6d97712138e9bd9))


### Miscellaneous Chores

* **deps-dev:** bump ruff to 0.16.0 ([db15001](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/db150019deeb6e7d8790fdfe00cd4e9267866448))
* move CI to the shared workflows repository ([5f3ac5f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5f3ac5f3e2fa5e786c3acfb593e80727e674ed31))
* release on every conventional commit type ([521d174](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/521d174acc1f93cd4366a1af612d8016a9083b31))

## [1.6.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.5.0...v1.6.0) (2026-07-10)


### Features

* **config:** add a reconfigure flow to change the cloud region ([85554e4](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/85554e4fc84ebf49d06c4d74d2091d2a5e6d7b52))
* **config:** let the user pick the Xiaomi cloud region ([7ff14b1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/7ff14b1437796ac576eb3a4003655a491ee25604)), closes [#50](https://github.com/roquerodrigo/ha-xiaomi-vacuum/issues/50)
* **map:** recover cleaning map via reauth when the cloud session expires ([6920da2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/6920da2d62b7de4178446e01bba53e8812ca1e53))

## [1.5.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.4.0...v1.5.0) (2026-07-03)


### Features

* add battery_charging binary sensor ([2b7401c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2b7401c5b836f0e85b918f1a3248639568fbb04b))
* expose battery charging state on the battery sensor ([97fa1a1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/97fa1a1a4897f63a13b25fe94e0e4ea5efda9033))

## [1.4.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.3.1...v1.4.0) (2026-06-07)


### Features

* tolerate offline vacuum at setup, keep map served and raise repair issue ([d8b2740](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/d8b2740fc72bde668ce97fb708099e7f726233b3))
* tolerate offline vacuum at setup, keep map served and raise repair issue ([2548ac7](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2548ac7542dcf93f8eab86cc7fcf4ba81d789e52))

## [1.3.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.3.0...v1.3.1) (2026-06-01)


### Bug Fixes

* **cloud:** harden fault-text fetch against decode errors and re-polling ([2ffeb54](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2ffeb5421259baaa82e572cefef91e4a686746ee))
* **coordinator:** pass config_entry and surface offline device as not-ready ([2c5249e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/2c5249eb16d6e5feba9c3f7353d5111e4f55b6ae))
* harden cloud, setup and entity robustness from full code review ([ded0b04](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ded0b04d0078575e0e5d81c59b5d3fe100fed3a9))
* **vacuum:** use None-aware status/charging slug lookup ([78ad672](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/78ad6720822f3809455b1b544d70a0070a19208b))

## [1.3.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.2.2...v1.3.0) (2026-05-27)


### Features

* error & consumable sensors, send_command, strict-mypy typing ([cc7de8f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/cc7de8f813a97d671b848e2acbb10bc112f5b386))
* **sensor:** add consumable life sensors (mop, side brush, filter, dust bag) ([e67ee73](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/e67ee73c141b2be86ab7bb1db5f746e1d1f367fb))
* **sensor:** add error and error-code sensors with cloud-resolved fault text ([7384720](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/7384720739023e6011ffde84af0dc853b40be13b))
* **sensor:** add real device-status sensor ([7316a9f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/7316a9f316b9bec7421390279544d3bf4a4cc85f))
* **sensor:** add real device-status sensor ([3e540bd](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/3e540bd2153e11b8dc08d8c5c05916218f555ee9))
* **vacuum:** resume in-progress clean on start instead of restarting ([ccdeec8](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ccdeec8b4a13ff6654bd5419c204673db286c6a5))
* **vacuum:** resume in-progress clean on start instead of restarting ([67dec3b](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/67dec3b9edd2f43261190b92fea98dcb7b6c9333))
* **vacuum:** support send_command for extra MIoT actions ([ada1e70](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ada1e70218616a15b89f40818d9b4b61e3d58bfc))


### Bug Fixes

* derive live fault from Fault Ids and reflect it in state ([756ada3](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/756ada3750bb31ae3354c49c29122d412084dc4c))
* drive vacuum error state from the active fault, not status ([c83eeea](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c83eeea703dcf1c31d0958ebc1c94654b6137d10))
* **sensor:** track main brush instead of dust bag to match the app ([155df6d](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/155df6d940874b41e7c343f3a5e37e5d2c9e9a4e))


### Documentation

* add Xiaomi cloud API and d109gl miot-spec reference ([28704aa](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/28704aa1dd20300e7954a702db868635581e7b14))
* **readme:** add separators around the HACS badge ([a4bd660](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/a4bd660aba0941907f3a2a19e7e83c9974a4a62e))
* **readme:** reflect cloud-assisted setup, map and error sensors ([57c71d9](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/57c71d9c6213913e5db5b0ac25b3a6bee063fa4b))
* **readme:** reflect cloud-assisted setup, map and error sensors ([447a4c1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/447a4c13ea1ded0816698aface857cdc3aab9cba))

## [1.2.2](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.2.1...v1.2.2) (2026-05-25)


### Documentation

* add CI and HACS badges ([17d4a52](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/17d4a5225c76b75eb94ecaa21c3dc8020afbedc8))
* add CI and HACS badges ([c53c3ab](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c53c3abeefb7dd88c91d84465162236c8552cb63))

## [1.2.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.2.0...v1.2.1) (2026-05-22)


### Dependencies

* **deps:** bump the python-production group across 1 directory with 2 updates ([023f2ee](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/023f2ee0d68c1f6536c499c5195e3033e18b88fb))

## [1.2.0](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.1.1...v1.2.0) (2026-05-17)


### Features

* apply Forest Canopy theme colors to vacuum map ([c937d91](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c937d9123c6b621de87cf7d7a9ae72297ede5628))


### Dependencies

* bump types-requests ([bb03315](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/bb033152255c8bdcfcb53b22a8f2e43931207336))
* **deps:** bump ruff in the python-production group ([5d7349f](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/5d7349f9f21262a4d68531e850722c4d0fdbc7be))
* **deps:** bump the python-production group across 1 directory with 2 updates ([78e4403](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/78e4403c50589fa348b5a98645ded00808e91a6d))


### Documentation

* standardize CODE_STYLE.md template ([e6dec4c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/e6dec4c8f24987aedac83d89caeb18166875eb4c))
* standardize CODE_STYLE.md template ([bd18a44](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/bd18a446e855b9d8141c44bba9e8eaa183cdb590))

## [1.1.1](https://github.com/roquerodrigo/ha-xiaomi-vacuum/compare/v1.1.0...v1.1.1) (2026-05-07)


### Bug Fixes

* migrate battery from vacuum to dedicated sensor ([58009ed](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/58009edd47c9b670a188e1f17208217a72dec65f))
* resolve type errors and align HA pinning with metro-sp pipeline ([192997c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/192997c3a01514c9f33c0bf12bd84524dba75029))
* **tests:** install integration runtime deps in CI ([f401306](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/f4013068b9d239c2275fa41476fca3b6656a9e74))


### Dependencies

* **deps:** bump mypy from 1.18.2 to 2.0.0 ([1aff58c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/1aff58cabec7e2881eb1caa4cbf1970339c3da01))
* **deps:** update pip requirement from &gt;=26.1 to &gt;=26.1.1 ([c3e901c](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/c3e901c59da3c063c287ba796c4a76e679e0a97a))
* **deps:** update pycryptodome requirement from &gt;=3.20 to &gt;=3.23.0 ([ec8b01e](https://github.com/roquerodrigo/ha-xiaomi-vacuum/commit/ec8b01e2c4b6a2f74242907b0ec0c9e2b622b134))
