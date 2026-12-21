# OpenJarvis Whole-System Readiness and Architecture Audit

**Audit date:** 2026-12-21
**Repository:** `/home/doron/OpenJarvis`
**Branch:** `feature/reuse-first-capability-upgrade`
**Reported HEAD:** `b2fc53cd62426b518ea62bd5efb9c43fe1718602`
**Runtime PID:** `1319592`
**Configured model:** `qwen3.5:4b` via Ollama

## 1. Executive status

# NOT READY

OpenJarvis has strong source-level reliability, authorization, delivery-ledger, and isolated-test evidence. However, the currently running server is not established to be the implementation represented by the current disk state, and `channel_request_jobs` is absent from the live `sessions.db`.

Live `/health` and loopback `/ready` return ready, and no database quick-check failure was found. These facts establish process liveness and basic subsystem health only. They do not establish readiness for controlled Telegram Live E2E.

The primary blockers are:

1. PID `1319592` started before the current 120/300 and request-job source/PYC updates.
2. The live `sessions.db` lacks `channel_request_jobs`.
3. No approved restart/migration has established runtime/disk consistency.
4. Live 120/300 behavior has not been exercised.
5. Live Telegram poller recovery and final Telegram delivery boundaries have not been proven after restart.

## 2. Repository and runtime identity

### Repository

**Confirmed facts**

- Branch: `feature/reuse-first-capability-upgrade`
- HEAD: `b2fc53cd62426b518ea62bd5efb9c43fe1718602`
- Staged changes: none
- Working tree: heavily modified
- Existing stash: one stash, `stash@{0} 51bd2349`
- Untracked files: present, including previous delivery reports and a Telegram lifecycle test

No stash, commit, source, config, or worktree mutation was performed.

The relevant runtime files are dirty, including:

- `src/openjarvis/channels/telegram.py`
- `src/openjarvis/server/channel_bridge.py`
- `src/openjarvis/server/session_store.py`
- `src/openjarvis/cli/serve.py`

### Runtime

**Live verified**

- PID: `1319592`
- CWD: `/home/doron/OpenJarvis`
- Executable: `/home/doron/.local/share/uv/python/cpython-3.13.18-linux-x86_64-gnu/bin/python3.13`
- Virtual environment: `/home/doron/OpenJarvis/.venv`
- Editable OpenJarvis source: `/home/doron/OpenJarvis/src`
- Command: `/home/doron/OpenJarvis/.venv/bin/python /home/doron/OpenJarvis/.venv/bin/jarvis serve --host 127.0.0.1 --port 8000`
- Process start: 2026-12-20 21:53:06 UTC
- Port `8000`: owned by PID `1319592`
- Threads: `19`
- RSS: approximately `120-123 MiB`

The process matches the reported branch/HEAD and repository path.

### Loaded code integrity

**Confirmed fact:** The process is an editable install using the repository source path.

**Unknown/not proven:** It cannot be proven from Git or `/proc` alone that the process loaded the current disk source/PYC. Relevant 2026-12-21 source/PYC timestamps postdate process start.

**Read-only conclusion:** Git HEAD, editable installation, and process CWD establish intent, not loaded-code identity.

## 3. Verification classifications

- **Confirmed:** current repo/runtime identity, port ownership, database quick checks, local readiness, test execution.
- **Read-only verified:** source call graph, schema, configuration, journal, and migration behavior.
- **Offline test verified:** 364 Telegram/lifecycle/ledger/conflict suites passed with isolated temporary databases and HTTP mocks.
- **Live behavior:** channel status connected, no conflicts, four network poll errors, ledger counts, and Ollama availability.
- **Inferred:** exact runtime migration outcome after restart and exact 300-second send edge behavior.
- **Unknown:** Telegram-side update offset continuity, live 120/300 behavior, live worker saturation, live model load latency.
- **Blocked:** restart, migration, model generation, Telegram API calls, HA writes, and live E2E.

## 4. Telegram critical audit

### Poller ownership

**Live/read-only verified**

- One Jarvis server process visible: PID `1319592`.
- One Telegram listener lifecycle in that process.
- No sibling `jarvis serve` process or separate Telegram poller process visible.
- One MCP child exists: PID `1319696`, `openjarvis.mcp.israel_transport`.
- Port `8000` belongs to PID `1319592`.

**Source-verified**

