# Technical analysis: Plan one character copy

## Summary

This story adds a read-only `plan` command. It reuses the stack validation from story 01, resolves one TBC character by name and one target account, checks eligibility, classifies every source row the copy would touch, and writes a Markdown report. Nothing is written to either database.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Configuration | `config.py` — `StackConfig`, `Config`, `load_config` | One TOML file with `[source]` and `[target]`; stack only, no character. |
| Database client | `db.py` — `DatabaseClient`, `find_mysql_client` | One query per client invocation, password in a private defaults file; one client program for both stacks. |
| Schema checks | `schema.py` — `expected_versions`, `read_versions`, `require_current_versions` | Compares each database to the newest `required_*` column in the core tree. |
| DBC checks | `dbc.py` — `DbcHeader`, `read_dbc_header`, `read_record_ids`, `require_dbc_set` | Header checks plus race and class sentinels; first field of each record only. |
| Stack validation | `validate.py` — `StackReport`, `ValidationReport`, `validate` | Resolves both clients, checks both stacks, returns the report. |
| CLI | `cli.py` — `main`, `_build_parser`, `_format_stack` | `validate` is the only subcommand; prints the report, maps errors to exit codes. |

## Proposed changes

### Command and report file

- `cli.py`: add a `plan` subcommand next to `validate`, with `--config`, `--character`, `--account` and `--report`.
- `validate/`: unchanged for its own command; `plan` calls `require_valid_config` and then `validate_stacks` on the clients it opened, so a bad stack stops before any character read.
- `plan/` (new): `plan(config, character_name, account_name, report_path)` resolves the character, checks eligibility, builds the row classifications and writes the report.
- The terminal summary reuses `cli.py`'s error boundary: stdout for the summary, stderr for the first error, exit 0/2/3.

### Source rows in scope

Tables whose rows belong to the character and are planned:

| Group | Tables | Key |
| --- | --- | --- |
| Character row | `characters` | `guid` |
| Character state | `character_action`, `character_aura`, `character_declinedname`, `character_homebind`, `character_inventory`, `character_queststatus`, `character_queststatus_daily`, `character_queststatus_weekly`, `character_queststatus_monthly`, `character_reputation`, `character_skills`, `character_spell`, `character_spell_cooldown`, `character_account_data`, `character_gifts` | `guid` |
| Pets | `character_pet`, `character_pet_declinedname`, `pet_aura`, `pet_spell`, `pet_spell_cooldown` | `character_pet.owner`, then the pet id |
| Items | `item_instance`, `item_text`, `item_loot` | `item_instance.owner_guid`, then the item guid |

These character-owned tables are dropped and itemised in the report, with the reason:

| Table | Reason |
| --- | --- |
| `corpse` | Usually on a TBC map that Classic does not have. |
| `character_battleground_data` | Live server state for a battleground that does not exist in Classic. |
| `character_instance` | TBC instance bindings. |
| `character_social` | Friends are source GUIDs with no meaning in the target. |
| `pvpstats_players` | The battleground rows it references are global, and the history has no Classic meaning. |
| `character_stats` | Written for external tools only; the core recalculates real stats on login (`Player.cpp`, `_SaveStats`). |

Not transferred, listed as one category each in the report rather than row by row:

| Category | Tables |
| --- | --- |
| Guild and arena | `guild`, `guild_*`, `arena_team`, `arena_team_member`, `arena_team_stats`, `petition`, `petition_sign` |
| Group | `groups`, `group_member`, `group_instance` |
| Mail and auction | `mail`, `mail_items`, `auction` |
| Account-level | `account_data`, `account_instances_entered`, `character_tutorial` |
| Server state | Everything else, including `world`, `instance*`, respawns, `saved_variables`, `ahbot_items`, `gm_*`, `bugreport` and the version table |

### Location and corpse reset

- Reset the position from the target world database: `SELECT map, zone, position_x, position_y, position_z, orientation FROM playercreateinfo WHERE race = <race> AND class = <class>`. The row always exists, because an ineligible race or class was refused earlier.
- Reset `characters.map`, `characters.zone`, `characters.position_x/y/z` and `characters.orientation`. Also reset the transport columns `trans_x/y/z/o` and `transguid`, and clear `taxi_path`, so no saved transport or flight is resumed.
- Reset `character_homebind` to the same map, zone and coordinates. The row is updated, not deleted, so the hearthstone always has a destination.
- Drop `corpse` and never read it for the copy. A dead source character logs in resurrected at the start position through the core's `Player::LoadCorpse` fallback.
- Report the position reset, the hearth reset and the dropped corpse as itemised resets and drops.

### Names and ID resolution

