# App Registry & Multi-Cloud Backup Management
## Complete Development Tasks & Expected Results

**Project:** Cockpit Infrastructure Management  
**Feature:** App Registry + Backup Status  
**Storage Providers:** Google Cloud Storage, iDrive e2, Cloudflare R2  
**Architecture:** Laravel + Server Backup Agent + S3-Compatible Storage  
**Timezone:** Asia/Phnom_Penh  
**Development Approach:** Phase-based implementation

---

# 1. Project Overview

## 1.1 Objective

Build a centralized App Registry and Multi-Cloud Backup Management system inside Cockpit.

The system must allow administrators to:

- Register every running brand application.
- Identify which product and brand each application belongs to.
- Track application domains, branches, servers, IP addresses, databases, and environments.
- Configure multiple backup storage providers for each application.
- Monitor backup status independently for every storage target.
- Detect missing, delayed, failed, or suspiciously small backup files.
- Send backup alerts through Lark.
- Monitor backup health through the System Health dashboard.
- Record and verify monthly restore tests.
- Generate centralized backup reports.

## 1.2 Main Architecture

The system consists of five main components:

1. **App Registry:** Stores all running application instances.
2. **Backup Target Management:** Manages Google Cloud, iDrive e2, and Cloudflare R2.
3. **Backup Agent:** Executes backup operations on application servers.
4. **Backup Monitoring:** Verifies uploaded files and monitors backup health.
5. **Reporting & Alerts:** Provides Lark notifications, dashboards, and restore records.

## 1.3 Naming Convention

All applications must follow:

`{product}-{brand}-{env}`

Examples:

- `rtp-cgg-prod`
- `rtp-cgg-staging`
- `minigames-hacksaw-prod`
- `panel-gds-prod`

Rules:

- Lowercase only.
- Use hyphens as separators.
- No spaces.
- No duplicate application names.
- The name must be generated automatically.
- Administrators cannot manually override the generated name.
- The name must be used consistently across the database, backup paths, backup filenames, and Lark notifications.

---

# 2. Phase 1 — App Registry

**Objective:** Build a centralized registry of all application instances before implementing automated backups.

## Task 1.1 — Database Schema: Apps Table

Create a new `apps` database table.

### Required fields

| Field | Type | Description |
|---|---|---|
| id | BIGINT | Primary key |
| name | VARCHAR | Generated application name |
| product_id | BIGINT | Related product |
| group_id | BIGINT | Brand/group identifier |
| product_branch_id | BIGINT NULL | Related product branch |
| environment | VARCHAR | Production, staging, development |
| server_id | BIGINT | Related server |
| db_name | VARCHAR | Database name |
| db_engine | VARCHAR | MySQL, PostgreSQL, etc. |
| storage_path | VARCHAR | Application storage directory |
| notes | TEXT NULL | Additional information |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last update |
| deleted_at | TIMESTAMP NULL | Soft deletion |

### Development requirements

- Create Laravel migration.
- Create App model.
- Configure relationships.
- Implement soft deletes.
- Add database indexes.
- Add unique validation for application names.
- Validate related product, brand, branch, and server records.

### Expected result

- The system can store and retrieve application registrations.
- Each application has a unique generated name.
- Deleted applications remain available in historical audit records.
- Applications are correctly associated with their product, brand, branch, and server.

## Task 1.2 — Domain Relationship

Update the existing `domains` table.

### Development tasks

- Add nullable `app_id`.
- Create relationship between Domain and App.
- Support multiple domains per application.
- Allow an existing domain to be associated with an application.
- Preserve existing domain records.
- Add validation to prevent invalid brand associations.

### Expected result

- One application can have multiple domains.
- Administrators can identify all domains belonging to an application.
- Existing domains without an application remain visible as unassigned records.
- Domain ownership and brand consistency can be checked.

## Task 1.3 — Existing Infrastructure Data Discovery

Use existing database records to suggest application registrations.

### Data sources

- `server_sites`
- `hosting_domains`
- `products`
- `product_branches`
- `domains`

### Development tasks

1. Create an AppSuggestionService.
2. Read existing server site records.
3. Match domains with hosting records.
4. Identify products and their brands.
5. Identify product branches.
6. Determine the application environment where available.
7. Match applications with their hosting servers.
8. Detect possible duplicate registrations.
9. Generate suggested application names.
10. Display suggestions for administrator review.

### Important rules

- Never create application records automatically from suggestions.
- Require explicit administrator confirmation.
- Show the source records used for each suggestion.
- Show missing or conflicting information.
- Allow administrators to correct suggested relationships before confirmation.

### Expected result

- Cockpit can discover existing applications using current infrastructure data.
- Administrators can review suggested applications.
- No application is registered without approval.
- Duplicate or conflicting records are clearly identified.

## Task 1.4 — Application Naming Service

Create a centralized service responsible for generating and validating application names.

Suggested class:

`AppNamingService`

### Development tasks

- Generate application names using product, brand, and environment.
- Convert names to lowercase.
- Normalize separators.
- Reject invalid characters.
- Check for duplicate names.
- Validate names during create and update operations.
- Prevent manually entered names from bypassing validation.
- Ensure backup jobs use the registered application name.

### Expected result

Example:

| Product | Brand | Environment | Generated name |
|---|---|---|---|
| RTP | CGG | Production | rtp-cgg-prod |
| RTP | CGG | Staging | rtp-cgg-staging |
| Minigames | Hacksaw | Production | minigames-hacksaw-prod |

All applications follow one naming convention.

## Task 1.5 — App Registry Service

Create a dedicated application management service.

Suggested class:

`AppRegistryService`

### Development tasks

