# Xiaomi Home vacuum control API

How the Xiaomi Home app controls vacuums through the **miot-spec** protocol, the cloud
transport, and the **complete spec for `xiaomi.vacuum.d109gl`** (the X20 Max, this
integration's first model). Section 5 covers the S40 Pro (`xiaomi.vacuum.ov71gl`),
section 5.1 the S40C (`xiaomi.vacuum.e101gb`), section 5.2 the first-generation Mi Robot
Vacuum (`rockrobo.vacuum.v1`) and section 5.3 the 5 Pro (`xiaomi.vacuum.ov21gl`). The S20+
(`xiaomi.vacuum.b108gl`) and the X20+ (`xiaomi.vacuum.c102gl`) are described in the
docstrings of their modules under
`custom_components/xiaomi_vacuum/spec/`. All identifiers below come from the public
miot-spec service.

---

## 1. Where the spec comes from

There is no per-model spec hardcoded anywhere. A device's capabilities are published as a
miot-spec instance, keyed by its `urn`, on the public service:

- `https://miot-spec.org/miot-spec-v2/instances?status=all`: find the `urn` for a model
- `https://miot-spec.org/miot-spec-v2/instance?type=<urn>`: full spec (all SIID/PIID/AIID)
- `https://miot-spec.org/instance/v2/multiLanguage?urn=<urn>`: the strings the Mi Home
  app shows, per locale (`zh_cn`, `en`, `pt_BR`, …), keyed
  `service:<siid>:property:<piid>:valuelist:<index>` where `<index>` is the 0-based
  position in the value list, not the value. The `zh_cn` string is the original; the
  English value-list descriptions in the spec are often shorthand (`GoWash` is
  洗拖布中, "washing the mop", not "going to wash").

This is the authoritative source for the identifiers. To extend the integration, query
`miot-spec.org` directly.

`xiaomi.vacuum.d109gl` has two released spec versions; **v2** is current:
`urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-d109gl:2`

---

## 2. Cloud transport

Base host:

| Region           | Host                                                                  |
|------------------|-----------------------------------------------------------------------|
| China (mainland) | `https://api.io.mi.com/app`                                           |
| Other regions    | `https://{region}.api.io.mi.com/app` (region ∈ de, us, sg, ru, i2, …) |

This matches `_call` in `custom_components/xiaomi_vacuum/cloud/connector.py`
(`f"https://{prefix}api.io.mi.com/app"`).

All control calls are `POST`, body field `data=<json>`, **RC4-encrypted** with a signed
nonce (`encrypt_params` in `cloud/encryption.py`).

### Endpoints

| Endpoint                                                       | Purpose                                          | Used by the integration |
|----------------------------------------------------------------|--------------------------------------------------|-------------------------|
| `/miotspec/prop/get`                                           | Read properties (SIID/PIID)                      |                         |
| `/miotspec/prop/set`                                           | Write properties (SIID/PIID)                     |                         |
| `/miotspec/action`                                             | Invoke an action (SIID/AIID)                     | ✓                       |
| `/miotspec/event/get`                                          | Read events                                      |                         |
| `/v2/homeroom/gethome`                                         | List the account's homes, own and shared         | ✓                       |
| `/v2/home/home_device_list`                                    | List a home's devices (did, model, token, IP, …) | ✓                       |
| `/v2/home/get_interim_file_url`, `/v2/home/get_interim_file_url_pro` | Temporary download URL for the map (`map-obj-name`) | ✓            |
| `/v2/message/v2/list`                                          | Device message feed (fault text and history)     | ✓                       |
| `/home/device_list`                                            | Enumerate devices (older endpoint)               |                         |
| `/home/rpc/`, `/home/rpcv2/`, `/home/batchrpc`                 | Legacy miio JSON-RPC (older devices)             |                         |

---

## 3. miot-spec request/response formats

### Action: `POST /miotspec/action`

```json
{
  "params": {
    "did": "<did>",
    "siid": 2,
    "aiid": 1,
    "in": [
      /* args */
    ]
  }
}
```

Response: `{ "did", "siid", "aiid", "code": 0, "out": [ ... ] }` (`code` 0 = success)

### Property set: `POST /miotspec/prop/set`

```json
{
  "params": [
    {
      "did": "<did>",
      "siid": 2,
      "piid": 4,
      "value": 3
    }
  ]
}
```

Response: `{ "code": 0, "result": [ { "did", "siid", "piid", "code" } ] }`
(per-item `code` 0 or 1 = success)

### Property get: `POST /miotspec/prop/get`

```json
{
  "params": [
    {
      "did": "<did>",
      "siid": 2,
      "piid": 2
    }
  ]
}
```

Response: `{ "code": 0, "result": [ { "did", "siid", "piid", "value", "code" } ] }`

`miid` is optional (multi-instance / sub-devices only). Local control (LAN "OTU" hub) uses
the same payloads with methods `get_properties` / `set_properties` / `action`.

---

## 4. Complete spec: `xiaomi.vacuum.d109gl` (v2)

Legend: access `r`=read `w`=write `n`=notify. Rows already wired into this integration are
marked **✓** (verified correct against the spec).

### SIID 2: Robot Cleaner (the main service)

**Properties**

| piid | name                            | format | access | values / range                                                                                                                                                                                                                                                                                                        | mapped |
|------|---------------------------------|--------|--------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------|
| 1    | Vacuum Firmware Version         | string | r,n    |                                                                                                                                                                                                                                                                                                                       |        |
| 2    | **Status**                      | uint8  | r,n    | 1 Idle, 2 Charging, 3 BreakCharging, 4 Sweeping, 5 Paused, 6 GoCharging, 7 GoWash, 8 Remote, 9 Charged, 10 BuildingMap, 11 Updating, 12 MultiTaskStationWorking, 13 MultiTaskRecharge, 14 StationWorking, 15 Error, 16 Sweep+Mop, 17 Mopping, 18 MappingPause, 19 GoChargeBreak, 20 WashBreak, 21 GoChargeBuildingMap | ✓      |
| 3    | Device Fault                    | uint32 | r,n    | 0 to 420000. Not a reliable last fault, so not mapped: on a physical X20 Max it never carried a 210017 that Fault Ids published 11 times, and changed mostly when a job ended, to 100008 or 0. The S40 Pro returns it to 0 once the fault is resolved |        |
| 4    | **Sweep Mop Type**              | uint8  | r,w,n  | 1 Sweep, 2 Mop, 3 Sweep Mop, 4 Sweep Before Mopping                                                                                                                                                                                                                                                                   | ✓      |
| 5    | Sweep Type                      | uint8  | r,w,n  | 1 Global, 2 Zone, 3 Area, 4 Edge, 5 Custom, 6 Point, 7 Custom Area                                                                                                                                                                                                                                                    |        |
| 6    | **Cleaning Area**               | uint32 | r,n    | (m²)                                                                                                                                                                                                                                                                                                                  | ✓      |
| 7    | **Cleaning Time**               | uint32 | r,n    | seconds                                                                                                                                                                                                                                                                                                               | ✓      |
| 8    | **Clean Times**                 | uint8  | r,w,n  | 1 One, 2 Two, 3 Three                                                                                                                                                                                                                                                                                                 | ✓      |
| 9    | **Mode** (fan speed)            | uint8  | r,w,n  | 1 Silent, 2 Basic, 3 Strong, 4 Full Speed                                                                                                                                                                                                                                                                             | ✓      |
| 10   | **Mop Water Output Level**      | uint8  | r,w,n  | 0 Off, 1 L1, 2 L2, 3 L3                                                                                                                                                                                                                                                                                                | ✓      |
| 11   | **Mop Status**                  | bool   | r,n    | mop pad attached                                                                                                                                                                                                                                                                                                      | ✓      |
| 12   | Zone IDs                        | string | r,n    | (used by aiid 12/37)                                                                                                                                                                                                                                                                                                  |        |
| 13   | Restricted Sweep Areas          | string | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 14   | Restricted Walls                | string | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 15   | Vacuum Room IDs                 | string | none   | (input to aiid 11/16)                                                                                                                                                                                                                                                                                                 |        |
| 16   | **Room Information**            | string | r,n    | `{"rooms": [{"id", "name"}], "map_uid": N}`: the named rooms and the id of the map the robot is on (`map_uid` 10 on a physical unit, firmware `4.5.6_0406`)                                                                                                                                                           | ✓      |
| 17   | **Last Clean Time**             | uint32 | r,n    |                                                                                                                                                                                                                                                                                                                       | ✓      |
| 18   | Base Station Working Status     | string | r,n    | JSON `{"mode": ..., "runtime": ..., "total_time": ...}`; mode `0` seen with the dock idle, `3` while it washed the mop (status 7)                                                                                                                                                                                     | ✓      |
| 19   | Order Clean                     | string | r,n    | scheduled cleans                                                                                                                                                                                                                                                                                                      |        |
| 20   | **Carpet Boost**                | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       | ✓      |
| 21   | Carpet Avoidance                | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 22   | Carpet Display                  | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 23   | **Sweep Break Switch**          | bool   | r,w,n  | resume an unfinished job after recharging                                                                                                                                                                                                                                                                             | ✓      |
| 25   | Sleep Status                    | bool   | r,n    |                                                                                                                                                                                                                                                                                                                       |        |
| 26   | Location Status                 | bool   | r,n    |                                                                                                                                                                                                                                                                                                                       |        |
| 28   | **Enable Mop Wash**             | bool   | r,w,n  | wash the mop at the dock mid-job                                                                                                                                                                                                                                                                                      | ✓      |
| 29   | **Frequency Mop Wash**          | uint8  | r,w,n  | 0 By Room, 1 By Area (piid 61), 2 By Time (piid 81)                                                                                                                                                                                                                                                                   | ✓      |
| 30   | **Water Output For Washing Mop**| uint8  | r,w,n  | 0 Deep, 1 Daily, 2 Save Water                                                                                                                                                                                                                                                                                         | ✓      |
| 31   | **Drying Time**                 | uint8  | r,w,n  | 1 2 h, 2 3 h, 3 4 h                                                                                                                                                                                                                                                                                                   | ✓      |
| 32   | **Auto Dust Arrest**            | bool   | r,w,n  | empty the dust bin into the dock after a job                                                                                                                                                                                                                                                                          | ✓      |
| 33   | **Dust Arrest Frequency**       | uint8  | r,w,n  | 1 Once, 2 Twice, 3 Triple: jobs between two auto-empties                                                                                                                                                                                                                                                             | ✓      |
| 34   | **Auto Mop Dry**                | bool   | r,w,n  | dry the mop at the dock after a job                                                                                                                                                                                                                                                                                   | ✓      |
| 35   | Auto Water Change               | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 36   | Use Detergent                   | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 40   | Current Cleaning Config         | string | r,n    | running job; carries a `user_define` key during a custom cleaning                                                                                                                                                                                                                                                     |        |
| 42   | **User Define Sweep Cfg**       | string | r,n    | custom cleanings saved in Mi Home `{"user_labels": [{"id": ..., "name": ...}]}`; read by itself                                                                                                                                                                                                                      | ✓      |
| 43   | User Define Sweep Id            | uint16 | r,n    | (input to aiid 42)                                                                                                                                                                                                                                                                                                    |        |
| 61   | **Frequency Mop Wash No Tank**  | uint8  | r,w,n  | 0 5 m², 1 10 m², 2 8 m², 3 15 m², 4 20 m², 5 25 m². The area interval the Mi Home app sets on the X20 Max dock too                                                                                                                                                                                                   | ✓      |
| 66   | **Fault Ids**                   | string | r,n    | live fault list `{"ts": ..., "fault": [codes]}`; `[0]` = no active fault                                                                                                                                                                                                                                              | ✓      |
| 73   | **Carpet Cleaning Method**      | uint8  | r,w,n  | 0 Self Adaption, 1 Avoid, 2 Ignore, 3 Span                                                                                                                                                                                                                                                                            | ✓      |
| 74   | **Sweep Route**                 | uint8  | r,w,n  | 1 Quick, 2 Daily, 3 Careful                                                                                                                                                                                                                                                                                           | ✓      |
| 75   | **Obstacle Avoidance Strategy** | uint8  | r,w,n  | 0 Less Collisions, 1 High Coverage                                                                                                                                                                                                                                                                                    | ✓      |
| 76   | Carpet Deep Cleaning            | bool   | r,w,n  |                                                                                                                                                                                                                                                                                                                       |        |
| 81   | **Frequency Mop Wash By Time**  | uint8  | r,w,n  | minutes, 0 to 255                                                                                                                                                                                                                                                                                                        | ✓      |
| 82   | Auto Dust Arrest Power Level    | uint8  | r,w,n  | 0 Silent, 1 Normal, 2 Strong                                                                                                                                                                                                                                                                                          |        |
| 83   | Worry Free Clean Mode           | uint8  | r,w,n  | 0 Silent, 1 Deep Clean, 2 Standard                                                                                                                                                                                                                                                                                    |        |
| 84   | **Wash Mop Water Temperature**  | uint8  | r,w,n  | 0 Ordinary Temperature, 1 Warm, 2 Hot, 3 Smart                                                                                                                                                                                                                                                                        | ✓      |

(For the full property list, including piid 24, 27, 38, 39, 41, 53 to 72 and 77 to 80,
query the published spec instance on miot-spec.org, as described in section 1.)

**Actions** (SIID 2)

| aiid | name                                | in                   | mapped |
|------|-------------------------------------|----------------------|--------|
| 1    | **Start Sweep**                     | none                 | ✓      |
| 2    | **Stop Sweeping**                   | none                 | ✓      |
| 3    | **Stop And Gocharge** (return home) | none                 | ✓      |
| 4    | **Start Only Sweep**                | none                 | ✓      |
| 5    | **Start Mop**                       | none                 | ✓      |
| 6    | **Start Sweep Mop**                 | none                 | ✓      |
| 7    | **Pause Sweeping**                  | none                 | ✓      |
| 8    | **Continue Sweep**                  | none                 | ✓      |
| 9    | Start Custom Sweep                  | none                 |        |
| 11   | Get Room Configs                    | [15]                 |        |
| 12   | Set Zone                            | [12]                 |        |
| 13   | Set Room Clean Configs              | [16]                 |        |
| 16   | **Start Vacuum Room Sweep**         | [15] Vacuum Room IDs | ✓ (in_piid 15) |
| 17   | Start Build Map                     | none                 |        |
| 18   | **Start Dust Arrest**               | none                 | ✓      |
| 19   | **Start Mop Wash**                  | none                 | ✓      |
| 20   | **Start Dry**                       | none                 | ✓      |
| 21   | Start Eject                         | none                 |        |
| 26   | **Remote Control**                  | [39] Button Type     | ✓ (in_piid 39) |
| 28   | **Enter Remote**                    | none                 | ✓      |
| 29   | **Exit Remote**                     | none                 | ✓      |
| 31   | **Stop Mop Wash**                   | none                 | ✓      |
| 32   | **Stop Dry**                        | none                 | ✓      |
| 37   | **Start Zone Sweep**                | [12] Zone IDs        | ✓ (in_piid 12) |
| 42   | **Start User Define Sweep**         | [43] User Define Sweep Id | ✓ (in_piid 43) |
| 45   | Start Water Self Check              | none                 |        |

(Order-clean, build-map and user-sweep actions are aiid 23 to 48 in the raw JSON.)

**Remote control.** `enter-remote` (2/28) puts the robot in remote-control
mode (status 8 Remote), `exit-remote` (2/29) leaves it (status 1 Idle).
In between, `remote-control` (2/26) takes one `button-type` code (piid 39):
1 Press Up, 2 Lift Up, 3 Press Left, 4 Lift Left, 5 Press Right, 6 Lift Right.
The robot drives forward or turns from a press until the matching lift; there
is no button for driving backwards. Confirmed on a physical X20 Max on
12 December 2026. The integration exposes this as the
`xiaomi_vacuum.remote_control` action.

**Zone cleaning.** `start-zone-sweep` (2/37) takes, on `zone-ids` (piid 12), a
JSON string holding one block per rectangle, the encoding the Mi Home plugin
uses:

```json
[{"blocks_region":[260,750,260,250,890,250,890,750],"blocks_attr":0}]
```

`blocks_region` is the flat four-corner polygon in map millimetres, ordered
left/top, left/bottom, right/bottom, right/top (the same convention the device
reports in `current-cleaning-config`), and `blocks_attr` is always `0`. Repeats
are not part of the payload: set `clean-times` (2/8) before the call. A bare
polygon, a `{"zones": […]}` object or an empty list are also acknowledged with
`code: 0`, but the robot leaves the dock, raises fault `210005` and returns, so
the acknowledgement proves nothing. A payload that was accepted shows as
`sweep-type` (2/5) = `2` and a `zones` key in `current-cleaning-config` (2/40)
right after the call; `zone-ids` itself stays empty. The integration exposes
this as the `xiaomi_vacuum.clean_zone` action.

**Custom cleanings.** The cleanings saved in the Mi Home app are published on
`user-define-sweep-cfg` (2/42) as a JSON string:

```json
{"user_labels":[{"id":131206493,"name":"Litter box","v":1,"mop":[1],"room_ids":[],"user_cfg":[]}]}
```

`start-user-define-sweep` (2/42) takes the cleaning's `id` as an integer on
`user-define-sweep-id` (piid 43). The spec declares that property as `uint16`,
but the device accepts the full identifier (e.g. `131206493`) over the local
transport and starts the cleaning: `current-cleaning-config` (2/40) then
carries a `user_define` key with the cleaning's id, name and settings. The
integration reads 2/42 by itself every 5 minutes and before each start, apart
from the poll of the state, and exposes this as one button per cleaning and as
the `xiaomi_vacuum.start_custom_cleaning` action.

While a custom cleaning runs, the map payload carries the same object under
`current_cleaning_config`, which is where the drawn zones come from:

```json
{"user_define":{"id":1001,"v":1,"name":"Cleaning 1","user_data":[
  ["mode","mop","fan","water","clean_count","more","ai","clean_path","mode_data"],
  [2,1,1,2,1,0,0,2,[[600,1500,600,400,2300,400,2300,1500]]]]},
 "clean_mode":7,"is_ai_cleaning":false}
```

`user_data` is a table: its first row names the columns, and each of the others
is one step. In a step whose `mode` is `2`, `mode_data` lists the zones, each a
flat four-corner polygon in map millimetres. There is no `zones` key, and
`user_define` is gone once the vacuum is back on the dock. Confirmed on a
physical X20 Max on 29 December 2026.

**Events** (SIID 2): 1 Build Map Complete · 2 Sweep Complete · 3 Dust Arrest Complete ·
4 Mop Wash Complete · 5 Dry Complete

### SIID 3: Battery

| piid | name                | values                                          | mapped |
|------|---------------------|-------------------------------------------------|--------|
| 1    | **Battery Level**   | 0 to 100 %                                         | ✓      |
| 2    | **Charging State**  | 1 Charging, 2 Not Charging, 3 Not Chargeable    | ✓      |
| 3    | Voltage             | uint16                                          |        |

Action `aiid 1` = **Start Charge** (alternative return-to-dock).

### SIID 4: Alarm

- piid 1 Alarm (bool, r/w) · **piid 2 Volume** (0 to 100 %, r/w) ✓

### SIID 5: Physical Control Locked

- **piid 1 Physical Control Locked** (bool, r/w; child lock) ✓ · piid 2 Current Lock (bool, r)

### SIID 6: Identify

- **aiid 1 Identify** (locate) ✓

### SIID 9: Mop

- **piid 1 Mop Life Level** (0 to 100 %) ✓ · **piid 2 Mop Left Time** (hours) ✓ · **aiid 1 Reset Mop Life** ✓

### SIID 10: Vacuum Map

| piid | name                | mapped |
|------|---------------------|--------|
| 1    | **Map Obj Name**    | ✓      |
| 2    | Trajectory Obj Name |        |
| 3    | Clean Record        |        |
| 4    | Vacuum Position     |        |
| 6    | Current Map Id (uint32) |    |
| 7    | Carpet Obj Name     |        |
| 13   | Backup Map List     |        |

Actions: 1 Clear Map · 2 Delete Map [6] · 3 Set Map [6] · 4 Save Map · 5 Auto Room
Partition · 6 Set Map Name [8] · 8 Restore Map [6]

### SIID 11: No Disturb

- **piid 1 No Disturb** (bool, r/w) ✓ · piid 2 Enable Time Period (uint32, r/w) · piid 3 Current No Disturb (r)

### SIID 12 / 13: Main / Side Cleaning Brush

- **piid 1 Brush Life Level** (0 to 100 %) ✓ · **piid 2 Brush Left Time** (hours) ✓ · **aiid 1 Reset Brush Life** ✓

### SIID 14: Filter

- **piid 1 Filter Life Level** (0 to 100 %) ✓ · **piid 2 Filter Left Time** (hours) ✓ · **aiid 1 Reset Filter Life** ✓

### SIID 15: Voice Management

- piid 1 Target Voice · piid 3 Download Status · piid 4 Download Progress ·
  aiid 1 Download Voice [1,5,6] · aiid 2 Get Download Status

### SIID 18: Detergent Management

- piid 1 Detergent Left Level (0 to 100 %) · piid 2 Self Delivery (bool) ·
  piid 3 Self Delivery Level (0 Few…3 Lots Of) · aiid 1 Reset Detergent Level

### SIID 19: Dust Bag

- piid 1 Dust Bag Life Level (0 to 100 %) · piid 2 Dust Bag Left Time (hours) · aiid 1 Reset Dust Bag Life

### SIID 1: Device Information

- piid 1 Manufacturer · 2 Model · 3 Device ID · 4 Firmware Version · 5 Serial Number

### SIID 20: custom (vendor-specific, mostly map/history blobs)

- aiid 1 get-history-obj [2]→[1] · aiid 2 get-user-define [2]→[1] · aiid 3 set-stop-upload-map [2]

---

## 5. Spec of `xiaomi.vacuum.ov71gl` (S40 Pro, v1) relative to the X20 Max

Source: `urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-ov71gl:1` (the only
published revision). The S40 Pro is an export-only product: its spec is not
served by the Mainland China cloud, so the account must be logged into the
region that sold the unit (Europe for EU units) for discovery to find it.

Every SIID/PIID/AIID listed in section 4 that this integration reads or invokes
is identical on the S40 Pro. Differences worth knowing:

| Area | S40 Pro (`ov71gl`) |
|------|--------------------|
| `status` (2/2) | adds `22 StationAssistingCleaning`, `23 StationAssistingCleaned`, `24 GoChargeInStationAssistingCleaning` |
| `sweep-type` (2/5) | adds `8 Appointment`, `9 Linkage`, `10 Fast`, `11 AI Hosting` |
| Dock | ships with a plain charging dock; the spec still lists `start-dust-arrest` (2/18), `start-mop-wash` (2/19), `stop-mop-wash` (2/31), `stop-dry` (2/32), but there is no `start-dry` (2/20) and no hardware behind them, so the integration wires none |
| Services | no `18 Detergent Management`, no `19 Dust Bag`; adds `16 imu` (calibration action) |
| Extra properties on SIID 2 | `41 hot-water-mop-wash`, `56 sweep-ai-object`, `63/64 cut-hair-config`, `85-90` cleaning statistics and drying progress, `96 sweep-mop-status`, `97/98` sewage / water tank status, `99 sill`, `100/101` base-station / host water tank status. Not read by the integration |
| Extra actions on SIID 2 | `10 get-zone-configs`, `22 start-call-clean`, `44 stop-cut-hair`, `49-59` station cleaning, skip / final / temporary room and zone cleaning, tank emptying, spot cleaning, `62-64` object clean and station self-cleaning |
| Zone cleaning | enabled using the X20 Max block-list encoding; a physical S40 Pro cleaned 20 rectangles in user testing on 2026-11-10 (see below) |
| Faults | publishes `100027` ("Sewage tank is full or not installed") in `Fault Ids` permanently, a station check the dockless retail unit can never satisfy. Listed in the spec's `ignored_fault_codes`. Publishes `210013` (dust bin out) and `210020` (water tank out) while the user services it, cleared once the part is back, and `100002` with status `19` (go charge break) when it leaves a job to recharge, cleared within a poll (firmware `4.5.8_0053`). Listed in `notice_fault_codes` |
| Current map | `Room Information` (2/16) publishes `{"rooms": [...], "map_uid": N}`, where `map_uid` is the map the robot is on: 2 and 1 on the two floors of a two-floor home, 0 while a new map is built (firmware `4.5.8_0053`, 2026-12-08). `Current Map Id` (10/6) is published by the spec but was not read on a unit, so the integration uses `map_uid` (`room_information_map_key`). No readable property carries the map name: `Set Map Name` (10/6 action) takes it as input piid 8 (Common Params), which has no read access in the X20 Max spec |

### Zone (rectangle) cleaning: working block-list implementation and earlier failed attempts

Captured from a physical S40 Pro on firmware `4.5.8_0053` while the Mi Home app
cleaned a rectangle the user drew:

```
sweep-type  (2/5)  = 2            # Zone
status      (2/2)  = 4            # Sweeping
current-cleaning-config (2/40) =
  {"zones":[[-1139,-380,-1139,-1731,290,-1731,290,-380]],
   "clean_mode":2,"is_ai_cleaning":false,"dirty_cleaning":false}
```

So a zone is a **flat array of four corners** in map millimetres, ordered
left/top, left/bottom, right/bottom, right/top: the same flat convention as
`fb_point` in the map payload, not an `{x1, y1, x2, y2}` object.

Replaying it does not work. `zone-ids` (2/12) stayed empty for the whole
cleaning run, so it is not where the app puts the geometry, and
`start-vacuum-zone-sweep` (2/37) was called with that exact polygon (alone,
with `clean_mode`, and with `map_uid`) without the robot reacting at all. The
device answers `code: 0` to every payload including malformed ones, so an
acknowledgement proves nothing. The same conclusion was reached independently
on the sibling X20 Pro (`d102gl`), where writing `zone-ids` directly is
rejected as not writable.

About twenty variants were tried in total and **every one was inert**:

- actions: `start-zone-sweep` (2/37), `set-zone` (2/12) and
  `temporary-cleaning-zone` (2/55, which takes `common-params` 2/24 instead of
  `zone-ids`);
- geometry: the captured polygon as a `{"zones": […]}` object, as a bare
  nested array, as a comma-separated string, and as a flat list, with and
  without `clean_mode` and `map_uid`;
- parameter encoding: both piid-tagged (`[{"piid": 12, "value": …}]`) and
  bare (`[…]`), since the S20+ room flow uses bare values;
- sequencing: each start action alone, and `set-zone` followed by
  `start-zone-sweep`, by `start-custom-sweep` (2/9) and with an empty input.

Only `start-sweep` (2/1) ever reacted, and it simply began an ordinary
whole-home clean with `sweep-type 1` and no `zones` in the config, i.e. it
ignored the zone entirely. Beware of that false positive: on this firmware a
status change alone does not mean the zone was accepted. The check is
`sweep-type == 2` or a `zones` key in `current-cleaning-config`.

The **cloud** transport was tried next, since that is what the Mi Home app
uses, and it does discriminate where the local one cannot:
`temporary-cleaning-zone` (2/55) comes back as `code: -706012015` with
`exe_time: 0`, i.e. never executed, while `start-zone-sweep` (2/37) returns
`code: 0` with `exe_time: 10` and a network cost, exactly like a known-good
`identify` call. The robot really does receive and run the action.

That makes the outcome conclusive, because **the payload is not validated at
all**: sending the literal string `garbage` on piid 12 returns the same
`code: 0` / `exe_time: 11` as a well-formed payload. An empty string, a
`{"zones": []}` object, a deliberately wrong piid, bare zone ids (`1`,
`1,2`, `[1]`) and a fully-populated payload carrying `map_uid`, `clean_mode`,
`clean_times`, `fan_level` and `water_level` all behave identically. The
device accepts anything and cleans nothing, so no response can reveal the
encoding it wants.

None of these payloads wrapped the polygon in the
`[{"blocks_region": […], "blocks_attr": 0}]` block list that the X20 Max
plugin sends and that works on the X20 Max (see its actions above), so the
experiment above does not rule that encoding out on the S40 Pro. The integration now
sends this block-list encoding through the `xiaomi_vacuum.clean_zone` action. A mocked regression test checks the outbound action and payload. On 2026-11-10,
a user reported a successful real-device test: the physical S40 Pro cleaned
20 selected rectangles on command. This is behavioral confirmation rather than
just an action acknowledgement; no corresponding property trace was supplied,
so `sweep-type == 2` and the `zones` key in `current-cleaning-config` remain
recommended diagnostic checks for future testing. One other lead remains untested: the app's saved "custom cleanup" presets
store the same flat polygon under `mode_data` in `user-define-sweep-cfg`
(2/42), and `start-user-define-sweep` (2/42) takes the preset id as a string.
That would replay a preset the user saved in the app rather than an arbitrary
rectangle.

A **spot clean started from the app is the same mechanism**, just a smaller
rectangle: a second capture of an app-driven spot clean reported
`{"zones":[[-1168,25,-1168,-614,-477,-614,-477,25]],"clean_mode":2,…}`, about
70 cm by 64 cm, again with `sweep-type 2`. So zones and spots share one code
path on this device, and whatever unlocks one unlocks the other.

### Spot cleaning is published but inert

`spot-cleaning` (2/59) and `start-call-clean` (2/22) both exist on the S40 Pro
and take no parameters, but neither does anything on firmware `4.5.8_0053`.
Each was called with the robot charging on its dock and again with the robot
standing away from it, and the status never left the idle set. As everywhere
else on this device, the answer was `code: 0`.

That is why the vacuum entity does not advertise
`VacuumEntityFeature.CLEAN_SPOT`: `vacuum.clean_spot` would report success
while the robot stayed put. The Mi Home app offers whole-home, per-room,
drawn-area and furniture cleaning for this model, but no spot or point mode,
so these two actions look like more of the spec template's unbacked hardware,
alongside the dock actions.

### Manual driving does work

`enter-remote` (2/28), `remote-control` (2/26, taking `button-type` on piid 39)
and `exit-remote` (2/29) are honoured: sending press-forward then
release-forward drives the robot off its dock, and the status moves from
`2 Charging` to `1 Idle`. The integration does not expose this, but it is
available for anyone who wants a manual-driving control.

## 5.1 Spec of `xiaomi.vacuum.e101gb` (S40C, v1) relative to the S40 Pro

Source: `urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-e101gb:1` (the only
released revision). A physical unit on firmware `4.5.6_0111`, signed in to the
Russia cloud, answered every property this integration polls.

Every SIID/PIID/AIID the integration reads or invokes on the S40 Pro is
identical here, including status codes 1 to 24. The spec is derived from
`ov71gl` and only the rows below differ:

| Area | S40C (`e101gb`) |
|------|-----------------|
| Dock | retail charging dock E101CDZ, plus a mop tank on the robot. The published spec still lists `start-dust-arrest` (2/18), `start-mop-wash` (2/19), `start-dry` (2/20), `stop-mop-wash` (2/31) and `stop-dry` (2/32). None are wired |
| Services | the published instance does list `18 Detergent Management` and `19 Dust Bag`. The retail box has neither, so both stay unmapped |
| Room cleaning | direct `start-vacuum-room-sweep` (2/16, input piid 15), same as the S40 Pro. Property 2/16 on the physical unit returned the named rooms Спальня (3), Кабинет (4), Кухня (5) and Прихожая (9), plus two blank names (7, 8). On 14 November 2026 a room clean started from Home Assistant completed on this unit |
| Zone cleaning | `start-zone-sweep` (2/37) with the S40 Pro block-list payload. On 14 November 2026 a physical S40C on firmware 4.5.6_0111 cleaned a selected rectangle |
| Custom cleanings | not wired, same as the S40 Pro |
| Faults | docked at 95% charge the unit published `Fault Ids` `{"fault":[0]}`. `100027`, `210013` and `210020` were not in that list, so `ignored_fault_codes` and `notice_fault_codes` stay empty |

## 5.2 `rockrobo.vacuum.v1` (Mi Robot Vacuum, 1st generation): miIO commands

This Roborock-built vacuum has no miot-spec. It answers named miIO commands on
the same encrypted UDP transport (port 54321), and the integration binds its
properties and actions to them (`spec/rockrobo_v1.py`).

| Command | Reply | Read as |
|---------|-------|---------|
| `get_status` | `[{"state", "battery", "clean_time" (s), "clean_area" (mm²), "error_code", "fan_power", ...}]` | status, fault, battery, current job, fan speed |
| `get_consumable` | `[{"main_brush_work_time", "side_brush_work_time", "filter_work_time", "sensor_dirty_time"}]`, seconds of use | life left against 300 h, 200 h, 150 h and 30 h |
| `get_clean_summary` | `[time (s), area (mm²), count, [record ids]]`, an object with the same fields on later firmware | lifetime statistics |
| `get_map_v1` | `["robomap/<did>/<n>"]`, `["retry"]` while uploading | not read yet (see below) |

Actions: `app_start` (start and resume), `app_pause`, `app_stop`,
`app_pause` then `app_charge` (return to dock), `find_me [""]` (locate),
`set_custom_mode [38 | 60 | 75 | 100]` (fan speed: Silent, Standard, Turbo and MAX in Mi Home on firmware 3.5.8), `reset_consumable
["main_brush_work_time" | "side_brush_work_time" | "filter_work_time" |
"sensor_dirty_time"]`.

Status: 1 starting, 2 charger disconnected, 3 idle, 4 remote control, 5
cleaning, 6 returning home, 7 manual mode, 8 charging, 9 charging problem, 10
paused, 11 spot cleaning, 12 error, 13 shutting down, 14 updating, 15 docking,
16 going to target, 17 zoned cleaning, 100 charging complete.

The map is not read yet. The cloud map is resolved by `/home/getmapfileurl`
(`{"obj_name": "robomap/..."}`) and is a gzip stream of the Roborock `rr`
block format; reading it waits for a Roborock map decoder in the SDK.

## 5.3 Spec of `xiaomi.vacuum.ov21gl` (5 Pro, v2) relative to the X20 Max

Source: `urn:miot-spec-v2:device:vacuum:0000A006:xiaomi-ov21gl:2`. A physical
unit on firmware `4.5.8_0183`, signed in to the Germany cloud, answered every
property this integration polls on the X20 Max.

Every SIID/PIID/AIID the integration reads or invokes on the X20 Max is
identical here. The spec is derived from `d109gl` and only the rows below
differ or were checked on the unit:

| Area | 5 Pro (`ov21gl`) |
|------|------------------|
| Status | adds codes 22 to 24, as on the S40 Pro. Not observed yet |
| Mid-job dock visit | 4 (sweeping), 13 (multi_task_recharge), 12 (multi_task_station_working) for about 140 s, then 4 again on its own |
| Dock status | 2/18 returned `{"mode":3,"progress":92}` with status 14: a `progress` key instead of `runtime` and `total_time` |
| Units | cleaning area (2/6) is in 0.01 m² |
| Room cleaning | direct `start-vacuum-room-sweep` (2/16, input piid 15). On 23 December 2026 the unit accepted a room clean started from Home Assistant and worked in the requested room |
| Room ids | merging and splitting rooms in Mi Home renumbered them, and two rooms swapped ids |
| Custom cleanings, fault history | not wired, not verified |
| Faults | `100028` came with status 4 at two of three starts from the dock and cleared after 9 s and 29 s, while the robot cleaned normally. It is in `notice_fault_codes` |

---

## 6. Fault codes and their localized text

The **Device Fault** property (siid 2 / piid 3) reports a **large, device-specific
numeric code** (e.g. `210009`), not a small enum. There is **no static code→text table**
for this model anywhere: not in the miot-spec instance (no `value-list`, verified for v1
and v2), not in `spec_multi_language` (the fault property has no translatable entries, only
the *status* value-list is translated), and there is no downloadable plugin
(`fetch_plugin`, `get_config_info_new`, `get_standard_operation` all return nothing for
d109gl, which renders with the built-in generic spec engine).

The human-readable, **already-localized** text seen in the Mi Home app is delivered by the
Xiaomi cloud as a **device message** (push), not by the client:

- `POST /v2/message/v2/list` body `{"did": "<did>", "type": 6, "timestamp": 0, "limit": 50, "force_read": false}`
- Each message: `title` = localized text (account language), `params.body.event` =
  `"<siid>.<eiid>"`, `params.body.value` = `[<fault code>]`. The X20 Max files its faults
  under `"2.3"`, which its published spec lists as event 3 "Dust Arrest Complete". Each
  model's event is its `ModelSpec.fault_event`.

Verified real example (account locale pt-BR):

| event | code | title |
|---|---|---|
| `2.3` | `210009` | Não foi possível voltar à base para carregar. Mova o robô-aspirador para a base de carregamento. |

(Events with an empty `value`, e.g. `"2.2"` "Limpeza concluída", are status notices, not faults.)

**Known codes.** Values in the `1000xx` range are the robot/station hardware checks
(`100027` = sewage tank full or not installed, observed permanently on the dockless
S40 Pro); `21xxxx` are robot-side conditions: navigation failures (`210009` =
could not return to the dock) as well as maintenance notices (`210013` = dust bin
out, `210020` = water tank out, both observed on the S40 Pro). `100002` comes with
status `19` when the S40 Pro leaves a job to recharge, and clears on its own.
A model that reports a code for hardware it does not have lists it in its
`ModelSpec.ignored_fault_codes`, which drops it before it reaches the entities. A routine
maintenance notice goes in `ModelSpec.notice_fault_codes`, which keeps it on the
error sensors without forcing the vacuum into ERROR (see `spec/ov71gl.py`).

This integration therefore resolves fault text at runtime: `XiaomiCloud.async_fault_text(code)`
(`cloud/client.py`) reads this feed, whatever the event, and caches `{code: title}`; the coordinator attaches it to the fault as
`fault_text`, and the Error sensor displays it (falling back to `Error <code>` if the cloud
has no message for that code yet).
