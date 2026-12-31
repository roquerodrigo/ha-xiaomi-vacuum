# Code Style Guide

Style conventions for the `ha-xiaomi-vacuum` project. Before committing, run
`uv run ruff format --check .`, `uv run ruff check .` and `uv run mypy`, which must
exit cleanly. `uv run pytest` (with the 90 % coverage gate) follows.

**Always read this file before adding or restructuring code.**

## Language

- Code is written in **English**: file names, class names, function names,
  variable names, dictionary keys, identifier strings.
- The conversation language with the user can be Portuguese or anything else;
  what is committed to disk stays English.
- User-facing strings live in `custom_components/xiaomi_vacuum/translations/`
  only, in every locale, never hardcoded in Python. The states `OK` and
  `Error <code>` of the error sensor are the exception: automations compare them.

## File organization

- **The root of the integration holds only the modules Home Assistant looks up
  by name** (`__init__.py`, `config_flow.py`, `diagnostics.py`), plus `const.py`.
  Everything else lives in a package named after its concept:

  | Package | Holds |
  |---|---|
  | `account/` | what an entry stores of its Xiaomi account (the session and the vacuum in it) and `vacuum_lookup.py`, which checks it in the background |
  | `api/` | `client.py` (the local client), `parsers/` (what the vacuum answers to model) and `exceptions/` |
  | `cloud/` | `client.py` (asynchronous, owns the renewal of the session), `connector.py` (the requests, in a thread), `fault_texts.py`, `encryption.py`, `redaction.py`, `parsers/`, `responses/` and `exceptions/` |
  | `coordinators/` | one coordinator per file, and `command.py`, which every entity and action sends its commands through |
  | `entities/` | the base entity |
  | `flows/` | one form schema per file |
  | `identity/` | the last identity the vacuum reported, stored in the entry |
  | `issues/` | one file per issue shown among the repairs |
  | `models/` | the data types, grouped by subject (`config/`, `device/`, `diagnostics/`, `map/`, `vacuum/`) |
  | `rooms/` | the rooms of the `room-information` property |
  | `services/` | one file per action |
  | `spec/` | what differs from model to model (see `CLAUDE.md`) |
  | `storage/` | the map kept for the next start |
  | `binary_sensor/`, `button/`, `image/`, `number/`, `select/`, `sensor/`, `switch/`, `vacuum/` | one entity per file, and `__init__.py` with `PARALLEL_UPDATES`, the registry of classes and `async_setup_entry` |

- **One top-level class per file, with no exceptions**: entities, models,
  TypedDicts, enums and exceptions. A platform is a package even with a single
  entity.
- Group by concept, then by kind. Split a package that starts to mix two
  subjects, and do not repeat its name in the files inside it.
- A package re-exports in `__init__.py` what the outside uses.
- A helper function lives in the file of the class that uses it, or in a file
  named after what it does. `type` aliases live next to the model they
  describe; the JSON ones are in `models/json_types.py`.
- **`__init__.py` of the integration package** wires `async_setup` (action
  registration), `async_setup_entry`, `async_unload_entry` and
  `async_remove_entry`. What they need lives in the packages.

## Models

- A model is a **clean value**: `@dataclass(frozen=True, slots=True)` with
  fields, and at most properties that only read them. A secret field is
  `field(repr=False)`.
- No conversion inside it (`from_api`, `to_dict`), no I/O and no Home Assistant.
  `api/parsers/state_parser.py` turns a poll into a `VacuumState`, inside the
  error boundary of the client. A missing value, or one of another type, is
  `None`, never 0 or `False`.
- `TypedDict` only for what really is JSON: the entry data, the stored map, the
  diagnostics, the attributes and the answers of the cloud. The bindings of
  `spec/addresses/` are TypedDicts as well, since each model writes them as
  literals.

## Entities: one class per entity

- **One class per entity.** Every entity gets its own dedicated class — never
  share a generic class parameterized by an `EntityDescription` subclass with
  callable fields like `value_fn` or `action_fn`. Encode the entity's behaviour
  directly in its class via `@property` and class-level `_attr_*` constants.
  - Don't write a `XiaomiVacuumSensorDescription` subclass with a
    `value_fn` / `action_fn` field.
  - Do write `XiaomiVacuum<Name><Platform>` (e.g. `XiaomiVacuumStatusSensor`,
    `XiaomiVacuumDustArrestButton`, `XiaomiVacuumMopPadBinarySensor`).
- The reason: each entity is a discrete contract; mixing them through a
  generic class hides the contract behind indirection and discourages per-entity
  refinement (icons, state attributes, custom logic).
- **Everything that describes an entity is declared in its class**, the icon
  included: `_attr_icon` when it is fixed, an `icon` property when it follows
  the state. Only names and state labels live elsewhere, in `translations/`,
  because each language has its own; a name typed in the Mi Home app (the custom
  cleaning buttons) is shown as it is. `icons.json` holds only the icons of
  the actions, which Home Assistant reads from there.
- Entities that read one property the same way share a private base
  (`_XiaomiVacuumPropertySensor`, `_XiaomiVacuumSelect`, ...), which reads the
  field of the state named by `_property_name`. The base never chooses by name.

