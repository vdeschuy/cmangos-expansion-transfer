# Brief: cmangos-expansion-transfer

## Overview

CMaNGOS runs Classic, TBC and WotLK as separate server trees. Each expansion has its own character database schema and its own content IDs, so a character is tied to the expansion that created it. A player who wants to play the content in order — or keep a snapshot of a character in an earlier expansion — has to move rows between those schemas by hand.

That manual move is not a table copy. The schemas differ (tables and columns are added, removed or renamed), spell IDs were renumbered between expansions, and items, quests, factions, talents, PvP, guilds, mail and GUID allocation all need a decision. The existing CMaNGOS tools are same-expansion only: `.pdump` carries a source revision guard and expects the target schema to match, and the community importers target a modern client into the same expansion. There is no maintained CMaNGOS tool for cross-expansion conversion.

## Actors

- **Primary: CMaNGOS server admins** who run more than one expansion stack and need to move a single character between them. They are comfortable with MySQL or MariaDB, server trees and scheduled downtime, and they need a reviewable report and a backup before anything is written.
- **Secondary: players on those servers** who want to continue a character in a different expansion, or keep a snapshot in an earlier one. They do not run the tool; the admin does it for them.
- **Maintainers and contributors** who add or adjust schema maps, spell/item aliases and per-direction policies when CMaNGOS or the content databases change. They need the decisions to be explicit and testable.

The first operator is the project owner, running Classic, TBC and WotLK on one host, but the tool and its documentation are written for other admins from the first release.

## Goals

A CMaNGOS admin can copy one character between supported expansion databases and get a playable character in the target expansion, without hand-editing SQL and without silently losing anything.

For every supported direction:

- `plan` reads the source character and writes a reviewable report listing every row kept, mapped, dropped or reset, including the target IDs used for remapped spells and items. It writes nothing to either database.
- `apply` creates the target character on the requested account with the expected level, race, class, appearance, money, homebind, inventory and bank, skills, quests, reputation, spells and action bars — except for the losses listed in the report.
- Every kept item, quest and spell resolves against the target content data (world database and DBC). There are no orphaned item rows, no rows pointing at source GUIDs, and no invalid spell or action references.
- The source character is unchanged and still playable. The terminal output records the source GUID, the target GUID and the backup path.
- The target character logs in and the target server starts with `World initialized` and no database errors.
- Ineligible characters are refused before any write: level above the target cap, race or class unavailable in the target, source character online, target server running, missing target account, a target name already in use, or an unexpected target schema version.
- A backup of the target characters database makes the operation reversible before the character has been played.
- A target name collision is an error that names the existing character. The tool deletes no character; the admin removes the existing one with the server's own character deletion before copying.
- Every deletion or overwrite is explicit and confirmed; nothing destructive is a default.

The project supports the forward chain Classic → TBC → WotLK and the reverse chain WotLK → TBC → Classic, all in best-effort mode: every loss is reported and accepted, not hidden. Delivery order: the first release is TBC → Classic; after that, the upward directions (Classic → TBC, TBC → WotLK) come before the remaining downward direction (WotLK → TBC).

The repository also passes its own checks without a running server, so a maintainer can change a mapping and know the schema and ID rules still hold.

## Constraints

- **Environment.** One admin host with the CMaNGOS server trees reachable on the local filesystem. Source and target locations are supplied through configuration; no home directory or directory layout is assumed. Remote databases are not required for the first release.
- **Runtime.** Python 3.11+ with the standard library only, plus the MySQL or MariaDB client already used by the server. No third-party Python packages, no network services, no web lookups.
- **Configuration.** Database names, credentials, core paths and DBC locations are read from the admin's configuration, not hardcoded. The tool ships with an example configuration, not a default that points at a particular machine.
- **Supported schemas.** The tool targets the character, world and realmd schema versions of the CMaNGOS revisions in the server tree. It refuses an unknown or mismatched schema version instead of guessing.
- **Content data.** Full spell, item, quest, enchantment, faction and title validation needs the target world database and DBCs. If they are missing, the tool fails before writing rather than skipping validation.
- **Downtime.** The source character must be offline for the snapshot and the target server must be stopped for `apply`. The tool does not hot-copy a live character.
- **Safety.** The source database is read-only in copy mode. Before any target write, the tool takes a backup of the target characters database. A target name collision is an error; the tool deletes no character, and the admin removes the existing one with the server's own character deletion before copying.
- **Scale.** One character per run, in one target transaction. Bulk migration, long-running locks and cross-server orchestration are not required.
- **Maintenance.** Schema maps, spell and item aliases, and direction policies are data files, not code branches. They must be testable without a running server and updated when CMaNGOS or the content databases change.
- **No core changes.** The tool works on the databases and DBCs; it does not require patching or rebuilding CMaNGOS.

## Out of scope

- **Whole-server or account migration.** One character per run. Accounts, realms, guilds, auctions and mailboxes are not first-class objects.
- **Lossless conversion.** Content that does not exist in the target expansion is dropped, not invented. Expansion-only systems — talents, PvP, achievements, glyphs, instance locks, guild, mail — are reset or dropped and reported.
- **Bulk or scheduled transfers.** No batch mode, daemon or cron integration.
- **A GUI or web service.** The interface is a command-line tool for admins.
- **Hot migration.** No live-character copy. The source is offline and the target server is stopped.
- **Client-side data.** Macros, addons, keybinds, UI settings and WTF files are not transferred.
- **Core changes.** No CMaNGOS patch, rebuild or upstream feature is required, and the tool does not edit the world or content database.
- **Direct jumps between Classic and WotLK.** The supported chains move one expansion at a time.
- **Source deletion or retirement.** Copy mode leaves the source untouched; the tool does not delete or retire the source character.
- **A built-in rollback command.** The pre-apply backup is the rollback path for the first release.
- **Optional guild, mail or auction transfer.** They are always dropped for now; no opt-in flags are planned.
- **A backup or disaster-recovery replacement.** The tool takes a safety backup, but the admin remains responsible for server backups.
