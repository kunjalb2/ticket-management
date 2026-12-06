# Feature Specification: Docker Packaging & Deployment

**Feature Branch**: `011-docker-deployment`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "We need to introduce docker in our system. This works fine. But we need to deploy it as well so make a docker file and docker compose file. Keep minimal and absolutely required requirements only..."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One-command full system startup (Priority: P1)

An operator (developer or deployer) with no prior local setup of this project — no manually installed database, no installed language runtime dependencies, no manual build steps — can start the entire ticket management system (application backend, web frontend, and its database) on a clean machine with a single, standard startup command, and then use the system in a browser exactly as they would with the manually-run development setup.

**Why this priority**: This is the core promise of the feature. Without a single-command, reproducible startup the deployment story does not exist; everything else is refinement.

**Independent Test**: Can be fully tested by starting the stack from a clean checkout on a machine with only a container runtime installed, opening the application in a browser, logging in with the bootstrapped administrator, and exercising one full ticket flow (create → assign → status change).

**Acceptance Scenarios**:

1. **Given** a clean machine with only a container runtime installed and no project-specific configuration, **When** the operator runs the documented single startup command, **Then** the backend, frontend, and database all start successfully and the frontend is reachable in a browser at a documented address.
2. **Given** a freshly started stack with an empty database, **When** the operator follows the documented bootstrap step for the initial administrator account, **Then** that administrator can log in through the containerized frontend.
3. **Given** the stack is running, **When** the operator exercises the ticket creation flow end to end through the browser, **Then** behavior (validation, statuses, history) is identical to the non-containerized development setup.
4. **Given** the startup command is issued a second time on the same machine, **When** the stack starts, **Then** previously created data (users, tickets) is still present.

---

### User Story 2 - Configuration and secrets stay outside the images (Priority: P2)

An operator can run the identical packaged application artifacts in different environments (local, staging, production-like) changing only external configuration — database location, session lifetime, AI feature key, frontend API address — without rebuilding anything, and without any secret value being baked into or committed with the packaged artifacts.

**Why this priority**: Rebuild-to-reconfigure breaks the point of packaging and is a deployment blocker in any real environment; secrets discipline is a hard security requirement.

**Independent Test**: Can be fully tested by launching the stack twice with different external configuration (e.g., different session lifetime, AI key present vs. absent) and verifying behavior changes accordingly with no rebuild and no secret appearing in the packaged artifacts or the repository.

**Acceptance Scenarios**:

1. **Given** the packaged artifacts are built once, **When** the stack is started with an AI feature key provided externally, **Then** AI assignment behaves as enabled; **When** started without the key, **Then** the system degrades to the documented fallback with no errors or crashes.
2. **Given** a packaged artifact, **When** it is inspected or committed, **Then** no password, API key, or other secret value from any real environment is present.
3. **Given** the stack running against an externally provided database location setting, **When** the operator changes that setting and restarts, **Then** the application connects to the newly specified database without any rebuild.

---

### User Story 3 - Dependable lifecycle: health, restart, and upgrade (Priority: P3)

An operator can observe whether each part of the stack is healthy, the stack recovers automatically from a component crash, database schema upgrades are applied as part of startup without a manual step, and an updated build of the application replaces a running older build without data loss.

**Why this priority**: This is what makes the deployment operable rather than a demo, but it is refinement on top of the core startup story.

**Independent Test**: Can be fully tested by killing individual running components and observing automatic recovery, checking reported health status for each component, deploying a newer application build over a populated database, and verifying data survives.

**Acceptance Scenarios**:

1. **Given** the stack is running, **When** the operator queries each component's health status through the container runtime, **Then** each component reports either healthy or unhealthy truthfully.
2. **Given** a component crashes or is forcibly killed, **When** no further action is taken, **Then** that component restarts automatically and the system becomes fully usable again without operator intervention.
3. **Given** an application update with a new database schema version, **When** the updated application starts against the existing database, **Then** pending schema upgrades are applied automatically in the correct order before the application serves requests.
4. **Given** a populated database, **When** the application is replaced with a newer build, **Then** all previously created users, tickets, and history remain intact.

---

### Edge Cases