- Duplicate `connect()` is ignored by the adapter lifecycle lock.
- PTB owns `getUpdates` offset and network backoff.
- `drop_pending_updates=False`.
- The listener uses a semaphore of `8` update handlers.
- There is a 409 conflict callback and a 30-second backoff cap.
- Persistent conflict escalation occurs after five consecutive conflicts.
- Cross-process exclusivity is enforced by Telegram conflict 409 plus local duplicate-connect protection.

**Live status**

- Channel: `connected`
- Poll errors: `4`
- Conflict count: `0`
- Consecutive conflicts: `0`

The four NetworkErrors were:

- Three `Bad Gateway` events in a 3-second burst.
- One later `httpx.ReadError`.

The adapter recovered and remains connected. No 409 conflict was recorded. Telegram-side offset continuity remains unknown.

Relevant source:

- `src/openjarvis/channels/telegram.py:618-691`
- `src/openjarvis/channels/telegram.py:1187-1267`
- `src/openjarvis/channels/telegram.py:1525-1605`
- `src/openjarvis/channels/telegram.py:1706-1868`

### Authorization and identity

**Read-only/livestatus verified**

- Live Telegram config contains one chat allowlist.
- No separate allowed-user/sender list is configured.
- Private chats can use chat allowlist authorization.
- Group/supergroup/channel inbound fails closed without an explicit sender allowlist.

Relevant source:

- `src/openjarvis/channels/telegram.py:431-532`
- `src/openjarvis/channels/telegram.py:1350-1370`
- `src/openjarvis/channels/telegram.py:1525-1561`
- `src/openjarvis/cli/serve.py:968-984`

Requester/chat binding is preserved in ChannelMessage metadata and request context. Session keys include channel, sender, and chat.

### Update deduplication

- In-memory FIFO update-ID cache limit: `10000`.
- Durable `channel_update_receipts(channel_type, update_id)` primary key.
- Receipt cleanup: seven days.
- Authorized update receipt is recorded before session locking.

Relevant source:

- `src/openjarvis/channels/telegram.py:1370-1394`
- `src/openjarvis/channels/telegram.py:1566-1605`
- `src/openjarvis/server/session_store.py:322-329`
- `src/openjarvis/server/session_store.py:789-806`

### 120-second initial response

**Source/read-only verified**

The current disk implementation waits `120.0` seconds for a channel worker future:

- `_INITIAL_TELEGRAM_RESPONSE_SECONDS = 120.0`
- `_handle_chat()` submits the worker, then calls `future.result(timeout=120)`.

Relevant source:

- `src/openjarvis/server/channel_bridge.py:35-48`
- `src/openjarvis/server/channel_bridge.py:3526-3685`

The 120-second budget includes:

- Queue waiting.
- Worker scheduling.
- Model loading.
- Model generation.
- Tool execution.
- Response formatting before the future result is returned.

The 120-second window does not include a guaranteed Telegram send-API confirmation. Telegram delivery occurs after the generation future returns. One progress notice is separately queued once if the initial window expires.

### 300-second absolute deadline

**Source/read-only verified**

Current disk source sets:

- `deadline_at = time.time() + 300`
- `_MAX_LONG_REQUEST_SECONDS = 300`
- `deadline_timeout=300`

Nested request contexts preserve the earliest active deadline:

- `src/openjarvis/tools/request_context.py:329-399`

Tool execution receives the remaining deadline:

- `src/openjarvis/system/orchestrator.py:618-775`
- `src/openjarvis/tools/_stubs.py:68-270`

**Offline test verified**

The isolated lifecycle suite passed:

- `test_nested_request_context_preserves_300_second_deadline`
- `test_absolute_300_style_timeout_marks_failed_and_queues_final`
- `test_late_worker_result_is_not_appended_after_cancellation`
- `test_bounded_active_queue_returns_overload`
- `test_repeated_saturation_recovers_without_thread_growth`

**Partial live verification**

No live request established that model loading, tool execution, formatting, or Telegram confirmation remain inside 300 seconds.

**Potential risk**

Final Telegram delivery is a separate adapter send after worker completion and does not contain an explicit wall-clock check for the parent deadline. It is bounded by Telegram send implementation, but the exact edge from 300-second completion through send confirmation is not live-proven.

### Final/progress/cancel/race behavior

**Source/read-only verified**

- Progress dedup key: `long-progress:<correlation_id>`
- Final dedup key: `long-result:<correlation_id>`
- Timeout transitions to `timed_out`.
- Cancellation transitions to `cancelled`.
- Late assistant history is guarded by completion and deadline checks.
- Worker callback and timer both use state/CAS checks.