- Create applications.
- Update application information.
- Retrieve application details.
- Associate domains.
- Associate servers.
- Associate product branches.
- Retrieve applications by product.
- Retrieve applications by brand.
- Retrieve applications by server.
- Retrieve applications by environment.
- Support soft deletion.
- Prevent invalid relationship changes.

### Expected result

All application registration operations are handled through a centralized service instead of being duplicated across controllers.

## Task 1.6 — App Registry Permissions

Create a new permission area named:

`apps`

### Required permissions

- `apps.view`
- `apps.create`
- `apps.edit`
- `apps.delete`
- `apps.manage_targets`
- `apps.view_backup_history`
- `apps.manage_restore_tests`

### Development tasks

- Register permissions.
- Integrate with existing permission management.
- Apply `permits()` to every write operation.
- Protect application routes.
- Protect API endpoints.
- Add permission-denial tests.

### Expected result

- Users only access functions allowed by their permissions.
- Unauthorized users cannot create, edit, delete, or manage backup targets.
- Every write operation is protected by permission checks.

## Task 1.7 — Application Audit Logging

Integrate `AuditLogger` into application management.

### Development tasks

Record:

- Application creation.
- Application updates.
- Application deletion.
- Domain assignment.
- Server assignment.
- Branch changes.
- Environment changes.
- Backup target changes.

### Expected result

Administrators can identify:

- Who performed the operation.
- What information changed.
- When the change happened.
- Which application was affected.

Sensitive credentials must never appear in audit logs.

## Task 1.8 — App Registry UI

Create a new Infrastructure navigation section:

`/apps`

### Main listing page

Required columns:

| Column | Description |
|---|---|
| App Name | Generated application name |
| Product | Product name |
| Brand | Brand name |
| Branch | Product branch |
| Environment | Production/staging |
| Domains | Associated domains |
| Server | Server name |
| Server IP | Server IP |
| Database | Database name and engine |
| Backup To | Configured backup targets |
| Backup Status | Overall backup status |
| Actions | View, edit, delete |

### Required filters

- Product
- Brand
- Server
- Environment
- Backup state
- Backup target

### Development tasks

- Build App listing page.
- Implement server-side pagination.
- Implement filters.
- Implement sorting.
- Add search.
- Add application creation form.
- Add edit form.
- Add delete confirmation.
- Add application detail page.
- Add side panel for quick information.
- Add empty states and loading states.

### Expected result

Administrators can answer these questions from one screen:

- What applications run on server X?
- Which applications belong to brand Y?
- Which applications belong to product Z?
- Which applications are running in production?
- Which applications have no backup target?
- Which applications have backup problems?

## Task 1.9 — App Detail Page

Create an application detail page.

### Required sections

1. General information.
2. Product and brand information.
3. Domains.
4. Server information.
5. Database information.
6. Environment.
7. Backup target configuration.
8. Backup history.
9. Restore test history.
10. Audit history.

### Expected result

Each application has a centralized detail page containing all operational information.

## Task 1.10 — Data Consistency Checker

Create an application data consistency service.

Suggested class:

`AppDataConsistencyService`

### Required checks

**Check A: Site without an application**

Find server sites that are not associated with any registered application.

**Check B: Application without a domain**

Find registered applications that do not have an associated domain.

**Check C: Brand mismatch**

Find domains whose brand differs from the brand assigned to their application.

### Development tasks

- Create consistency checking logic.
- Display issue counts.
- Show affected records.
- Provide links to resolve issues.
- Run checks on demand.
- Schedule periodic checks if required.
- Integrate with the existing System Health interface.

### Expected result

The dashboard displays:

| Consistency check | Expected state |
|---|---|
| Site without an app | 0 |
| App without a domain | 0 |
| Domain brand mismatch | 0 |

Administrators can identify and resolve inconsistent infrastructure records.

## Task 1.11 — Backup Target Database

Create the `backup_targets` table.

### Required fields

| Field | Type | Description |
|---|---|---|
| id | BIGINT | Primary key |
| key | VARCHAR | Unique provider key |
| name | VARCHAR | Display name |
| endpoint | VARCHAR NULL | S3-compatible endpoint |
| bucket | VARCHAR | Bucket name |
| region | VARCHAR | Storage region |
| read_only_key | TEXT | Encrypted Cockpit credential |
| retention_days | INTEGER | Retention duration |
| enabled | BOOLEAN | Enable/disable target |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last update |

### Supported target keys

- `google`
- `idrive`
- `r2`

### Development tasks

- Create migration.
- Create BackupTarget model.
- Use Laravel encrypted casts for credentials.
- Add provider configuration validation.
- Add connection testing.
- Mask credentials in the UI.
- Prevent disabled targets from being selected for new backups.

### Expected result

New backup providers can be added through database records instead of requiring provider-specific application code.

## Task 1.12 — App Backup Target Relationship

Create a many-to-many relationship between applications and backup targets.

Suggested pivot table:

`app_backup_targets`

### Required fields

- `id`
- `app_id`
- `backup_target_id`
- `enabled`
- `created_at`
- `updated_at`

### Development tasks

- Create migration.
- Create model relationships.
- Support multiple targets per application.
- Validate selected targets.
- Prevent duplicate target assignments.
- Support target removal.
- Apply environment-based default policies.
- Add minimum target count validation.

### Expected result

Example:

| Application | Google | iDrive | R2 |
|---|---|---|---|
| rtp-cgg-prod | Enabled | Enabled | Disabled |
| rtp-cgg-staging | Disabled | Disabled | Enabled |
| minigames-hacksaw-prod | Enabled | Disabled | Enabled |

Backup status remains `never` until actual backup monitoring is implemented.

## Task 1.13 — Backup Target Management UI

