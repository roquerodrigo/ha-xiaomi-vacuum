# ha-xiaomi-vacuum

Home Assistant custom integration for the **Xiaomi Robot Vacuum X20 Max**
(`xiaomi.vacuum.d109gl`), **Xiaomi Robot Vacuum 5 Pro**
(`xiaomi.vacuum.ov21gl`), **Xiaomi Robot Vacuum S20+** (`xiaomi.vacuum.b108gl`),
**Xiaomi Robot Vacuum S40 Pro** (`xiaomi.vacuum.ov71gl`), **Xiaomi Robot Vacuum
S40C** (`xiaomi.vacuum.e101gb`), the Dreame-built
**Xiaomi Robot Vacuum X20+** (`xiaomi.vacuum.c102gl`) and the Roborock-built
first-generation **Xiaomi Mi Robot Vacuum** (`rockrobo.vacuum.v1`), domain
`xiaomi_vacuum`. Public repo, distributed through the Home Assistant
Marketplace.

Read `README.md` for the user-facing feature list and setup flow,
`XIAOMI_VACUUM_API.md` for the device's MIoT API reference, and
`ADDING_A_MODEL.md` for the step-by-step on extending support to a new vacuum.
Two project skills under `.claude/skills/` drive the common changes:
**`add-model`** (supporting a new `xiaomi.vacuum.*` model) and **`add-feature`**
(a new entity, service or `send_command`, or exposing a property or action).
Use them for that work.
**Always read `CODE_STYLE.md` before adding or restructuring code** — it is
the enforced style guide (one class per file/entity, strict typing, naming,
property conventions, etc.) and takes precedence over anything not covered
here.

## Architecture