## Naming

- Public classes are prefixed with `XiaomiVacuum`, except the ones of the Xiaomi
  account (`XiaomiCloud…`) and the plain values of `models/` and `spec/`.
- Concrete platform entities end with the entity type:
  `XiaomiVacuumStatusSensor`, `XiaomiVacuumMopPadBinarySensor`,
  `XiaomiVacuumMapImage`.
- Exception classes end with `Error`.
- Private attributes / functions are prefixed with `_`.

## Typing

**Strict typing. No generics, no `Any`.** Mypy (`uv run mypy`) enforces this.

Banned: `typing.Any`, `object` as a value type, bare `dict` / `list` / `tuple` /
`set`, `dict[str, Any]`, `Mapping[str, Any]`.

Required:

- Frozen dataclasses for the models and `TypedDict` for JSON (see "Models").
- Named `type` aliases for recursive / shared shapes: `JsonValue`, `JsonObject`
  in `models/json_types.py`.
- `frozenset[str]` / `tuple[str, ...]` for fixed string collections.
- `cast("XiaomiVacuumConfigData", entry.data)` and the like at the boundaries of
  Home Assistant that hand us a permissive type.

A `# type: ignore[...]` names the rule and has a comment that says why.

## Properties and `__init__`

- **A fixed value is an `_attr_*` constant of the class; a value that can change
  is a `@property`.** `translation_key`, `icon`, `device_class`, `state_class`,
  units and fixed `options` are constants. `unique_id`, `device_info`, `available`
  and the state are properties, and so is what depends on the model
  (`supported_features`, the options of a select).
- **Never assign `_attr_*` in `__init__` or in a method.** State the entity owns
  itself is a private field read by a property.
- When the body of `__init__` would only call `super().__init__(...)`, omit
  `__init__` entirely and let Python inherit the parent.

## Imports

- No `from __future__ import annotations`. Python 3.14 evaluates annotations
  only when they are read, so a name imported under `TYPE_CHECKING` needs no
  quotes. Quotes remain in `cast("Name", value)` and in the brackets of a base
  class.
- Relative imports (`from .module import …`, `from ..models import …`) are the
  convention, and `TID252` is ignored for the whole project.
- Move type-only imports into a `TYPE_CHECKING` block (Ruff `TC001`/`TC003`).
- `noqa` comments are reserved for unavoidable framework constraints (e.g.
  `# noqa: ARG001` for HA-framework callback parameters that must exist but go
  unused). Document the reason inline if non-obvious. Never silence to "make
  ruff happy" — fix the underlying code.

## Docstrings

- Every public class, function, method (including `@property`) and `__init__`
  has a docstring. Ruff enforces this via `D102`/`D107`.
- A single sentence is usually enough. Describe the *contract* or the *why*,
  not the obvious implementation.
- Module-level docstring at the top of every `.py` file.
- Avoid restating the type — the signature already does that.

## Comments

- Default to **no comments**. Add one only when the *why* is not obvious from
  the code: a hidden constraint, a workaround, a subtle invariant, or a
  deliberate type-system override.
- Never describe *what* the code does — well-named identifiers handle that.
- **No section dividers** like `# --- API payloads ---` to group related
  declarations. If a file has so many sections that you feel the need for
  visual separators, split it into multiple files instead.

## Logging

- Each module uses the package-level `LOGGER` from `const.py`
  (`LOGGER: Logger = getLogger(__package__)`); never call `logging.getLogger(...)`
  ad-hoc.
- Use **lazy `%`-formatting**, never f-strings.
- Levels:
  - `debug`: poll summaries, and every ambiguous answer that is accepted.
  - `info`: one-shot lifecycle, such as a session renewed without a sign-in.
  - `warning`: something was lost and the integration goes on (no map, a new fault
    of the robot, a sign-in that is needed).
- **People paste the debug log in public issues.** Never log a token, a request, a
  whole answer, or what `TO_REDACT` hides: names of rooms, ids, paths of maps.
  Describe an answer by its keys (`response_key_names`).
- **An error of `requests` or `aiohttp` quotes the address of the request**, which
  carries the secret that signs it. Clean its text with `sanitized_error_text` and
  raise the clean one `from None`: with `from exception` the traceback prints it.

## Error messages

- Format: `"Failed to <verb> <object>: <cause>"`. Keep them short and grep-able.
- Pre-validate inputs before the network call. What the person got wrong is a
  `ServiceValidationError`; what the vacuum or the cloud failed to do is a
  `HomeAssistantError`. Both have a `translation_key`.
- Wrap raw upstream errors at the boundary of each client, parsing included.
  Everything above only catches these:
  - `XiaomiVacuumApiClientError`, and `…CommunicationError` when the vacuum did not
    answer. An error the vacuum answered with is the plain one.
  - `XiaomiCloudError`, and `XiaomiCloudAuthError` (somebody has to sign in),
    `XiaomiCloudConnectionError` (later it may work) and
    `XiaomiCloudDeviceNotFoundError` (the account does not list the vacuum).