Create an Infrastructure page:

`/backup-targets`

### Development tasks

- List configured providers.
- Add storage provider.
- Edit provider settings.
- Enable/disable provider.
- Configure retention days.
- Test storage connectivity.
- Display masked credentials.
- Configure selected targets for each application.
- Add provider status indicators.

### Expected result

Administrators can manage Google Cloud Storage, iDrive e2, and Cloudflare R2 without modifying application code.

## Phase 1 Acceptance Criteria

- [ ] Apps table created.
- [ ] Domains relationship implemented.
- [ ] Existing infrastructure discovery implemented.
- [ ] Suggestions require administrator approval.
- [ ] Naming convention enforced.
- [ ] App Registry CRUD completed.
- [ ] Permissions implemented.
- [ ] Audit logging implemented.
- [ ] `/apps` listing completed.
- [ ] App detail page completed.
- [ ] Data consistency checks completed.
- [ ] Backup targets table completed.
- [ ] App-to-target relationship completed.
- [ ] Backup target management UI completed.
- [ ] All live applications registered.
- [ ] Zero sites without an application.
- [ ] Every production application has the required number of configured targets.

---

# 3. Phase 2 — Multi-Cloud Backup Implementation

**Objective:** Implement automated backups from application servers to every configured storage target.

## Task 2.1 — Backup Architecture

Implement a centralized backup workflow.

### Backup flow

1. Retrieve registered application configuration.
2. Identify selected backup targets.
3. Connect to the application database.
4. Generate database dump.
5. Include application storage files according to backup policy.
6. Compress backup data.
7. Encrypt the backup.
8. Generate SHA-256 checksum.
9. Upload the same encrypted artifact to every configured target.
10. Report each target result to Cockpit.
11. Verify backup availability.
12. Update monitoring status.

### Expected result

One backup operation produces one compressed and encrypted artifact that is uploaded independently to all configured targets.

The system must not generate a separate dump for each provider.

## Task 2.2 — Backup Agent Development

Update the existing server backup agent.

### Required components

- Backup configuration loader.
- Application discovery/configuration.
- Database dump handler.
- Storage backup handler.
- Compression handler.
- Encryption handler.
- SHA-256 checksum generator.
- Multi-target uploader.
- Retry handler.
- Backup reporting client.
- Error logger.

### Development tasks

- Read application configuration.
- Load database connection information securely.
- Generate database dump.
- Compress backup.
- Encrypt backup.
- Calculate checksum.
- Upload to each target.
- Record execution duration.
- Record uploaded bytes.
- Handle individual target errors.
- Retry temporary failures.
- Clean temporary files safely.
- Prevent overlapping backup executions.

### Expected result

The agent can back up an application and upload its backup to multiple storage providers.

If Google fails but R2 succeeds, the R2 upload must still complete.

## Task 2.3 — Unified S3-Compatible Storage Client

Implement a unified storage upload mechanism.

### Supported providers

**Google Cloud Storage**

- Configure GCS S3 interoperability.
- Configure HMAC access key.
- Configure bucket and region.
- Configure endpoint.

**iDrive e2**

- Configure S3 endpoint.
- Configure access key.
- Configure secret key.
- Configure bucket and region.

**Cloudflare R2**

- Configure R2 endpoint.
- Configure access key.
- Configure secret key.
- Configure bucket.

### Development tasks

- Create a unified storage configuration format.
- Implement provider endpoint configuration.
- Implement S3-compatible uploads.
- Support multipart uploads where needed.
- Support upload retries.
- Verify upload results.
- Handle provider-specific errors.
- Keep provider configuration outside business logic.

### Expected result

All three storage providers use one upload workflow.

Adding a fourth provider should require configuration and compatibility testing, not rewriting the backup engine.

## Task 2.4 — Standard Backup Directory Structure

Use the same directory structure across every target.

### Required format

`{product}/{brand}/{env}/YYYY/MM/DD/`

Example:

`rtp/cgg/prod/2026/12/15/`

### Suggested filename

`{app-name}_{timestamp}.tar.gz.enc`

Example:

`rtp-cgg-prod_20261215_030000.tar.gz.enc`

### Development tasks

- Generate paths automatically.
- Validate application naming.
- Generate timestamped filenames.
- Prevent filename collisions.
- Ensure identical paths across all targets.
- Store file metadata.

### Expected result

Administrators can locate backups consistently in Google, iDrive, and R2.

## Task 2.5 — Server-Side Write-Only Credentials

Implement per-server and per-target credentials.

### Development tasks

- Generate credentials for each server and target.
- Restrict write permissions to the application's assigned prefix.
- Deny read permissions.
- Deny list permissions.
- Deny delete permissions.
- Deny access to other brands.
- Prevent credential exposure in logs.
- Support credential rotation.
- Support revocation.

### Expected result

A backup agent can upload backups only to its authorized application prefix.

It cannot:

- Read backup files.
- List other brand folders.
- Delete backup files.
- Access another application's backup directory.

## Task 2.6 — Backup Agent API

Create endpoint:

`POST /api/agent/backup`

### Authentication

Use the existing server token.

### Request payload

```json
{
  "app": "rtp-cgg-prod",
  "target": "google",
  "path": "rtp/cgg/prod/2026/12/15/rtp-cgg-prod_20261215.tar.gz.enc",
  "bytes": 104857600,
  "sha256": "example_checksum",
  "duration": 120,
  "status": "success",
  "error": null
}
```

### Development tasks

- Implement authenticated API endpoint.
- Validate server ownership.
- Validate application registration.
- Validate target assignment.
- Validate file path and naming.
- Validate uploaded byte count.
- Validate SHA-256 format.
- Store backup execution metadata.
- Normalize agent-provided text using `Utf8::clean`.
- Reject unauthorized application/target combinations.
- Record failed upload attempts.

