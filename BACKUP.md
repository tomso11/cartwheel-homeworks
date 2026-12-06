# BACKUP: Cartwheel raw data and Langfuse state

Created December 5, 2026 before any Docker/Langfuse cleanup.

**Private local backup:**
`/Users/tsoracco/Projects/cartwheel-backups/2026-12-05-215844/`

The folder is outside this Git repository. Its `BACKUP-MANIFEST.json` lists
the source, size, and SHA-256 checksum of each item. The manifest itself has
SHA-256 `35adbe9c3bce8514bdf71384c223acc342a3f14acf1ee8365a1c6bded39cc642`.
All eight copied files and archives passed checksum verification; each of the
four Docker archives also passed a tar listing check. The backup is about
751 MB and is readable only by the local user account.

Included:

- Complete Homework 3 trace export (`traces/support_traces.json`), which Git
  ignores: 250 scenarios, 375 traces, zero missing scenario IDs.
- Raw OpenRouter activity CSV used to establish Homework 9 customer-token
  costs. The committed derived match table remains in `profile/results/`.
- Local Cartwheel world database and CLI session database.
- All four stopped Langfuse Compose volumes: Postgres data, ClickHouse data,
  ClickHouse logs, and MinIO data. Together they preserve the Langfuse traces,
  scores, project state, and dashboard data that were not fully exported into
  Git.

**Do not commit or upload the private backup folder.** The Docker archives can
contain local Langfuse credentials and trace contents. This same-machine copy
protects against deleting Docker volumes; it is not an off-device disaster
recovery backup. The Docker volumes were not deleted when this record was made.

The project code, HW8/HW9 measurements, HW9 decisions, and derived cost profile
are versioned in Git. See `homework/module-5/hw9-decisions-and-lessons.md` for
the selected baseline, cascade decision, and skipped video.