## Coordinators and runtime data

- All state flows through `entry.runtime_data: XiaomiVacuumData`
  (`models/runtime_data.py`), which holds only what the entities, the actions and
  the diagnostics read. Never store integration state in `hass.data`.
- `XiaomiVacuumStateCoordinator` polls the vacuum, `XiaomiVacuumMapCoordinator` the
  map of the cloud and `XiaomiVacuumCustomCleaningCoordinator` the custom cleanings
  saved in the app, each at its own pace. They return frozen models and pass
  `always_update=False`.
- **Entities may exist before the first poll works**, so `coordinator.data` can be
  `None`. The base entity is unavailable then. What runs anyway (restored entities,
  listeners, the rooms) reads it through a local `VacuumState | None`.
- A poll never waits for the cloud. What comes later replaces `data` and calls
  `async_update_listeners()`; `async_set_updated_data` would postpone the next poll.
- Failures map to `UpdateFailedUnreachable` when nobody answered and `UpdateFailed`
  otherwise, always with a `translation_key`. There is no grace period.
- Every command goes through `_async_command` of the base entity, which uses
  `async_run_command`.
- Platforms declare `PARALLEL_UPDATES`: `0` when they only read and `1` when they
  send commands.

## Config flow, issues and diagnostics

- `config_flow.py` carries the steps; the forms are in `flows/`. There is no update
  listener: reauth and reconfigure reload through `async_update_reload_and_abort`,
  and what the entry learns while it runs is stored without a reload.
- A step that is not a progress never returns `async_show_progress_done`: Home
  Assistant would call the next step with the same input, in a loop.
- `issues/` holds one file per issue. The id of an issue contains the entry id, and
  the issue goes away with the entry. `is_fixable=True` is only for an issue whose
  flow fixes something, and needs a `repairs.py`.
- `diagnostics.py` returns `XiaomiVacuumDiagnosticsPayload`. What identifies the
  house goes into the `TO_REDACT: frozenset[str]` constant. They also work for an
  entry that is not loaded.

## Translations

- `en.json` is the source; every other locale keeps the same keys and placeholders
  (`tests/test_translations.py`).
- Issue strings live under `issues.<issue_id>`; flow strings under
  `config.step.<step_id>`; entity names under `entity.<platform>.<key>.name`; errors
  shown to the user under `exceptions.<key>.message`; other texts under `common`.
  Every form field has a `data_description`.
- The healthy state of the error sensor is `OK` in every language, because
  automations compare the state with it.

## Pre-commit hooks

`pre-commit` is a dev dependency (`pyproject.toml`) and `.pre-commit-config.yaml`
runs ruff format, ruff check and mypy as **local hooks through `uv run`**, so
every commit uses the exact tool versions pinned in `pyproject.toml`/`uv.lock` —
the same ones CI resolves. Never switch these to mirrored hooks
(`ruff-pre-commit`, `mirrors-mypy`): a mirrored hook carries its own version
pin that silently drifts from the project's. Install once per clone:

```bash
pre-commit install
```

The hook runs the same lint gates as CI on every commit. Skip it only on
emergency `git commit --no-verify` and immediately re-run `scripts/lint` (or
the equivalent direct commands).

## Conventional commits

All commits follow [Conventional Commits](https://www.conventionalcommits.org/),
which Release Autopilot parses to bump the version and write the release notes
and `CHANGELOG.md`:

| Type | Meaning | Bump |
|---|---|---|
| `feat` | New feature | minor |
| `fix` | Bug fix | patch |
| `perf` | Performance improvement | patch |
| `deps` | Dependency bump | patch |
| `docs` | Documentation only | none |
| `refactor` | Refactor without behavior change | none |
| `test` | Test-only change | none |
| `ci` | CI / tooling change | none |
| `chore` | Anything else (rarely) | none |

- Subject line: imperative mood, lowercase, no trailing period.
- Use scopes when useful: `fix(map): handle missing cloud token`.
- A `BREAKING CHANGE:` footer (or `!` after type) bumps the major version.

## Linting and verification

- Ruff configuration lives in `pyproject.toml` (`[tool.ruff]`) with `select = ["ALL"]`.
- Mypy configuration lives in `pyproject.toml` (`[tool.mypy]`). Run both with
  `uv run ruff check .` and `uv run mypy`.
- After every change run `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy` and `uv run pytest`.
  Both gates mirror CI. `scripts/lint` is a thin wrapper that only chains
  these four commands — running it or running the commands directly is
  equivalent; the wrapper exists so CI, docs and local habits share one
  source of truth.
- Tests live in `tests/`, mirroring the production layout. The 90 % coverage
  gate (`pyproject.toml`, `[tool.pytest.ini_options]`) prevents untested code
  from sneaking in. When a test
  exercises a state that is impossible under the new types, update or remove
  it — never weaken the type to satisfy the test.
- Tests use invented data only, and fake the edge instead of the integration:
  `tests/vacuum_device.py` replaces the transport of the SDK and
  `tests/xiaomi_cloud.py` the HTTP requests. Make them fail the way the real ones do.