### Expected result

Cockpit receives structured backup results from authorized agents.

A server cannot submit backup results for another server's applications.

## Task 2.7 — Agent Backup Reporting

The agent must report each target separately.

### Required reporting fields

- Application ID or registered application name.
- Target key.
- Backup path.
- Uploaded bytes.
- SHA-256 checksum.
- Duration.
- Status.
- Error message.
- Backup timestamp.

### Expected result

If an application uploads to Google, iDrive, and R2, Cockpit receives three independent results.

A failure in one target does not hide the success of another.

## Task 2.8 — Railway Scheduled Backup

Support applications running on Railway.

### Development tasks

- Implement scheduled backup command.
- Load application backup configuration.
- Execute database dump.
- Execute storage backup according to policy.
- Upload to configured targets.
- Report results to Cockpit.
- Configure Railway scheduled execution.
- Handle schedule failures.
- Add execution logs.

### Expected result

Railway-hosted applications use the same backup process and monitoring workflow as server-hosted applications.

## Task 2.9 — Backup Database Schema

Create the `app_backups` table.

### Recommended fields

| Field | Description |
|---|---|
| id | Primary key |
| app_id | Application reference |
| backup_target_id | Target reference |
| run_id | Backup execution identifier |
| backup_path | Object path |
| bytes | Uploaded file size |
| sha256 | Backup checksum |
| duration | Backup execution duration |
| status | Upload result |
| error | Failure information |
| started_at | Start timestamp |
| completed_at | Completion timestamp |
| verified_at | Last verification time |
| created_at | Creation date |
| updated_at | Last update |

### Development tasks

- Create migration.
- Create AppBackup model.
- Add application relationship.
- Add target relationship.
- Add run identifier.
- Add indexes for monitoring queries.
- Prevent duplicate result submissions where appropriate.
- Support backup history.

### Expected result

Cockpit stores an independent backup record for each application, execution, and target.

## Task 2.10 — Backup Target Monitoring Service

Create:

`Services/Backup/BackupTargetService`

### Development tasks

- Connect to each enabled target.
- List objects under authorized backup prefixes.
- Locate the latest backup.
- Check whether the object exists.
- Check file size.
- Compare file size against previous backups.
- Validate backup freshness.
- Detect missing objects.
- Handle storage connection failures.
- Return structured verification results.

### Expected result

Cockpit independently verifies actual files in storage rather than trusting only the backup agent's reported status.

## Task 2.11 — Backup Status Classification

Implement the following states for each application/target pair.

| State | Condition |
|---|---|
| `ok` | File exists, size valid, and backup is recent |
| `late` | Latest valid backup is older than the allowed window |
| `failed` | Upload or verification failed |
| `too_small` | File size is suspiciously smaller than expected |
| `never` | No backup has ever been recorded |

### Special case: Reported but missing

If the agent reports success but Cockpit cannot find the file, classify it as:

`failed`

### Development tasks

- Implement status evaluation service.
- Validate latest backup timestamp.
- Compare actual object size with reported size.
- Compare file size with previous successful backups.
- Configure minimum acceptable size thresholds.
- Support percentage-based size comparison.
- Record verification timestamps.
- Test every status condition.

### Expected result

Backup status reflects the actual storage condition, not merely the agent's report.

## Task 2.12 — Worst-Target Application Status

Implement an overall application backup status.

### Example

| Target | Status |
|---|---|
| Google | OK |
| iDrive | OK |
| R2 | Failed |

Application status:

`Failed`

### Priority order

1. `failed`
2. `too_small`
3. `never`
4. `late`
5. `ok`

### Development tasks

- Implement worst-target aggregation.
- Calculate overall application status.
- Display target-level status separately.
- Handle disabled targets separately from required targets.
- Ensure policy-required target counts are respected.

### Expected result

The overall application status always reflects its worst required backup target.

## Task 2.13 — Scheduled Backup Verification Job

Create:

`CheckAppBackups`

### Development tasks

- Execute hourly.
- Run at its own scheduled minute.
- Use the default queue.
- Retrieve all active applications.
- Retrieve required backup targets.
- Verify each target independently.
- Update backup status.
- Record monitoring results.
- Handle temporary provider failures.
- Prevent overlapping execution.
- Use the configured timezone.

### Expected result

Cockpit checks all registered applications and their required targets every hour.

## Task 2.14 — SystemCheck Integration

Integrate backup monitoring with the existing System Health module.

### Required check key

`backup_target:{key}`

Examples:

- `backup_target:google`
- `backup_target:idrive`
- `backup_target:r2`

### Development tasks

- Add backup target catalog entries.
- Register SystemCheck handlers.
- Display provider health.
- Display verification errors.
- Include last successful backup.
- Include last verification time.
- Include target-level status.

### Expected result

The `/system` page displays independent health information for every backup provider.

## Task 2.15 — Backup Alert System

Implement Lark alerts.

### Development tasks

- Detect failed backup targets.
- Detect late backups.
- Detect suspiciously small backups.
- Detect missing backup objects.
- Generate alerts per application and target.
- Deduplicate repeated alerts.
- Use the interactive queue.
- Record alert delivery results.
- Support recovery notifications if desired.

### Alert deduplication key

`{app_id}:{backup_target_id}:{problem_type}`

The active problem should generate one notification, not repeated notifications every hour.

### Expected result

Administrators receive one Lark alert per active application/target problem.

An alert should arrive within one hour of the missed backup window, subject to queue and provider availability.

## Task 2.16 — Admin Digest Integration

Add backup information to the existing admin digest.