Relevant source:

- `src/openjarvis/server/channel_bridge.py:3063-3379`
- `src/openjarvis/server/channel_bridge.py:3186-3441`
- `src/openjarvis/server/channel_bridge.py:3443-3513`
- `src/openjarvis/server/session_store.py:875-927`

The exact completion/timeout edge is guarded with repeated checks and SQLite CAS transitions. An exact-at-expiry race was not independently proven live.

## 5. Startup, database and migration

### Startup order

The intended startup path is:

1. Load config and credentials.
2. Discover engine and model.
3. Initialize memory, telemetry, security, and agent components.
4. Recover interrupted approvals.
5. Construct channel backend.
6. Construct `ChannelBridge`.
7. Construct `SessionStore`; DDL runs here.
8. Wire channels.
9. Start Telegram poller.
10. Create and start the FastAPI app.

Relevant source:

- `src/openjarvis/cli/serve.py:296-450`
- `src/openjarvis/cli/serve.py:950-1055`
- `src/openjarvis/server/app.py:678-704`

### SessionStore migration

`SessionStore.__init__()` calls `_create_tables()` before polling. `_create_tables()`:

- Uses `CREATE TABLE IF NOT EXISTS`.
- Uses `CREATE INDEX IF NOT EXISTS`.
- Adds missing notification/session columns.
- Creates the delivery ledger and indexes.
- Commits and performs startup recovery.

Relevant source:

- `src/openjarvis/server/session_store.py:271-287`
- `src/openjarvis/server/session_store.py:304-486`
- `src/openjarvis/server/session_store.py:488-525`

The missing migration objects are additive:

- `channel_request_jobs`
- `idx_channel_request_jobs_state`
- `idx_channel_request_jobs_deadline`

### Migration safety

**Read-only verified**

- `sessions.db` quick check: `ok`.
- `sessions.db` journal: `delete`.
- Existing relevant schema is compatible.
- Migration is mostly idempotent.
- Partial migration DDL is not wrapped in one explicit transaction.
- Channel startup exceptions are caught and can leave HTTP server active without Telegram.

**Inferred**

The missing job table should be created safely on an orderly restart.

**Unknown**

Partial migration failure and concurrent startup race behavior has not been proven against production data.

No automatic SQLite backup mechanism was found for `sessions.db`.

### Database inventory

All checked databases passed `quick_check`:

- `sessions.db`: delete journal, schema `21`.
- `approvals.db`: WAL.
- `agents.db`: WAL.
- `traces.db`: WAL.
- `knowledge.db`: WAL.
- `telemetry.db`: WAL.
- `digest.db`: WAL.
- `memory.db`: delete journal.
- `audit.db`: delete journal.

Live `sessions.db` relevant counts:

- `channel_delivery_ledger`: `35`
- `channel_notification_deliveries`: `3`, all sent
- `channel_update_receipts`: `96`
- `channel_sessions`: `2`
- `channel_request_jobs`: absent

## 6. Architecture and reuse-first

### Reuse

**Positive**

- One central `ChannelBridge` for channel orchestration.
- One central `ToolExecutor`/`BoundedToolRunner` for process-wide tool execution.
- One `ApprovalStore` and `execute_approved_action()` path.
- Shared `request_context` for identity/deadline/correlation propagation.
- Shared MCP discovery/adapter infrastructure.
- Shared HA policy and readback logic.
- SQLite ledger and notification tables are reused for delivery recovery.

### Duplicate or conflicting infrastructure

**Medium/high finding**

The repository contains two scheduling frameworks:

- `src/openjarvis/scheduler/scheduler.py:TaskScheduler`
- `src/openjarvis/agents/scheduler.py:AgentScheduler`

`TaskScheduler` owns general prompt/scheduled-task execution. `AgentScheduler` owns managed-agent cron/interval ticks. They use separate stores and loop implementations.

The live server only registers `AgentScheduler` in `cli/serve.py`; `TaskScheduler` is used by CLI and some legacy/proactive paths. This is not necessarily runtime duplication today, but it is parallel scheduling ownership and can be divergent.

Relevant source:

- `src/openjarvis/cli/serve.py:755-850`
- `src/openjarvis/system/builder.py:295-320`
- `src/openjarvis/system/builder.py:601-612`
- `src/openjarvis/scheduler/scheduler.py:1-220`
- `src/openjarvis/agents/scheduler.py:1-220`