- What happens when the database is not yet ready when the application starts (slow cold start)? The application must wait/retry rather than crash the whole stack.
- What happens when a required configuration value (e.g., database credentials) is missing at startup? Startup must fail fast with a clear, specific error identifying the missing setting, not start in a broken state.
- What happens when the operator stops the stack? All components must shut down cleanly and any in-flight database writes must not be corrupted or lost.
- What happens when two stack instances are accidentally started against the same persistent data? Behavior must be predictable (second instance fails or waits), never silently corrupting data.
- What happens when the AI feature key is absent (the documented degraded mode)? The stack must still start and operate fully except AI assignment, matching existing fallback behavior.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST be startable in full (backend application, web frontend, database) on a clean machine that has only a standard container runtime, using documented commands with no other manual prerequisite setup.
- **FR-002**: Each deployable part of the system MUST be packaged as a self-contained, portable artifact that runs consistently on any machine with the same container runtime, independent of the host's installed languages, libraries, or tools.
- **FR-003**: Packaging MUST be minimal: artifacts MUST contain only what the system needs to run (no development tooling, test dependencies, or unused components), and the deployment definition MUST contain no services or options beyond those the system requires.
- **FR-004**: The deployment MUST include the database the system requires, configured with persistent storage so that data survives restarts and rebuilds of any application component.
- **FR-005**: All environment-specific settings (database location and credentials, session lifetime, AI feature key, externally visible addresses) MUST be supplied as external runtime configuration, with documented sensible defaults for local use; no environment-specific value MAY be baked into the packaged artifacts.
- **FR-006**: No secret value from any real environment (passwords, API keys) MAY appear in the repository or in the packaged artifacts; only non-secret placeholder/example configuration MAY be committed.
- **FR-007**: The packaged backend MUST automatically apply pending database schema upgrades on startup, in the correct order, before serving requests.
- **FR-008**: The packaged backend MUST wait for the database to become ready before treating itself as started.
- **FR-009**: Each component of the stack MUST expose a truthful health signal that an operator (or an orchestrating runtime) can query to determine whether it is ready to serve traffic.
- **FR-010**: Every component of the stack MUST restart automatically after an unexpected exit, without operator intervention.
- **FR-011**: The web frontend served by the deployment MUST communicate with the backend without requiring any special browser configuration, using the documented external address of the stack (the packaged frontend must be built with its backend address supplied at build time from external configuration).
- **FR-012**: The packaged frontend MUST be served by a static file delivery mechanism suited to a single-page application (requests for application routes resolve to the application rather than errors).
- **FR-013**: The deployment MUST be stoppable and restartable with documented commands, with clean shutdown and no data loss or corruption.
- **FR-014**: A newer build of the application artifacts MUST be deployable over an existing populated database without data loss, using the documented update procedure (rebuild artifact, restart stack, schema upgrades apply automatically per FR-007).
- **FR-015**: The deployment MUST be limited to exactly three components — backend application, web frontend, database — with no additional services (no caching layer, no external proxy, no message queue, no logging stack).

### Key Entities *(include if feature involves data)*

- **Deployment Artifact**: A portable, self-contained package of one system component (backend application or web frontend); characterized by what it contains (runtime + application only), what it must not contain (secrets, environment-specific values, dev tooling), and its health signal.
- **Deployment Configuration**: The external, per-environment set of settings and secrets supplied at startup/build time; characterized by documented defaults, absence of committed secret values, and the ability to change behavior without rebuilding.
- **Persistent Data Volume**: The durable storage attached to the database component; characterized by surviving restarts, rebuilds, and application upgrades.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A person unfamiliar with the project can go from clean machine to a working, logged-in system in under 15 minutes, using only the documentation and one container runtime prerequisite.
- **SC-002**: Full stack startup from a clean state completes in under 3 minutes on commodity hardware, with no manual steps between the startup command and a usable system (beyond the documented one-time administrator bootstrap).
- **SC-003**: 100% of environment changes (database location, session lifetime, AI key) can be applied by editing external configuration and restarting, with zero rebuilds.
- **SC-004**: After a forced component failure, the system returns to fully usable without operator intervention, and no committed data is lost.
- **SC-005**: An application upgrade over a populated deployment completes with 100% of existing users, tickets, and history preserved.
- **SC-006**: Inspection of the repository and packaged artifacts reveals zero real secret values; packaging review confirms no development-only tooling or unrequired services are included.
- **SC-007**: Behavior of the deployed system (login, ticket lifecycle, comments, notifications, dashboards) is indistinguishable from the existing development setup when exercised through the browser.

## Assumptions

- Target deployment is a single host managed by a container runtime with a declarative multi-component startup definition (i.e., the docker-compose model the user explicitly requested); orchestrator-specific concerns (auto-scaling, multi-node scheduling) are out of scope.
- TLS/HTTPS termination and public-domain routing are handled by infrastructure outside this deployment (reverse proxy / cloud load balancer); this feature exposes plain application ports only, keeping the definition minimal.
- The existing relational database (MySQL 8, per the current development setup) is the database packaged into the deployment; migrating to a different database is out of scope.
- The existing environment-driven configuration system (feature 010 precedence: real environment variable > env file > in-code default) is reused as-is for container configuration; no new settings are introduced.
- "Minimal" per the user's request means: no CI/CD pipeline, no image registry publishing workflow, no monitoring/alerting stack, no multi-environment templating (e.g., overlays) in this feature — a single deployment definition covering local and simple server use.
- The frontend's backend address is a build-time setting (matching the existing Vite build configuration), supplied from external configuration during artifact build; all backend behavior settings remain runtime settings.
- Default local configuration (e.g., development-grade database credentials with a documented default) is acceptable for local use, with the expectation that real deployments override credentials externally.

## Dependencies

- Feature 010 (env-file configuration) — the container configuration model builds directly on the existing env-driven settings system.
- Existing Alembic migration chain — startup schema upgrades must run the existing numbered migrations unchanged.