### Required information

- Total registered applications.
- Applications with healthy backups.
- Applications with failed backups.
- Applications with late backups.
- Applications with no backup.
- Google backup health.
- iDrive backup health.
- R2 backup health.
- Applications with no configured targets.

### Expected result

Administrators receive a consolidated daily backup health summary.

## Task 2.17 — App Registry Backup Dashboard

Update `/apps`.

### New columns

- Backup targets.
- Target status chips.
- Latest backup time.
- Overall backup status.

### Required statistics

- Total applications.
- Healthy applications.
- Failed applications.
- Late applications.
- Applications without targets.
- Google backup status.
- iDrive backup status.
- R2 backup status.

### Expected result

Administrators can quickly identify which applications have healthy backups and which storage providers are experiencing problems.

## Task 2.18 — App Backup History

Add backup history to the application detail page.

### Requirements

- Display the last 30 days.
- Group results by backup execution.
- Display a separate result for every target.
- Show backup timestamp.
- Show file size.
- Show SHA-256 checksum.
- Show execution duration.
- Show verification status.
- Show error information.

### Expected result

Administrators can investigate backup failures and compare storage target performance for individual applications.

## Phase 2 Acceptance Criteria

- [ ] Unified backup workflow implemented.
- [ ] Database backup implemented.
- [ ] Storage backup implemented according to policy.
- [ ] Compression implemented.
- [ ] Encryption implemented.
- [ ] SHA-256 checksum generated.
- [ ] Unified S3-compatible upload implemented.
- [ ] Google Cloud Storage supported.
- [ ] iDrive e2 supported.
- [ ] Cloudflare R2 supported.
- [ ] Standard backup path implemented.
- [ ] Write-only server credentials implemented.
- [ ] Backup API implemented.
- [ ] Agent reports every target separately.
- [ ] Railway scheduled backup implemented.
- [ ] `app_backups` table implemented.
- [ ] BackupTargetService implemented.
- [ ] Actual object verification implemented.
- [ ] All five backup states implemented.
- [ ] Reported-but-missing detection implemented.
- [ ] Worst-target calculation implemented.
- [ ] CheckAppBackups scheduled job implemented.
- [ ] SystemCheck integration completed.
- [ ] Lark alert deduplication completed.
- [ ] Admin digest integration completed.
- [ ] Backup dashboard completed.
- [ ] 30-day backup history completed.
- [ ] All production app/target pairs have a backup newer than 26 hours for seven consecutive days.

---

# 4. Phase 3 — Restore Testing & Reporting

**Objective:** Prove that backups are recoverable and provide centralized restore reporting.

## Task 3.1 — Restore Test Database

Create a table:

`app_restore_tests`

### Recommended fields

| Field | Description |
|---|---|
| id | Primary key |
| app_id | Application reference |
| backup_target_id | Storage target used |
| tested_by | Administrator/user |
| tested_at | Test timestamp |
| status | Success or failed |
| backup_path | Backup file tested |
| duration | Restore test duration |
| notes | Additional notes |
| error | Failure details |
| created_at | Creation date |
| updated_at | Last update |

### Expected result

Cockpit stores a permanent record of every restore test.

## Task 3.2 — Manual Restore Test Logging

Add a button to the application detail page:

`Log Restore Test`

### Required information

- Application.
- Storage target.
- Backup file.
- Test date.
- Test result.
- Duration.
- Notes.
- Error details.
- Administrator performing the test.

### Development tasks

- Build restore test form.
- Validate application and target.
- Record user identity.
- Validate test results.
- Add audit logging.
- Protect with `permits()`.
- Display restore history.

### Expected result

Administrators can document every manual restore test without performing the restore directly through Cockpit.

## Task 3.3 — Monthly Restore Reminder

Implement a scheduled reminder.

### Development tasks

- Check the latest restore test per application.
- Identify applications without restore tests.
- Identify tests older than 35 days.
- Generate monthly reminders.
- Send reminders through Lark.
- Include application and responsible administrator where available.
- Deduplicate reminders.

### Expected result

Applications without a recent restore test are clearly identified.

## Task 3.4 — Restore Test Status

Implement restore health states.

| Status | Condition |
|---|---|
| Healthy | Last successful restore test is within 35 days |
| Amber | Restore test is older than 35 days |
| Never | No restore test exists |
| Failed | Latest restore test failed |

### Expected result

The application page displays the latest restore test status and the date of the last successful test.

A failed test must not be treated as healthy merely because it was performed recently.

## Task 3.5 — Restore SOP Documentation

Create a runbook:

`Runbooks/Multi-Cloud-Backup-Restore.md`

### Required documentation

1. Restore prerequisites.
2. How to identify the correct application.
3. How to locate the backup file.
4. How to retrieve backups from Google Cloud Storage.
5. How to retrieve backups from iDrive e2.
6. How to retrieve backups from Cloudflare R2.
7. How to decrypt backup files.
8. How to extract backup files.
9. How to restore MySQL databases.
10. How to restore PostgreSQL databases.
11. How to restore application storage.
12. How to validate restored data.
13. How to record restore test results.
14. Recovery troubleshooting.
15. Security considerations.

### Expected result

Administrators have a standardized manual restore procedure for all three storage providers.

## Task 3.6 — Lark Reporting Hub

Add a new reporting tab:

`App Backup & Restore`

### Required columns

| Column | Description |
|---|---|
| Application | Registered app name |
| Product | Product name |
| Brand | Brand |
| Environment | Environment |
| Server | Hosting server |
| Google | Google backup status |
| iDrive | iDrive backup status |
| R2 | R2 backup status |
| Last Backup | Latest backup timestamp |
| Restore Test | Latest restore status |
| Last Restore Test | Last successful restore date |