### Memory contradiction

**High finding**

The repository contains an automatic fact-extraction memory service:

- Subscribed to `CHAT_EXCHANGE_COMPLETED`
- Extracted facts are stored with source `auto`
- `TRUST_AUTO` facts are recallable
- REST and CLI publish completed exchanges

Relevant source:

- `src/openjarvis/memory/service.py:140-166`
- `src/openjarvis/memory/service.py:260-290`
- `src/openjarvis/memory/store.py:55-90`
- `src/openjarvis/server/routes.py:583-650`
- `src/openjarvis/cli/serve.py:722-738`

Current live config did not show `memory.enabled=true` or an extraction model. Therefore the live automatic memory service is likely disabled, but the implementation is capable of automatic extraction and would violate the explicit-save-only requirement if enabled.

### Authority boundaries

OpenJarvis remains the central authority for:

- Channel routing.
- Request identity.
- Tool policies.
- Human approvals.
- Session isolation.
- Notification destination binding.
- Delivery state.

No confirmed bypass around the central approval or tool policy was found.

## 7. Security and permissions

### Tiers

**Source/offline test verified**

- T1: allowlisted reversible light/switch/climate writes may execute immediately.
- T2: reversible side-effect writes require human approval.
- T3: locks, alarms, automation, scripts, deletion, and sensitive operations require human approval.
- T3 permission memory never auto-approves.

Relevant source:

- `src/openjarvis/smart_home/policy.py:951-958`
- `src/openjarvis/smart_home/policy.py:1246-1265`
- `src/openjarvis/smart_home/policy.py:1544-1615`

Exact tests:

- `tests/security/test_ha_policy_enforcement.py::test_t2_and_t3_writes_wait_for_human_approval`
- `tests/security/test_ha_policy_enforcement.py::test_yes_all_approves_t2_but_never_t3`
- `tests/security/test_ha_policy_enforcement.py::test_shared_principal_is_denied_on_every_route`
- `tests/smart_home/test_smart_home.py::test_t3_permission_memory_never_auto_approves`

These suites were not executed in this audit. They exist on disk.

### Approval ownership and replay

**Source verified**

- Approval actions are requester/chat bound.
- Approval payload digest binds exact payload.
- Concurrent callers cannot both claim execution.
- One execution lease.
- Terminal outcomes cannot return to approved/pending.
- Stale/late/uncertain settlement is conservative.

Relevant source:

- `src/openjarvis/tools/approval_store.py`
- `src/openjarvis/tools/approval_execution.py`

Tests exist in:

- `tests/security/test_approval_self_approval.py`
- `tests/security/test_approval_execution_states.py`
- `tests/security/test_approval_text_parsing.py`

These suites were not executed in this audit.

### Secret handling

- Telegram token redaction is installed for Telegram and HTTPX logger paths.
- Structured logs avoid bodies and full chat/requester IDs.
- API key and channel secrets are not returned by status endpoints.

## 8. Home Assistant and MCP

### HA architecture

**Source/offline coverage present**

- Read-only HA tools execute directly.
- T1/T2/T3 writes pass the central policy.
- Mixed read/write payloads fail closed.
- Exact entity and service validation is server-side.
- Approved payload is revalidated before execution.
- After writes, entity state or payload is read back before claiming success.
- Timeout/unverified state becomes uncertain, not success.

Relevant source:

- `src/openjarvis/smart_home/policy.py:1440-1740`
- `src/openjarvis/smart_home/policy.py:2080-2230`

No live HA operation was executed.

### MCP

**Source/test verified**

- MCP discovery and client lifetime are centralized in `mcp/loader.py`.
- Duplicate tool names keep the first source.
- Read-only MCP mode retains only central HA read tools.
- Named/colliding writes fail central policy unless explicitly configured.
- Each server failure is isolated.
- Stdio and HTTP transport can be closed/bounded.

Relevant source:

- `src/openjarvis/mcp/loader.py:1-320`
- `src/openjarvis/mcp/client.py:1-180`
- `src/openjarvis/mcp/transport.py:1-180`

Tests exist for MCP collision, read-only filtering, transport lifetime, and failure isolation.

No live MCP tool call was executed.

## 9. Ollama and response quality

### Model runtime

**Live verified**