- `dbc.py`: add `read_record_names(dbc_file_path, name_field_index) -> dict[int, str]`. The string block starts at `HEADER_SIZE + record_count * record_size`; the name field is a byte offset into it, NUL-terminated. An empty name means "no name".
- `NAME_FIELD_INDEXES` is a nested table, expansion then file, so a new expansion or a changed client build only adds an entry:

| File | Classic | TBC | WotLK |
| --- | --- | --- | --- |
| `Spell.dbc` | 120 | 127 | 136 |
| `Faction.dbc` | 19 | 19 | 23 |
| `TaxiNodes.dbc` | 5 | 5 | 5 |
| `CharTitles.dbc` | file absent | 2 | 2 |
| `SkillLine.dbc` | 3 | 3 | 3 |
| `ItemRandomProperties.dbc` | 1 | 1 | 1 |

- Items, quests and creatures are named from the world database. Only the records one character can refer to are read: the source query is `entry IN (<referenced IDs>)`; the target query is `entry IN (<referenced IDs>) OR name IN (<source names>)`, so it still finds a record that only matches by name. A category with no references is not queried at all.
- Every index inverts its names once (`ids_by_name_category`), so a name lookup is a dictionary hit instead of a scan of every target record.
- Dropped content is named from the source stack; kept and mapped content from the target.
- The rule is direction-agnostic. "Source" and "target" are always `config.source` and `config.target`, so the same code serves TBC → Classic now and the later directions:
  - **Keep** when the same ID exists in the target and has the same name.
  - **Map** when the target has no such ID, or the ID has a different name, but exactly one target record carries the source name; report source ID → target ID.
  - **Drop** when neither holds and the row exists only for that content: spell, aura, quest, reputation, title, skill, action.
  - **Reset** when a kept row holds a reference that cannot be resolved: button cleared, enchant slot zeroed, random property zeroed, chosen title cleared.
- The required DBC set gains `SkillLine.dbc` and `ItemRandomProperties.dbc` for every expansion; both are present in all three live sets. `CharTitles.dbc` stays TBC and WotLK only.

### Character row columns

| Column(s) | Treatment |
| --- | --- |
| `guid`, `account` | New GUID and target account id, assigned when the plan is applied. |
| `name`, `race`, `class`, `gender`, `level`, `xp`, `money`, `playerBytes`, `playerBytes2`, `totaltime`, `leveltime`, `totalHonorPoints`, `todayHonorPoints`, `yesterdayHonorPoints`, `totalKills`, `todayKills`, `yesterdayKills`, `fishingSteps`, `actionBars`, `exploredZones`, `stable_slots` | Kept unchanged. |
| `map`, `zone`, `position_x/y/z`, `orientation`, `trans_x/y/z/o`, `transguid`, `taxi_path` | Reset to the target `playercreateinfo` location; travel cleared. |
| `online`, `playerFlags`, `dungeon_difficulty`, `cinematic`, `logout_time`, `is_logout_resting`, `rest_bonus`, `resettalents_cost`, `resettalents_time`, `extra_flags`, `at_login`, `death_expire_time`, `arenaPoints`, `drunk`, `equipmentCache`, `grantableLevels`, `deleteInfos_Account`, `deleteInfos_Name`, `deleteDate` | Reset to 0, empty or NULL. |
| `health`, `power1`…`power5` | Set to the column maximum; the core clamps to the recalculated maximum on login. |
| `taximask` | Kept; the target server masks the bits to its own taxi nodes when it loads the character. |
| `knownTitles`, `chosenTitle` | `chosenTitle` is a bit index into `knownTitles`, not a `CharTitles` record ID. Both are kept unchanged when the target has the columns, since the core clears a chosen bit it does not know. A target without the columns (Classic) reports titles as not transferred. |
| `watchedFaction` | Not a faction ID but the client's watched-reputation index. Reset to -1, no watched faction, because the reputation list is filtered anyway. |
| `ammoId` | Item entry, kept if the item exists in the target, else 0. |

### Child tables