- **Local control, cloud-assisted setup.** Day-to-day polling/control is
  `iot_class: local_polling` over MIoT via `xiaomi-vacuum-sdk`. The Xiaomi cloud
  (`custom_components/xiaomi_vacuum/cloud/`) is used only for the QR-login
  setup flow, the map image, localized error text, the on-demand fault
  history (`xiaomi_vacuum.refresh_fault_history`, gated per model by the
  spec's `fault_event`), the X20+ room list
  (decoded from its Dreame cloud map, `DreameMapFormat`, by the
  SDK's `DreameMapDecoder`), and the S20+ room-clean actions, which
  `async_call_action_reliably` sends through the cloud when a session exists
  and falls back to local otherwise.
- **Packages** are listed in `CODE_STYLE.md`. `models/` never imports `api/`,
  `cloud/` or `coordinators/` at runtime, only under `TYPE_CHECKING`, which keeps the
  packages free of import cycles.
- **Nobody is waited for at the start.** The entities come from the last identity of
  the vacuum, stored in the entry (`identity/`). Only an entry that has none, on its
  first setup, needs the vacuum to answer. `coordinator.async_start` gives the first
  poll five seconds and goes on without it: the library takes most of a minute to
  give up. The first poll that works checks the identity; a vacuum of another model
  loads the entry again.
- **The vacuum is checked in the account in the background**
  (`account/vacuum_lookup.py`). A vacuum found by an earlier setup is stored in the
  entry and used at once, and each start checks it once. One that was never found, or
  that the account did not list, is looked up until it is found: after 1 minute, then
  twice as long each time, up to an hour.
  - A list without the vacuum is an issue (`vacuum_not_in_account`) only when a second
    one repeats it and no map arrives. The issue is withdrawn when the vacuum is found
    or its map arrives. It is never a reauth: signing in again would not change it.
  - A vacuum listed with another local token was paired again (`vacuum_paired_again`),
    and only a reconfigure stores the new one. Its device id or its MAC address tells.
- **A fault is reported once, with its text.** A poll never waits for the cloud.
  `VacuumState.fault` changes at once, and the vacuum entity shows it.
  `reported_fault`, which the fault sensors show, keeps the previous fault while the
  text of a new one is looked up, so each sensor changes once for each fault.
- **Commands** go through `_async_command` of the base entity: it sends, shows the
  new value at once, and schedules one read 5 s after the last command. The vacuum
  takes 1 to 2 s to show what it did. A failure becomes a translated error, and the
  vacuum is read all the same, because the command may have arrived.
- **Closing.** `XiaomiVacuumApiClient.async_close` runs on unload. The library opens
  another socket to retry a request that was in flight, so the client closes again
  when that request ends.
- **`spec/`** — per-model MIoT spec registry: one `ModelSpec` module per model
  plus `registry.py` for the model-string lookup. A `ModelSpec` bundles its
  property mapping (each `MiotPropertyBinding` carries the address plus the
  encoding: `mask`, `boolean`, `polled`; a model that predates MIoT uses
  `MiioFieldBinding`, a miIO getter and field, and tuples of `MiioCommand`
  for its actions), action mapping, a status table that
  maps codes to `StatusSlug` members (what a slug means — activity, idle,
  cleaning-job signal — lives once in `status_catalog.py`), the value tables,
  phantom/notice fault codes, and four behaviour objects: the device protocol
  (`spec/device_protocol/`: `MiotProtocol` for the SIID/PIID/AIID
  bindings, `MiioProtocol` for a model that predates MIoT, bound to named
  miIO commands with `MiioFieldBinding` and tuples of `MiioCommand`; the API
  client delegates every read, write and action to it), the room-cleaning
  flow (`spec/room_cleaning/`, run against the `RoomCleaningDevice` port the
  API client implements; `spec/zone_cleaning/` has the zones of a model without
  a zone-sweep action), the map format (`spec/map_format/`) and the fault
  reading (`spec/fault_reading/`, derived from which fault property is
  mapped). Nothing else is declared: the entities to create (`spec.entities`)
  follow from `entity_requirements.py` — a base roster plus every entity whose
  property is mapped or whose action is defined — and the `send_command`
  names from the defined actions (`send_commands.py`). Platforms filter their
  `_*_CLASSES` registries by `EntityKey in spec.entities`, so adding a new
  model is a data-only change: one module (drafted by `scripts/draft_model.py`
  from the published miot-spec), its `registry.py` and `spec/__init__.py`
  lines, and one `MODEL_FIXTURES` entry in the tests (see
  `ADDING_A_MODEL.md`). A sibling model is derived with `dataclasses.replace`
  (the S40 Pro from the X20 Max). The spec is selected from the device model
  at setup and threaded through the coordinator. **Read the
  model's module before touching any SIID/PIID/AIID** — layouts diverge from
  model to model, and each module's docstring says how it differs from its
  closest sibling.
- **`config_flow.py`** finds the vacuum in the account: region, QR code, vacuum.
  - *Reauth* signs in again. An account other than the stored one is accepted only
    when it lists the vacuum; the form says so otherwise.
  - *Reconfigure* finds the vacuum again, for a new address, token or region, reusing
    the client of the running entry, or signs in with another account. A second client
    of the same session would spend its login twice.
  - *DHCP* (`registered_devices` in the manifest): Home Assistant watches the
    addresses of the devices of its registry and tells this flow when one changes. The
    MAC address says whose entry it is, and the entry only moves to an address where
    the vacuum answers within 15 seconds.
- **`issues/`** — `cannot_connect` when the vacuum does not answer,
  `unsupported_model` when it reports a model with no `ModelSpec`, which falls back to
  the default spec so local control keeps working, `vacuum_not_in_account` and
  `vacuum_paired_again`. Each is withdrawn when its condition ends and when the entry is removed.
- **`translations/`** — one JSON file per locale, `en.json` the source; all
  user-facing strings live here, never hardcoded in Python.

## The session of the Xiaomi account

A sign-in needs a person with a phone, so a session is never given up lightly.
`tests/test_cloud_budget.py` counts the requests of each situation: **a change may use
less of the cloud, never more**.

- The `serviceToken` lasts some weeks. When Xiaomi refuses it, `cloud/client.py` trades
  the long-lived `passToken` for a new session, once for every caller, and calls again. Entries
  from before the `passToken` was stored have none, and go straight to reauth.
- **Only a login challenge is a refusal** (code `70016`, or a `notificationUrl`). It is
  final until somebody signs in or the entry loads again. A server in trouble, half an answer or an unknown code
  is a `XiaomiCloudConnectionError`: the next attempt waits 5 minutes, and twice as long
  each time, up to 6 hours. Each attempt is a sign-in.
- **The `passToken` rotates.** The new one is stored as soon as it arrives, even when the
  rest of the renewal fails. The tokens live in `entry.data`, which is safe because the
  entry has no update listener: storing them does not reload it.
- **A renewal is never abandoned.** Cancelling its caller leaves it running, and an
  unload waits for it, so a reload never starts with a login that is already spent.
- **A sign-in wins over a renewal.** A renewed session is stored only while the entry
  still has the one it replaces, and a client that is closed never asks for a sign-in.
- A new session that is refused at once is not a lost login either.
- An answer with an error code, or without a result, is never an account without
  devices.
- **The fault texts** come from the message feed. A message may arrive minutes after the
  fault, so a code without one is looked for three times over eleven minutes, also after the
  fault cleared (for the last fault sensor), and then no more: some codes never have one
  (`cloud/fault_texts.py`).
- **The map** has two endpoints, and which one works depends on the model. The last one
  that did goes first.

## Generic vs model-specific

Most contributions come from someone who owns one model and fixes or extends
it for that model. Every change must first decide where it belongs: put it in
the wrong place and one vacuum's quirk reaches every vacuum, or a shared
capability gets reimplemented per model. Apply this section when writing a
change **and** when reviewing a pull request.

**The rule: mechanisms are generic, facts are per model.**

| Generic — every model runs it | Per model — `spec/<model>.py` |
|---|---|
| Entity classes, platforms, vacuum services, `send_command` dispatch | SIID/PIID/AIID addresses and their encoding (`mask`, `boolean`, `polled`) |
| Reading and writing a property, the optimistic-update pattern | Value tables (fan speeds, modes, intervals...) and the status table |
| The coordinators, the API client, the cloud client and its features | Fault code sets: phantom (`ignored_fault_codes`), notices (`notice_fault_codes`) |
| The `ModelSpec` fields and the behaviour strategies themselves | Which actions are wired, which strategy the model uses (room cleaning, map format) |

1. **Generic code never knows a model.** No test of the model string, and no
   model-specific address, status code, fault code or command name outside
   `spec/<model>.py`. A capability is gated by data: the model maps the
   property or defines the action (`entity_requirements.py`,
   `send_commands.py`). A hardcoded set of command names or codes in
   `vacuum/`, `api/` or a platform is the smell to look for.
2. **Data differs → a `ModelSpec` field; behaviour differs → a strategy.**
   A new field names a concept any model could have (`notice_fault_codes`),
   never a switch for one model's feature. When models need different code
   paths, add a subclass under `spec/room_cleaning/`, `spec/map_format/`,
   `spec/fault_reading/` or `spec/device_protocol/`, chosen by the spec.
3. **Device payloads are decoded once**, by the strategy that owns them.
   Consumers ask the spec (`primary_fault_code`, `cleaning_job_signal`, ...);
   they never re-parse the `fault_ids` JSON or re-derive what a status
   means. If a consumer needs more (every active code, not just the first),
   extend the strategy.
4. **A generic feature works on every model, or degrades gracefully** (no
   entity, a translated refusal), and its tests cover every
   `MODEL_FIXTURES` entry. Shared touchpoints — `vacuum/vacuum.py`,
   `api/client.py`, the coordinators — serve all models: a change made there
   for one model must be expressed through the spec, and must leave every
   other code path untouched.
5. **Model facts need evidence from that model**: a physical unit (the value
   observed, the firmware), or the verification rule of `ADDING_A_MODEL.md`
   §3.1 (the model's own published spec at the same address, plus a sibling's
   verification). Spec-only claims get a footnote in the README matrix. An
   observation never spreads to other models: a fault code seen on the S40
   Pro does not go into the X20 Max.
6. **Derived specs inherit.** `ov71gl.py` is `replace(D109GL, ...)`, and
   models derived from the S40 Pro inherit from it in turn. Anything added
   to a parent reaches every descendant, so review each one and remove what
   its hardware lacks. A change meant for one model goes in that model's
   module, not in its parent.
7. **Mirror the device, don't add policy.** The integration reports what the
   firmware publishes and forwards commands. It does not duplicate safeguards
   the firmware already enforces (refusing a start the robot itself refuses)
   or invent interpretations nobody observed on a device.

Questions for every review: does generic code now know about a specific
model? Is every model fact backed by evidence from that model? Was a change
to a parent spec reviewed for its descendants? Can a generic change break or
silently no-op on a model the author does not own?

## Environment & tooling

- Python **>= 3.14.2**, dependency management via **`uv`** (`uv.lock`
  committed, `[tool.uv] package = false`).
- Dependency groups in `pyproject.toml`: `dev` (HA test harness, pytest,
  `xiaomi-vacuum-sdk`) and `lint` (`ruff`, `mypy`).
- `scripts/setup` installs every group (the dev container runs it). A bare `uv sync` installs only the
  `dev` group — there is no `tool.uv.default-groups` — so `ruff`/`mypy` from
  `lint` would be missing.
- `scripts/lint` — runs the four checks below without changing any file.
- `scripts/develop` — runs a real local HA instance against this
  integration (`config/` dir, symlink-free via `PYTHONPATH`).
- `scripts/qr_test.py` — standalone CLI to exercise the Xiaomi cloud QR-login
  flow of the integration without setting it up. It never prints a secret, and shows
  the debug log of the integration only: the HTTP library logs signed addresses.
- `scripts/draft_model.py` — prints a draft spec module for a new model from
  its published miot-spec, leaving what it cannot decide as `TODO` comments.

## Commands

Run before committing — CI mirrors these (`ruff` → `pytest`, `validate`):

```bash
uv run ruff format .
uv run ruff check . --fix
uv run mypy
uv run pytest
```

- `tests/test_compatibility.py` holds what existing installations have stored, and
  `tests/contract/<model>.json` every entity, polled address and command payload of a
  model. A feature may add to them; anything else needs a migration.
- `tests/spec/test_model_contract.py` runs invariants against every registered
  model; each model has one `MODEL_FIXTURES` entry in `tests/conftest.py`.
- `pytest` config lives in `pyproject.toml`: the harness Home Assistant publishes,
  `asyncio_mode = "auto"`, coverage gate **`--cov-fail-under=90`** over
  `custom_components/xiaomi_vacuum`.
- **Never test against a real vacuum or the Xiaomi cloud without being asked to.**
  `tests/vacuum_device.py` and `tests/xiaomi_cloud.py` stand for them.
- `ruff` targets `py314`, `select = ["ALL"]` with a short ignore list; test
  files get relaxed rules (see `[tool.ruff.lint.per-file-ignores]`).
- `mypy` is strict: no `Any`, no bare generics, `disallow_untyped_defs` —
  relaxed only for `tests/*`.
- `pre-commit install` wires local `uv run` hooks (`ruff format`,
  `ruff check --fix`, `mypy`) — always the versions pinned in
  `pyproject.toml` — plus standard hygiene hooks (trailing whitespace,
  YAML/JSON/TOML checks, LF line endings).

## CI (`.github/workflows/`, one file per concern)

Every job calls a reusable workflow from `roquerodrigo/workflows`, tracking
`@main` (no version pinning — the workflows repo is same-owner and changes
there take effect here immediately). The exceptions run same-owner actions at
`@latest` instead: the `validate` job (`roquerodrigo/home-assistant-autopilot`)
and the release job (`roquerodrigo/release-autopilot`, then
`home-assistant-autopilot` with `command: publish` to attach the release zip).

- `ci.yml` — `lint` → `tests` + `validate` in parallel (both need `lint`),
  then `update-pr-branch` once all three pass (pull requests only).
- `release.yml` — Release Autopilot, triggered by `workflow_run` after CI
  succeeds on a push to `main`. It is decoupled from `ci.yml`, not a job in
  it, so a red CI never cuts a release.
- `codeql.yml` — weekly (Sunday) plus every push/PR.
- `auto-assign.yml` — opened/reopened issues and PRs (plus manual dispatch)
  assign the maintainer and request their review. Runs on
  `pull_request` for same-repository PRs and on `workflow_run` after Commit lint
  for fork PRs (GitHub blocks `pull_request_target` on public repositories); it
  checks out no code. An hourly schedule sweeps up first-time contributors'
  PRs, whose runs wait for approval and never complete on their own.
- `commit-lint.yml` — every commit in a PR must be a Conventional Commit.
- `manifest-requirements.yml` — an inline job (no reusable workflow) on
  Dependabot PRs only: Dependabot bumps `pyproject.toml`/`uv.lock` but never
  `manifest.json`, so it copies each tested pin onto the matching exact (`==`)
  manifest requirement and pushes with `RELEASE_TOKEN`. `>=` floors are left
  alone, to avoid clashing with Home Assistant's own pins.

Required checks are named `<job id> / <workflow job name>` — renaming a job id
silently un-requires its check in branch protection.

## Conventions worth knowing

- **The repository always runs on the latest stable Home Assistant.** Check PyPI and
  bump before any other change. The version is written in three places that must be
  equal, and `tests/test_versions.py` fails when they are not: `homeassistant==` and
  `pytest-homeassistant[bluetooth]==` in the `dev` group of `pyproject.toml`, and
  `homeassistant` in `hacs.json`, the minimum the user needs. The `bluetooth` extra pins
  `habluetooth`, which the harness patches.
- **The SDK** is pinned with `==` in the `dev` group and in `manifest.json`;
  `tests/test_manifest.py` fails when they drift. It lets the `OSError` of a socket
  through, and raises `MiotDeviceError` for an error the vacuum answered with.
- **Xiaomi cloud region is user-selectable** via the config flow and the
  reconfigure flow — never assume it is hard-coded.
- **Three coordinators, not one** — local device state, the cloud map image and
  the custom cleanings saved in the app (read apart, since their list would push
  the state poll past a single datagram) poll independently on different
  cadences/failure domains. Don't merge them.
- **The custom cleaning buttons follow the app** (`button/custom_cleaning_roster.py`):
  one per saved cleaning, known by its id. A reply without a list is `None`, never an
  empty one, because an empty list removes the buttons.
- This repo is **public with branch protection** — new work goes on a feature
  branch and lands via PR with green CI; no direct pushes to `main`, and the
  protection is never lowered to land a quick fix. Only *Rebase and merge* is
  enabled.