- Ollama API reachable.
- `qwen3.5:4b` installed.
- Ollama `/api/ps` has no running model.
- Configured context: `8192`.
- Configured server model: `qwen3.5:4b`.

No model warmup or generation was performed.

### Model handling

**Source/read-only verified**

- Ollama engine timeout: `300s`.
- Channel request timeout: `120s` for ordinary model call, but outer channel deadline is `300s`.
- Streaming timeout is propagated from request context.
- Thinking is disabled by default.
- Default keep-alive: `30m`.
- 400 tool-schema incompatibility can retry without tools.
- Connection and mid-stream failures map to engine connection errors.

Relevant source:

- `src/openjarvis/engine/ollama.py:74-155`
- `src/openjarvis/engine/ollama.py:211-216`
- `src/openjarvis/engine/ollama.py:347-480`
- `src/openjarvis/engine/_http_async.py:45-75`

## 10. Memory, notifications and background tasks

### Memory

- Explicit memory storage is strongly scoped by requester.
- Explicit memory operations require read-back verification.
- Shared/synthetic requesters are rejected.
- Automatic extraction is implemented and may run if enabled.
- Current live config did not show automatic memory enabled.

### Notification lifecycle

**Source/read-only verified**

- Queue states: pending/sent/failed.
- Maximum attempts: `3`.
- Unknown send outcomes are terminalized as failed.
- Send-attempt seam prevents restart blind retry.
- Process/requester/owner/chat binding is enforced.

### Background tasks

- Memory extraction is non-blocking and queue-bounded.
- Agent scheduler checks due agents and prevents running/paused/archived duplicates.
- Stalled agent reconciliation releases stale running locks and increments retries.
- `TaskScheduler` and `AgentScheduler` are separate implementations.

## 11. API, UI and operational readiness

### Live endpoints

- `/health`: HTTP `200`, `{"status":"ok"}`
- loopback `/ready`: HTTP `200`, all components ready
- `/v1/ready`: authenticated endpoint; loopback call without key returned `401`
- `/v1/channels/status`: authenticated; loopback call without key returned `401`

Readiness components:

- Engine: ready
- Persistence: ready
- Scheduler: ready
- MCP: ready
- Channels: connected

### API gaps

- `/ready` is useful for live process state but does not expose request jobs, queue depth, worker utilization, DB migration status, or deadline state.
- `/v1/channels/status` exposes poll and delivery-ledger counts, but not 120/300 active requests.
- `/health` intentionally checks liveness only.

## 12. Test evidence

### Executed isolated suite

The following suite was executed and passed:

- `tests/server/test_telegram_long_request_lifecycle.py`
- `tests/server/test_telegram_crash_recovery.py`
- `tests/server/test_telegram_restart_recovery.py`
- `tests/server/test_delivery_ledger.py`
- `tests/channels/test_telegram_conflict.py`
- `tests/channels/test_telegram_delivery_semantics.py`
- `tests/channels/test_telegram_reliability.py`

Result: `364 passed` in `3.91s`.

Isolation:

- Temporary databases.
- HTTP mocks.
- No production database.
- No Telegram API/Ollama live generation.

### Tests present but not executed in this audit

- HA/MCP/approval suites.
- Memory service suites.
- API/auth readiness suites.
- Scheduler suites.
- Tool worker timeout suites.
- Partial migration/startup race suites.

### Exact high-value acceptance tests

Present in disk and test-executed only in isolated suite where stated:

