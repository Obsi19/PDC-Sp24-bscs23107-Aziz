# Building Resilient Distributed Systems: StudySync

Name: Wahaj Aziz  
Student ID: bscs23107  
Course: PDC

## Part 1 - Analyze the Mess

**Root cause summary.** The MVP behaves like a simple request/response web app even though it is actually a distributed system. The React frontend, FastAPI backend, database, Clerk, and external LLM service are independent components connected over unreliable networks. The failures happen because the backend assumes single-writer database behavior, exactly-once webhook delivery, and always-available external APIs.

**Problem 1 - Synchronization / Lost Update.** The shared-document bug occurs in the database and API lifecycle between the read step and the write step. User A and User B both fetch version 1 of the same document. Each edits locally and sends an update request. In a naive API, the backend accepts both updates and runs a normal UPDATE statement based only on document_id. The second request overwrites the first because the database was not asked to check whether the row changed after it was originally read. This is a classic read-modify-write race condition and produces a lost update anomaly.

**Problem 2 - Coordination / Clerk webhook loss.** Subscription status is split across Clerk and the StudySync database. Clerk is the external source of billing truth, while the application stores a local premium flag for authorization. If a cancellation webhook is dropped during a network blip, the local database never receives the state transition. Because the naive design has no durable event inbox, idempotency key, retry tracking, reconciliation job, or dead-letter queue, the missed event becomes a permanent inconsistency: Clerk says canceled but StudySync still authorizes the user as premium.

**Problem 3 - Fault tolerance / synchronous LLM dependency.** The LLM API is a remote dependency on the critical request path. If FastAPI waits synchronously for a slow LLM request, one failed dependency consumes server resources until timeout. Under load, many blocked requests can exhaust worker capacity and make unrelated users wait. The LLM call therefore behaves like a single point of failure because the system has no timeout budget, circuit breaker, bulkhead isolation, queueing, or fallback response.

## Part 2 - Design a Better System

**Sync fix: optimistic locking.** Add a version column to the documents table. Every GET returns content plus version. Every update must include the expected version. The backend updates with a conditional statement such as `UPDATE documents SET content=:new, version=version+1 WHERE id=:id AND version=:expected_version`. If zero rows are updated, the request loses the race and receives HTTP 409 Conflict with the latest server version. The client can then show a merge screen or retry after rebasing the user's changes.

**Coordination fix: durable webhook inbox.** Treat webhooks as at-least-once events, not exactly-once commands. On receipt, verify Clerk's signature, store the event in a webhook_events table using Clerk event_id as an idempotency key, acknowledge only after durable storage, and process the cancellation from a worker. If processing fails, retry with exponential backoff. After repeated failures, move the event to a dead-letter queue for manual inspection. Also run a periodic reconciliation job against Clerk so missed or delayed events are eventually corrected.

**Fault-tolerance fix: circuit breaker with fallback.** Wrap the LLM client in timeout + circuit breaker logic. In CLOSED state, requests go to the LLM. After repeated failures or timeouts, the circuit moves to OPEN and immediately returns a fallback response instead of waiting. After a recovery window, it moves to HALF_OPEN and allows one trial call. A success closes the circuit; a failure opens it again. This prevents cascading failure and keeps the core StudySync app available even when AI features are degraded.

## CAP, Consistency, Availability, and Latency Trade-offs

The design intentionally favors consistency for collaborative document writes. During a version conflict, the system rejects the stale update with 409 instead of accepting both writes. This slightly reduces write availability and adds client-side merge latency, but it prevents silent data loss. For subscription coordination, the system favors eventual consistency and durability: webhook processing may be asynchronous, but no cancellation event should disappear once received. For the LLM feature, the system favors availability and low latency over perfect AI completeness. When the external LLM is unhealthy, the application returns a fallback response quickly so the rest of the product remains usable.

## Part 3 Code Choice

For implementation, I selected **Problem 3: Fault Tolerance**. The submitted FastAPI code includes a custom middleware that adds `X-Student-ID: bscs23107` to every response, a naive app that blocks on the simulated LLM failure, a fixed app with timeout + circuit breaker + fallback, and a pytest script that demonstrates both the failing and successful behavior.

**Demo plan.** Run the naive app and call `/ask?fail=true&delay=2` to show delayed failure. Then run the fixed app and call the same endpoint twice to show fallback behavior. A third call returns quickly because the circuit is OPEN. Finally, show the response headers and highlight the required `X-Student-ID: bscs23107` header.