### Development tasks

- Build reporting endpoint.
- Build reporting data aggregation.
- Integrate with Lark reporting hub.
- Display provider statuses.
- Display restore test information.
- Support filtering by product and brand.
- Update reporting data daily.

### Expected result

Administrators can view backup and restore health for every registered application from one centralized reporting page.

## Phase 3 Acceptance Criteria

- [ ] Restore test database created.
- [ ] Manual restore test logging implemented.
- [ ] Restore test permission implemented.
- [ ] Restore test audit logging implemented.
- [ ] Monthly reminder implemented.
- [ ] Restore status calculation implemented.
- [ ] 35-day warning implemented.
- [ ] Restore SOP completed.
- [ ] Google restore instructions documented.
- [ ] iDrive restore instructions documented.
- [ ] R2 restore instructions documented.
- [ ] Lark reporting tab completed.
- [ ] Reporting data updates daily.
- [ ] Every production application has a successful restore test no older than 35 days.

---

# 5. Phase 4 — Security, Reliability & Cost Management

**Objective:** Ensure the backup infrastructure is secure, reliable, and cost-efficient.

## Task 4.1 — Encryption Management

### Development tasks

- Implement backup encryption.
- Use a centralized encryption configuration.
- Store encryption keys securely.
- Prevent encryption key exposure.
- Support key rotation.
- Document recovery procedures.
- Ensure the same encrypted artifact can be uploaded to multiple targets.
- Ensure decryption is possible independently of the application server.

### Expected result

Every backup is encrypted before upload and can be decrypted by an authorized administrator using the documented recovery process.

## Task 4.2 — Storage Lifecycle Management

### Development tasks

- Configure retention per target.
- Support different retention policies.
- Implement lifecycle configuration or a controlled cleanup process.
- Preserve required monthly backups.
- Verify lifecycle rules.
- Report storage usage.
- Monitor lifecycle failures.

### Expected result

Each storage provider follows its configured retention policy without accidentally deleting required backups.

**Important:** Server backup credentials must not have delete permissions. Retention cleanup should use a separate, restricted maintenance identity or provider-managed lifecycle policy.

## Task 4.3 — Storage Usage Monitoring

### Development tasks

- Retrieve storage usage where supported.
- Calculate total backup size per application.
- Calculate usage per target.
- Display estimated storage costs where provider pricing data is configured.
- Detect abnormal storage growth.

### Expected result

Administrators can monitor storage consumption and identify applications generating unexpectedly large backups.

## Task 4.4 — Credential Isolation Testing

### Development tasks

Create automated tests to verify:

- Server A cannot read Server B's backup.
- Server A cannot list Server B's folder.
- Server A cannot delete backup files.
- Server A cannot upload outside its assigned prefix.
- Cockpit read-only credentials cannot upload.
- Cockpit read-only credentials cannot delete.
- Disabled targets cannot receive new backups.

### Expected result

Each server has access only to its own authorized backup destination.

## Task 4.5 — Backup Job Reliability

### Development tasks

- Prevent overlapping jobs.
- Implement retry policies.
- Handle network failures.
- Handle storage provider outages.
- Handle database dump failures.
- Handle encryption failures.
- Handle disk-space problems.
- Add structured logging.
- Add timeout handling.
- Implement idempotent result reporting.
- Implement job failure monitoring.

### Expected result

A failure in one backup target does not interrupt other targets or corrupt the overall backup process.

## Task 4.6 — Backup Monitoring Reliability

### Development tasks

- Prevent overlapping verification jobs.
- Handle unavailable storage APIs.
- Retry temporary errors.
- Distinguish missing files from provider outages.
- Avoid incorrectly marking all applications failed during a provider-wide outage.
- Record last successful verification.
- Alert when monitoring itself is not running.

### Expected result

Monitoring reports accurate statuses without generating misleading alerts during temporary provider outages.

---

# 6. Phase 5 — Automated Testing & Quality Assurance

**Objective:** Ensure every feature works correctly before production deployment.

## Task 5.1 — App Registry Tests

Test:

- Application creation.
- Application editing.
- Application deletion.
- Soft deletion.
- Naming convention.
- Duplicate application names.
- Domain relationships.
- Product relationships.
- Brand relationships.
- Server relationships.
- Product branch relationships.

### Expected result

All App Registry operations behave correctly and invalid data is rejected.

## Task 5.2 — Suggestion Tests

Test:

- Existing server site detection.
- Domain matching.
- Product matching.
- Brand matching.
- Branch matching.
- Duplicate detection.
- Missing server information.
- Missing domain information.
- Manual administrator confirmation.

### Expected result

Suggestions correctly identify existing applications without silently creating records.

## Task 5.3 — Backup Target Tests

Test:

- Target creation.
- Target editing.
- Target activation.
- Target deactivation.
- Credential encryption.
- Credential masking.
- Application-target relationships.
- Invalid provider configuration.

### Expected result

Administrators can safely configure and assign storage targets.

## Task 5.4 — Backup Agent Tests

Test:

- Database dump.
- Storage backup.
- Compression.
- Encryption.
- Checksum generation.
- Google upload.
- iDrive upload.
- R2 upload.
- Partial target failure.
- Retry behavior.
- Reporting API.
- Temporary file cleanup.

### Expected result

The backup agent can complete backups and independently report every target's result.

## Task 5.5 — Backup Status Tests

Test all conditions:

| Scenario | Expected status |
|---|---|
| Valid recent file | ok |
| Backup older than 26 hours | late |
| Upload failed | failed |
| File missing | failed |
| Agent reports success but object missing | failed |
| File size is too small | too_small |
| No backup exists | never |