| Area | Exact test(s) | Executed |
|---|---|---|
| 120-second initial response | `test_completion_before_initial_window_is_returned_directly`, `test_progress_at_initial_window_and_late_completion_use_queue_dedup` | Yes |
| 300-second timeout | `test_absolute_300_style_timeout_marks_failed_and_queues_final` | Yes |
| Nested deadline | `test_nested_request_context_preserves_300_second_deadline` | Yes |
| Cancellation/late result | `test_user_cancellation_sets_cancel_event_and_terminal_state`, `test_late_worker_result_is_not_appended_after_cancellation` | Yes |
| Worker saturation | `test_bounded_active_queue_returns_overload`, `test_repeated_saturation_recovers_without_thread_growth` | Yes |
| Crash/restart recovery | `test_duplicate_update_after_restart_is_not_answered_twice`, crash/restart suite tests | Yes |
| Unknown delivery | `test_read_timeout_is_never_automatically_resent`, `test_partial_delivery_is_unknown_with_the_accepted_chunk_count` | Yes |
| Poll conflict | `test_conflicts_are_counted_and_the_class_is_exposed`, `test_no_restart_logic_is_triggered_by_a_conflict` | Yes |
| T2/T3 | `test_t2_and_t3_writes_wait_for_human_approval`, `test_yes_all_approves_t2_but_never_t3` | No |
| Approval replay | `test_human_reply_approves_once_and_cannot_be_replayed`, `test_other_requester_cannot_decide_or_execute` | No |
| MCP filtering | `test_read_only_filter_keeps_only_home_assistant_reads`, `test_duplicate_tool_name_keeps_first_server` | No |
| Memory isolation | `test_memory_facts_are_isolated_by_requester_namespace`, `test_completed_exchange_event_extracts_and_stores` | No |
| Scheduler | `test_owner_becomes_authoritative_scheduled_identity`, `test_shared_scheduled_tick_keeps_owner_and_shared_requester` | No |
| API readiness | `/ready` implementation and tests exist, but only `/ready` HTTP probe was executed live | Partially |

## 13. Findings

### Critical

| ID | Evidence | Finding | Impact |
|---|---|---|---|
| C-01 | Live verified/read-only | Runtime/disk mismatch remains unresolved: PID `1319592` predates current 120/300 source/PYC | Live behavior cannot be attributed to current disk implementation |
| C-02 | Read-only verified | `channel_request_jobs` absent from live `sessions.db` | Durable 120/300 job lifecycle cannot be verified in the live DB |
| C-03 | Offline test vs live unknown | Live 120/300 deadline and Telegram send-confirmation behavior has not been exercised | Controlled Live E2E cannot be authorized safely |

### High

| ID | Evidence | Finding | Impact |
|---|---|---|---|
| H-01 | Read-only/source | Automatic memory extraction exists and is wired to completed exchanges | It can violate explicit-save-only memory if enabled |
| H-02 | Read-only/inferred | Partial migration is additive but not one explicit transaction | Crash during migration may leave mixed schema state |
| H-03 | Read-only/inferred | 300-second deadline does not explicitly recheck Telegram send confirmation | Edge could leave final delivery outside a strict interpretation |
| H-04 | Live/unknown | Four poll NetworkErrors occurred historically; no offset continuity proof | Possible loss window or silent transient gap |

### Medium

| ID | Evidence | Finding | Impact |
|---|---|---|---|
| M-01 | Read-only | Two scheduler implementations coexist | Parallel scheduling ownership and drift risk |
| M-02 | Live verified | Channel status lacks active-request/queue/worker/deadline diagnostics | Slow operator diagnosis |
| M-03 | Live verified | Live model is not resident | First request may load model and consume deadline |
| M-04 | Read-only | Group Telegram sender allowlist is not configured | Groups are intentionally rejected |
| M-05 | Read-only | No SQLite backup/restore automation found | Restart/migration recovery lacks an immediate DB rollback |

### Low

| ID | Evidence | Finding | Impact |
|---|---|---|---|
| L-01 | Read-only | No migration schema-version status endpoint | Harder operator verification |
| L-02 | Read-only | No runtime loaded-source identity | Restart mismatch remains invisible |
| L-03 | Read-only | No Ollama resident-model/latency diagnostic | Model warm-load issues are harder to diagnose |

## 14. Root causes and dependencies

### Root causes

1. Runtime was started before current source/PYC updates, while the repository remains dirty.
2. Database migration timing and schema verification are implicit in `SessionStore`, not exposed or independently gated.
3. Runtime diagnostics cover channel/ledger status but omit job/worker/deadline metrics.
4. Automatic memory and scheduled task features coexist in a large implementation with parallel legacy and managed-agent paths.

### Symptoms

- Missing `channel_request_jobs`.
- `/ready` appears ready despite Telegram lifecycle not live-proven.
- Poller status remains connected after transient network errors.
- No direct live evidence for 120/300.

## 15. Verification matrix