- `character_action`: kept when its target resolves — type 0 against `Spell.dbc`, type 128 against `item_template`. Types 64/65 are kept as they are: the per-character macro cache is part of `character_account_data` and travels with the character, and a stale macro link is harmless. Otherwise dropped and reported as a cleared button.
- `character_aura`: spell resolved, else dropped.
- `character_spell`: resolved, else dropped. All `character_spell_cooldown` rows are dropped; a copied character starts without cooldowns.
- `character_queststatus*`: quest exists in the target `quest_template`, else dropped.
- `character_reputation`: faction exists in the target `Faction.dbc`, else dropped.
- `character_skills`: skill exists in the target `SkillLine.dbc`, else dropped.
- `character_inventory`, `item_instance`: entry exists in the target `item_template`, else the item is dropped; contents of a dropped bag go with it. `enchantments` and `randomPropertyId` resolve against `SpellItemEnchantment.dbc` and `ItemRandomProperties.dbc`; an unresolved reference is zeroed. `creatorGuid` and `giftCreatorGuid` are cleared so no source GUID survives. `item_text` follows its item.
- `character_gifts`: kept only while its item is kept.
- `character_pet`: entry exists in the target `creature_template`, else the pet and its `pet_aura`, `pet_spell`, `pet_spell_cooldown` rows are dropped. Pet spells resolve like character spells. Every `pet_spell_cooldown` row of a kept pet is dropped and itemised with the pet's name. `abdata` holds ten (type, action) pairs: a command slot is kept, a spell slot resolves like a spell, a lost spell clears its slot, and a string that does not parse resets the whole bar.
- `character_declinedname`, `character_account_data`: kept unchanged, and counted per table so the report shows the rows exist.

### Modules and report

- `cli.py`: a `plan` subcommand with `--config`, `--character`, `--account` and `--report`. It calls `plan.plan`, which refuses an existing report file before any work (exit 2), and prints the terminal summary.
- `plan/command.py`: `plan(config, character_name, account_name, report_path) -> PlanSummary`. It opens one read-only `DatabaseClient` per stack and validates them with `validate.validate_stacks`, so validation and the character reads share the same connections. Then resolution, eligibility, classification and rendering.
- `plan/command.py` also holds `LEVEL_CAPS`, one cap per expansion, and `require_eligible_character(character, target_expansion, target_races, target_classes)`; the cap comes from the target expansion, never from a fixed direction.
- `plan/model.py`: `CharacterPlan`, `PlanSummary`, `TargetAccount`, `ExistingTargetCharacter`, `DroppedTable`, `NotTransferredCategory` and their constant lists. `plan/__init__.py` re-exports the command and the plan types, so callers keep importing from `plan`.
- `character.py`: `CharacterSummary`, `SourceCharacter`, `read_character_summary(client, characters_db, character_name)` — the `characters` query and the child-table reads.
- `reference.py`: `ReferenceIndex` holding one `CategoryReferences` per category — `record_ids`, `names_by_id`, and the derived `ids_by_name` — plus `Decision`, `Resolution` and `resolve_source_id(category, source_id, source, target)`; the world-database names are added here too.
- `classify.py`: applies the keep/map/drop/reset rule to a `SourceCharacter` and produces a `Classification` — itemised `PlanEntry` rows for everything not kept, plus the kept count per table.
- `start_location.py`: `StartLocation`, `read_start_location(client, world_db, race, class_id)` — the target `playercreateinfo` row that the position and hearth resets point at. A missing row is a validation error naming the race and class.
- `report.py`: `render_report(character_plan) -> str`, with sections: character, account and target header; summary counts; kept rows per table; mapped; dropped; the dropped tables with their reasons; reset; and the not-transferred categories. The dropped tables sit outside the summary counts because the plan never reads their rows. Entries are sorted by table, ID and note so two runs render identically.

### Module layout

Once the `plan` command works, the flat modules are grouped by command as one behaviour-neutral commit, before the reviews:

```text
cmangos_expansion_transfer/
  cli.py
  errors.py
  config.py
  db.py
  dbc.py
  validate/       __init__.py, command.py, schema.py
  plan/           __init__.py, command.py, model.py, character.py,
                  reference.py, report.py, start_location.py
  plan/classify/  __init__.py, composition.py, entries.py, child_tables.py,
                  actions.py, cooldowns.py, items.py, kept_tables.py,
                  pets.py, referenced.py, character_row.py
```

`config`, `db` and `dbc` stay at the top because both commands use them. The suite proves the move; behaviour does not change with it.

`classify.py` grows one group of helpers per row type, so it becomes a package with one module per group: `child_tables` (spells, auras, reputation, skills, quest status), `actions`, `cooldowns`, `items`, `kept_tables`, `pets`, `talents` and `character_row`. `talents` drops every `character_spell` and `character_aura` row whose spell is granted by `Talent.dbc`, and every action button that points at one, so the target starts with all talent points free; `read_talent_spell_ids` in `dbc.py` collects fields 4 to 12 of each `Talent.dbc` record.

`plan/enchantments.py` rebuilds an item's `enchantments` string in the target's layout: `EnchantmentLayout` records the slot count and the slots a random property occupies per expansion (Classic 7 slots, property 3–5; TBC 11 slots, property 8–10), `layout_for(expansion)` returns one, and `translate_enchantments` keeps the permanent and temporary slots, moves a random property's three enchants to the target's property slots, and drops every slot the target cannot hold (sockets, bonus slots, suffix slots). The source layout is inferred from the stored slot count. `entries.py` holds `PlanEntry`, `Classification`, `merge_classifications` and `count_by_decision`, `composition.py` holds `classify_character`, and `__init__.py` re-exports them and every `classify_*` function, so callers keep importing from `plan.classify`.

