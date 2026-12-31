# Season archive and winter parking

The 2026 sale is closed. The public site, /admin and old management links show a short thank-you notice. Direct API signup, recovery, management and organizer routes are blocked. The one-minute mail worker schedule is disabled and both API/mail email flags are false. SES bounce/complaint processing remains available for any delayed delivery feedback.

## What is preserved

- Source code and the last active release tag `season-2026-final` in GitHub. No volunteer data is stored in GitHub or Actions artifacts.
- A private, SSE-S3 encrypted archive bucket `tream-620144980370-archives`, blocked from all public access. No CloudFront distribution or application runtime role can read this bucket.
- `seasons/2026/<timestamp>-<workflow-run>/records.json.gz`: final event, shift and booking records, including canceled commitments. Management tokens, token hashes and notification credentials are excluded.
- `volunteers.csv.gz`: private roster/contact export; `schedule.json.gz`: reusable shift settings; `manifest.json`: record counts and SHA-256 checksums. The closure workflow summary identifies the exact directory.
- The original DynamoDB table and its original TTLs, 1-day recovery window and deletion protection. No source bookings, consent/public-display choices, or organizer accounts are deleted by closure.
- Domain, TLS certificate, Cognito accounts, SES verification, feedback/suppression infrastructure and Terraform state remain in place. Idle request-based resources cost very little, but hosting/storage/DNS charges are not guaranteed to be zero.

The archive lifecycle expires every object under `seasons/2026/` on **March 6, 2029 UTC**, conservatively before the original 27-month booking ceiling. S3 expiry is asynchronous; application source records retain their existing expiry checks and DynamoDB TTL. Do not create indefinite snapshots or retain downloaded copies past that deadline. The archive bucket is not versioned, avoiding hidden retained object versions.

## Access the archive

Sign in to the owner's AWS account, open S3 → `tream-620144980370-archives` → `seasons/2026/` and use the latest verified manifest directory. Download only as needed. Verify each compressed file's SHA-256 against the manifest before use. CSV spreadsheet formula prefixes are escaped. Archive data is private; do not attach it to GitHub issues, a public repository, or a public webpage.

The normalized records are for historical reference/migration. They deliberately omit management credentials and must not be blindly imported as live bookings. Existing active-source credentials remain inaccessible while the closed switch is set; do not re-enable old-year management links when preparing a new season.

## Returning for 2027

1. Start from the repository and retained Terraform state. Keep `config/season.json` closed and `season_closed=true` while preparing the next season. The normal deploy workflow skips application deployment while the committed season config is closed.
2. Copy `schedule.json.gz` into a working schedule, then confirm the new dates, hours, capacities, overflow, partial-attendance rules, locations and optional task choices with organizers.
3. Prepare a **fresh new-season table/registry** or an explicit year-aware migration. Carry forward unexpired minimal delivery-suppression records from the preserved source table, keeping their original expiry. The current implementation deliberately still has 2026 references in `backend/admin.py`, `backend/store.py`, `scripts/seed_schedule.py`, the unloading migration, frontend local fixtures and legacy operation helpers. Update year/registry/expiry calculations together. Never point 2027 signups at the 2026 registry or rerun the old correction/reset helpers against archived data.
4. Retain the 2026 archive and source table under their original TTLs; do not extend retention by restoring or editing them. Import contact information only with the appropriate invitation preferences; historical retention is not permission for automatic outreach. No annual campaign is scheduled by closure.
5. Confirm organizer access, 12-hour sessions, SES production status and DNS, the 1024 MB API setting, 25 requests/sec API throttle, mail throughput and monitoring. Inbox alerts were deferred and still need enabling before relying on them.
6. Test the new season using an isolated table and fake/simulator mail. Verify book/change/cancel/recovery, privacy, partial attendance, capacity concurrency, mobile Safari and closure/reopen behavior. Review the infrastructure plan for accidental deletion or old-year data use.
7. After validation, set Terraform `season_closed=false` and update `config/season.json` to active/new year in the same reviewed release. The CloudFront function will restore the board and organizer routes; the API will enable writes and the mail schedule will resume. Publish and verify the new-season frontend. Keep the closure notice available as the emergency parking page.

Closure is performed by the manual **Archive and close volunteer season** workflow. It publishes the notice first, applies a narrowly checked Terraform plan, waits for prior requests to drain, then creates and reads back private archive files with checksums. It never runs schedule seeding, contact migrations, test signups or cancellation emails. Re-running closure creates another dated, verified archive directory with the same fixed retention deadline; it does not delete original records or silently reopen the site.

## Verified 2026 receipt

Closure completed December 31, 2026. The verified archive is `s3://tream-620144980370-archives/seasons/2026/20261231T134156Z-52974685726/`. It contains 120 booking records (116 active at close, four canceled), 17 shift records and the event registry. These are signup commitments, not an attendance count. `config/season-archive.json` stores this non-personal locator and receipt so retrieval does not depend on expiring GitHub Actions logs.

All archive files were downloaded back through S3 and checked against their uploaded SHA-256 hashes; source business records were checked unchanged before and after archival. Both canonical and legacy site root/admin/management paths showed the notice; API schedule returned no roster, and attempted signup/management actions returned season-closed responses. No cancellation or season-close email was sent.

CSV arrival/departure fields use decimal hours in America/New_York (for example, 9.5 means 9:30 a.m.). The JSON booking records retain UTC timestamps for precise migration/reference. The reopening guide is preserved with the `season-2026-archived` release tag.