| Area | Status | Evidence |
|---|---|---|
| Repo/HEAD/worktree | Verified | Git status |
| Stash preserved | Verified | Stash count unchanged |
| Process identity/port | Verified live | `/proc`, PID, socket map |
| Loaded code identity | Not verified | Process predates disk updates |
| Telegram poller ownership | Verified live/partially | One PID; no sibling process visible |
| Telegram network retry | Verified source/offline | 364 suite; live transient errors |
| Authorization | Verified source/live config | Chat allowlist only; private allowed, group rejected |
| 120-second initial budget | Partially verified | Source/offline only |
| 300-second deadline | Partially verified | Source/offline; live send edge unknown |
| Job persistence | Blocked | Table absent live |
| Migration safety | Read-only/inferred | Additive DDL; production migration not run |
| SQLite integrity | Verified read-only | All quick checks pass |
| Delivery dedup/crash | Offline verified | 364 suite |
| HA policy | Source/test present | Offline suite not run |
| MCP trust | Source/test present | Offline suite not run |
| T2/T3 replay | Source/test present | Offline suite not run |
| Explicit memory | Source/test present | No live write |
| Automatic memory status | Verified live config: disabled/unset | Source capability present |
| Scheduler ownership | Read-only verified | Two frameworks coexist |
| API health/readiness | Verified live | `/health`, loopback `/ready` |
| Ollama availability/model | Verified live | Installed, no resident model |
| Live generation | Blocked | No generation |
| Live HA/MCP action | Blocked | No action |
| Live Telegram E2E | Blocked | No API call or update |

## 16. Prioritized remediation plan

### Phase 0: preserve and backup

Affected areas:

- Runtime process.
- `sessions.db`.
- Worktree and stash.

Actions require approval:

- Create approved database backup.
- Preserve current process evidence and logs.

Verification:

- Backup exists and quick check passes.
- Worktree/stash unchanged.

### Phase 1: runtime and migration

Affected files:

- `src/openjarvis/server/session_store.py`
- `src/openjarvis/cli/serve.py`
- `src/openjarvis/server/channel_bridge.py`

Actions require approval:

- Restart exactly one server.
- Allow startup migration.

Verification:

- New PID and current source/PYC loaded.
- `channel_request_jobs` exists.
- Job and delivery indexes exist.
- Only one poller process owns the bot.
- `/ready` reports channel connected.

### Phase 2: offline acceptance

Affected tests:

- Telegram lifecycle suite.
- HA/MCP/security suites.
- Memory/scheduler/API suites.
- Migration/partial-failure suite.

Actions:

- Use temporary databases.
- No external network.
- Add exact-boundary 120/300 send tests if missing.

Acceptance:

- 120-second progress once.
- 300-second terminal timeout.
- No late assistant append.
- No expired queued work execution.
- Duplicate update only once.
- Unknown send only once/no blind retry.
- T2/T3 replay rejection.
- Partial migration recovery.

### Phase 3: observability

Add diagnostics only after implementation approval:

- Loaded source/build identity.
- Migration table/version status.
- Active request count.
- Queue depth.
- Worker running count.
- Deadline/cancel state.
- Notification attempts.
- Ollama resident/latency state.

### Phase 4: controlled Live E2E

Prerequisites:

- Runtime/disk match established.
- Migration verified.
- Offline suites pass.
- Single poller verified.
- Private-chat allowlist confirmed.
- Model warmup authorized.

Controlled scenarios:

1. Fast private-chat response.
2. Slow but completed under 120 seconds.
3. Progress at 120 seconds and final after 120.
4. Timeout at 300 seconds.
5. Cancel before completion.
6. Duplicate update.
7. Telegram unknown outcome simulation in an isolated test only.
8. T1/T2/T3 approval behavior without real unsafe actions.

## 17. Acceptance criteria

The system is ready only when all of the following are true:

- One and only one poller process is active.
- Runtime code matches current intended source.
- `channel_request_jobs` and indexes exist in the live database.
- Migration survives partial-failure/second-start retries.
- Initial response/progress behavior occurs once.
- 300 seconds is absolute from receipt.
- Late/cancelled work cannot publish or append history.
- Unknown sends are not blindly retried.
- T2/T3 approvals require human ownership and cannot replay.
- MCP/HA execution remains behind central policy.
- Automatic memory remains disabled or explicit-save-only as approved.
- Live readiness exposes queue, worker, deadline, and migration status.
- 364 existing isolated lifecycle tests and missing targeted suites pass.

## 18. Separate approval gates

Approval required for:

- Database backup/copy.
- SQLite migration or startup schema creation.
- Server restart or reload.
- Stopping/starting a poller.
- Telegram API access or update retrieval.
- Ollama warmup or generation.
- HA/MCP live operations.
- Controlled Telegram Live E2E.
- Source/config remediation.
- Changes to memory automatic-extraction policy.