## Data and interfaces

- CLI: `cmangos-expansion-transfer plan --config PATH --character NAME --account NAME --report PATH`.
- Exit codes unchanged: 0 complete plan, 2 config or usage error (including an existing report file), 3 validation or eligibility failure.
- `config.py` is unchanged; the character and account are per run, not stored.
- New types, all frozen dataclasses except the enum:
  - `Decision`: `KEPT`, `MAPPED`, `DROPPED`, `RESET`, in `reference.py` with `Resolution` and `resolve_source_id`.
  - `CharacterSummary`: `guid`, `name`, `account`, `level`, `race`, `class`, `online`.
  - `SourceCharacter`: `summary`, `character_row`, `character_child_rows_by_table`.
  - `Resolution`: `decision`, `target_id`.
  - `PlanEntry`: `category`, `table_name`, `source_id`, `source_name`, `target_id`, `decision`, `note`.
  - `CharacterPlan`: `character` (a `CharacterSummary`), `source_expansion`, `target_expansion`, `account` (a `TargetAccount`), `entries`, `kept_by_table`, `dropped_tables`, `not_transferred`.
  - `DroppedTable`: `table_name`, `reason`; `NotTransferredCategory`: `label`, `tables`. The talents category joins the not-transferred list.
  - `PlanSummary`: `character_name`, `source_guid`, `account_name`, `report_path`, `kept`, `mapped`, `dropped`, `reset`.
- `db.py` gains `sql_text_literal(text) -> str`.
- `dbc.py` gains `read_record_names(dbc_file_path, name_field_index) -> dict[int, str]` and `NAME_FIELD_INDEXES`.
- `REQUIRED_DBC_FILES` gains `SkillLine.dbc` and `ItemRandomProperties.dbc` for every expansion.

## Migration and compatibility

- No database schema or data migration. `plan` only reads.
- Story 01's `validate` starts requiring `SkillLine.dbc` and `ItemRandomProperties.dbc`; both live sets have them, and the story 01 DBC fixtures and tests grow by two files.
- The report is a review artifact. `apply` in story 03 rebuilds the plan from the same code rather than parsing the file, so the file format can change without a migration.
- The name-field table covers Classic, TBC and WotLK, so later epics only add pairs to `SUPPORTED_PAIRS`; this story still accepts only TBC → Classic.

## Risks

| Risk | Mitigation |
| --- | --- |
| Spell, item or faction names repeat (ranks, variants), so name mapping is ambiguous. | Map only when exactly one target record has the name; otherwise drop and say so in the report. |
| Source and target DBC locales differ, so names do not match. | Same-ID-and-name still keeps identical content; mismatches are reported, and the operator can rerun with matching locale files. |
| `exploredZones` keeps bits for areas Classic does not know. | The client ignores unknown area bits; if the map shows artifacts, reset the field in a follow-up. |
| `stable_slots` may exceed the Classic maximum. | Keep it; the value is small, and the client clamps the stable UI. |
| Pet action-bar data (`character_pet.abdata`) may reference dropped spells. | Resolved: each spell slot is resolved, a lost spell clears its slot, and an unparseable bar is reset; see the child-table rule above. |
| A dropped bag could orphan its contents. | Drop the bag and everything inside it, as one reported group. |
| `character_account_data` macros may link to TBC items or spells. | Keep the text; a macro with a stale link is visible in game but harmless. |
| `CONVERT(X'…' USING utf8)` depends on the connection charset. | The client is invoked without a charset override, and the tables are utf8; test an accented name. |

## Test strategy

- Unit tests fake `DatabaseClient` and build synthetic DBC files, as story 01 does; no live database or game data.
- `test_dbc.py`: `read_record_names` on a synthetic string block; the two new required files; the per-expansion index table.
- `test_db.py`: `sql_text_literal` for plain, quoted and accented text.
- `test_character.py`: name resolution, missing and duplicate names, child-table queries by GUID.
- `test_reference.py`: keep, map by unique name, ambiguous name, missing ID, world-database names.
- `test_classify.py`: each row type, bag cascade, action cleared, cooldown reset, title and faction masks, position and hearth reset.
- `test_report.py`: section order, counts, deterministic ordering, names on dropped rows.
- `test_cli.py`: `plan` arguments, existing-report refusal, exit codes, summary line.
- Live acceptance: plan Roshkosh against the real TBC and Classic stacks, review the report, and confirm both databases are unchanged.