### Expected result

Every backup target is assigned the correct state.

## Task 5.6 — Worst-Target Tests

Test:

- Google OK + R2 OK = OK.
- Google OK + R2 Failed = Failed.
- Google OK + R2 Late = Late.
- Google OK + R2 Too Small = Too Small.
- No successful backup on any required target = Never or the applicable failure state.
- Disabled targets do not incorrectly affect application status.

### Expected result

The overall application status correctly reflects the worst required target.

## Task 5.7 — Alert Deduplication Tests

Test:

- First failure generates an alert.
- Repeated failure does not generate another alert.
- Different application generates a separate alert.
- Different target generates a separate alert.
- A new problem after recovery generates a new alert.
- Alert delivery failure is retried safely.

### Expected result

Lark notifications are sent once per active problem without repeated notifications.

## Task 5.8 — Permission Tests

Test:

- Unauthorized application creation.
- Unauthorized application editing.
- Unauthorized application deletion.
- Unauthorized target assignment.
- Unauthorized credential changes.
- Unauthorized restore test logging.
- Unauthorized backup history access where restricted.

### Expected result

All permission boundaries are enforced.

## Task 5.9 — JobReliabilityTest

Run the existing `JobReliabilityTest` suite.

### Expected result

- No overlapping scheduled jobs.
- No unexpected duplicate execution.
- Queue failures are handled.
- Job retries work correctly.
- Scheduled tasks use explicit timezones.

## Task 5.10 — End-to-End Backup Test

Create a production-like test application.

### Test flow

1. Register test application.
2. Assign Google, iDrive, and R2.
3. Execute backup agent.
4. Verify upload to all three providers.
5. Submit backup reports.
6. Execute CheckAppBackups.
7. Confirm all target states.
8. Simulate missing backup.
9. Simulate failed upload.
10. Confirm Lark alerts.
11. Verify admin digest.
12. Restore a backup manually.
13. Log restore test.
14. Verify reporting dashboard.

### Expected result

The entire system works from application registration through backup, monitoring, alerting, and restore verification.

---

# 7. Database Migration Checklist

The following migrations are expected.

| Migration | Purpose | Phase |
|---|---|---|
| Create apps table | Register applications | 1 |
| Add app_id to domains | Associate domains | 1 |
| Create backup_targets table | Register providers | 1 |
| Create app_backup_targets table | Assign providers | 1 |
| Create app_backups table | Store backup history | 2 |
| Create app_restore_tests table | Store restore history | 3 |
| Add backup policy configuration | Configure target requirements | 1/2 |
| Add alert tracking fields/table | Deduplicate alerts | 2 |

Review the existing schema before creating any additional policy or alert tables. Reuse existing infrastructure where appropriate.

---

# 8. Suggested Laravel Code Structure

Suggested organization:

```text
app/
├── Models/
│   ├── App.php
│   ├── BackupTarget.php
│   ├── AppBackup.php
│   └── AppRestoreTest.php
│
├── Services/
│   ├── Apps/
│   │   ├── AppNamingService.php
│   │   ├── AppRegistryService.php
│   │   ├── AppSuggestionService.php
│   │   └── AppDataConsistencyService.php
│   │
│   └── Backup/
│       ├── BackupTargetService.php
│       ├── BackupManagerService.php
│       ├── BackupEncryptionService.php
│       ├── BackupVerificationService.php
│       ├── BackupStatusService.php
│       ├── BackupPolicyService.php
│       └── BackupAlertService.php
│
├── Jobs/
│   ├── CheckAppBackups.php
│   ├── SendBackupAlert.php
│   └── SendRestoreReminder.php
│
├── Http/
│   ├── Controllers/
│   │   ├── AppController.php
│   │   ├── BackupTargetController.php
│   │   ├── AppBackupController.php
│   │   └── AppRestoreTestController.php
│   │
│   └── Requests/
│       ├── StoreAppRequest.php
│       ├── UpdateAppRequest.php
│       ├── StoreBackupTargetRequest.php
│       └── StoreRestoreTestRequest.php
│
└── Console/
    └── Commands/
        ├── CheckAppBackupsCommand.php
        └── SendRestoreRemindersCommand.php
```

The final implementation should follow existing project conventions rather than duplicating existing classes or infrastructure.

---

# 9. Suggested Development Order

| Order | Development task | Phase | Priority |
|---|---|---|---|
| 1 | Review existing database and architecture | 1 | Critical |
| 2 | Create apps migration and model | 1 | Critical |
| 3 | Implement naming service | 1 | Critical |
| 4 | Implement domain relationship | 1 | Critical |
| 5 | Implement application suggestions | 1 | High |
| 6 | Implement App Registry CRUD | 1 | Critical |
| 7 | Implement permissions and audit logging | 1 | Critical |
| 8 | Build `/apps` listing and detail pages | 1 | High |
| 9 | Implement consistency checks | 1 | High |
| 10 | Create backup targets | 1 | Critical |
| 11 | Implement app-target assignment | 1 | Critical |
| 12 | Build backup target management UI | 1 | High |
| 13 | Implement unified backup agent | 2 | Critical |
| 14 | Implement database and storage backup | 2 | Critical |
| 15 | Implement compression and encryption | 2 | Critical |
| 16 | Implement multi-cloud upload | 2 | Critical |
| 17 | Implement server credentials | 2 | Critical |
| 18 | Implement backup reporting API | 2 | Critical |
| 19 | Create app_backups table | 2 | Critical |
| 20 | Implement target verification | 2 | Critical |
| 21 | Implement backup status calculation | 2 | Critical |
| 22 | Implement scheduled monitoring job | 2 | Critical |
| 23 | Implement SystemCheck integration | 2 | High |
| 24 | Implement Lark alerts | 2 | High |
| 25 | Update admin digest | 2 | Medium |
| 26 | Build backup history UI | 2 | High |
| 27 | Implement restore test logging | 3 | High |
| 28 | Implement monthly restore reminders | 3 | High |
| 29 | Write restore SOP | 3 | High |
| 30 | Build Lark reporting tab | 3 | Medium |
| 31 | Implement security and lifecycle tests | 4 | Critical |
| 32 | Complete automated test suite | 5 | Critical |
| 33 | Perform end-to-end production validation | 5 | Critical |

---

# 10. Important Technical Rules

All development must follow the project's `CLAUDE.md` guardrails.

## Architecture

- External I/O must be handled through services and queued jobs.
- Controllers should remain lightweight.
- Reuse existing infrastructure and services.
- Avoid duplicating existing backup functionality.
- Keep provider configuration data-driven.

## Permissions and auditing

- Every write operation must use `permits()`.
- Every mutation must use `AuditLogger`.
- Never expose credentials in API responses.
- Never expose complete credentials in the UI.
- Never log encryption keys or storage secrets.

## System monitoring

- Integrate monitoring with `SystemCheck`.
- Register required catalog entries.
- Monitor each backup provider independently.
- Record monitoring errors.

## Agent compatibility

- Use `Utf8::clean` for text received from the agent.
- Keep the agent API compatible with existing server authentication.
- Bump `AGENT_VERSION` together with `VERSION=` in `agent.sh`.
- Maintain backward compatibility where possible.

## Scheduling

- Every scheduled job must have an explicit timezone.
- Use `Asia/Phnom_Penh` for the configured backup schedule.
- Prevent overlapping execution.
- Ensure failed jobs are retried safely.

## Testing

- Run relevant automated tests after each implementation.
- `JobReliabilityTest` must pass.
- Test permission denials.
- Test partial provider failures.
- Test reported-but-missing backups.
- Test alert deduplication.

---

# 11. Decisions Required Before Phase 2

The following decisions must be confirmed by Yoga before production backup implementation.

| # | Decision | Required outcome |
|---|---|---|
| 1 | Cloud accounts | GCP project, iDrive e2 account, R2 bucket |
| 2 | Storage regions | Region and endpoint for every provider |
| 3 | Account ownership | Identify responsible account and billing owner |
| 4 | Default backup policy | Required targets for production and staging |
| 5 | Encryption | Confirm shared encryption key strategy |
| 6 | Retention | Define retention per storage provider |
| 7 | File backup frequency | Daily files or weekly files |
| 8 | Backup window | Confirm 03:00–05:00 Asia/Phnom_Penh or another window |

## Suggested default policy for discussion

| Environment | Google | iDrive | R2 | Minimum targets |
|---|---|---|---|---|
| Production | Yes | Optional | Yes | 2 |
| Staging | No | No | Yes | 1 |
| Development | Optional | No | Optional | 0 |

These are proposed defaults, not finalized production settings.

---

# 12. Final Project Acceptance Criteria

## Phase 1 — App Registry

- [ ] 100% of live applications registered.
- [ ] Every application follows the naming convention.
- [ ] All application domains are associated correctly.
- [ ] Zero sites without an application.
- [ ] Zero brand mismatches.
- [ ] Backup targets configurable per application.
- [ ] `/apps` provides centralized infrastructure visibility.

## Phase 2 — Multi-Cloud Backup

- [ ] Google Cloud Storage integration works.
- [ ] iDrive e2 integration works.
- [ ] Cloudflare R2 integration works.
- [ ] Backup files are compressed and encrypted.
- [ ] Same backup artifact uploaded to all selected targets.
- [ ] Every target independently verified.
- [ ] Every target displays a correct status.
- [ ] Worst-target status implemented.
- [ ] Lark alerts delivered within one hour of a missed window.
- [ ] Alerts are deduplicated.
- [ ] System Health integration completed.
- [ ] Admin digest updated.
- [ ] Production backup freshness maintained for seven consecutive days.

## Phase 3 — Restore & Reporting

- [ ] Restore tests can be recorded.
- [ ] Monthly reminders implemented.
- [ ] Restore status visible per application.
- [ ] Restore SOP documented.
- [ ] Lark reporting tab completed.
- [ ] Every production application has a successful restore test within 35 days.

## Phase 4 — Security & Reliability

- [ ] Server credentials are restricted to their own application prefixes.
- [ ] Server credentials cannot read, list, or delete backups.
- [ ] Cockpit credentials are read-only.
- [ ] Encryption keys are protected.
- [ ] Retention policies work.
- [ ] Provider outages do not stop other provider uploads.
- [ ] Backup monitoring handles temporary outages correctly.

## Phase 5 — QA & Production

- [ ] All required automated tests pass.
- [ ] `JobReliabilityTest` passes.
- [ ] Permission-denial tests pass.
- [ ] End-to-end backup workflow passes.
- [ ] Manual restore verification passes.
- [ ] Production monitoring is operational.

---

# 13. Definition of Done

The project is considered complete when an administrator can open Cockpit and answer the following questions in under one minute:

1. Which applications are running?
2. Which product and brand does each application belong to?
3. Which server and IP host each application?
4. Which domains and databases belong to each application?
5. Which storage providers back up each application?
6. When was the last successful backup to each provider?
7. Which applications have missing, late, failed, or suspiciously small backups?
8. Where can the backup files be found?
9. When was each application last successfully restore-tested?
10. Which applications require administrator attention?

**Final objective:** Cockpit becomes the single source of truth for application registration, multi-cloud backup health, restore verification, and infrastructure reporting.