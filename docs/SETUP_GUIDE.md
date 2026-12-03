<h1 align="center">SETUP GUIDE</h1>

<p align="center">
  <a href="../README.md">Overview</a> |
  <a href="SETUP_GUIDE.md">Setup Guide</a> |
  <a href="USER_GUIDE.md">User Guide</a> |
  <a href="TROUBLESHOOTING_GUIDE.md">Troubleshooting Guide</a>
</p>

## Windows installation and user setup

The following is the full first-time Windows setup guide, verified against a fresh, isolated application deployment.

**Version:** 1.0 — application deployment verified · November 30, 2026  
**Repository:** [dramir38/safe-ai-data-architecture](https://github.com/dramir38/safe-ai-data-architecture)  
**Source-reviewed revision:** [`38ffda8`](https://github.com/dramir38/safe-ai-data-architecture/tree/38ffda801587aac7bfdb4017a017b95ad3256404) (`main`)

This guide takes a new Windows user from a clean computer to a running local instance of Safe AI Data Architecture, with administrator, manager and regular user accounts. The application uses a sample Pagila database, a full replica, a masked replica, a security proxy and a local AI model. Docker runs the services; the browser provides the user interface.

**Scope and verification:** The application installation was verified on Windows 11 Home using a fresh clone, nine new credentials, four new Docker networks and five new persistent volumes. All 31 setup checkpoints were completed, including successful queries from all three roles and data persistence after restart. Git, WSL 2 and Docker Desktop were already installed; their installation procedures were not independently retested. Existing Docker image caches may have been reused. The exact commit of the test clone was not recorded; the source-reviewed revision is identified above. macOS and Linux host setup are outside the scope of this guide.

### Installation at a glance

1. Install WSL 2, Docker Desktop and Git.
2. Clone the authorized repository and create the local `.env` file.
3. Build and start the Docker services; verify replication and model readiness.
4. Create the first administrator, then create manager and user accounts.
5. Test the application and learn how to stop and restart it safely.

## 1. Prepare the Windows computer

### Requirements

- A supported 64-bit Windows 11 installation with hardware virtualization enabled. Use a Windows version supported by the current Docker Desktop installer.
- Administrator permission on the computer for installing software and enabling Windows features.
- Internet access to download the repository, Docker images, Python packages inside the containers and the AI model.
- Recommended planning allowance: 16 GB RAM and at least 30 GB of free disk space. These are suggested resources, not measured application minimums. Actual usage varies.
- A GitHub account with read access to the private project repository, and a modern web browser such as Microsoft Edge or Chrome.

**No separate Python, PostgreSQL, Ollama, Node.js or IDE installation is required for the documented Docker-based setup.** PowerShell is included with Windows.

### Install Windows Subsystem for Linux (WSL 2)

Open the Start menu, search for **PowerShell**, right-click it and choose **Run as administrator**. Run:

```powershell
wsl --install
```

Restart Windows if prompted. Open PowerShell again and run:

```powershell
wsl --update
wsl --version
```

Confirm that WSL reports version information. WSL 2 is the default for new installations. The standard installation may also install Ubuntu; complete its first-launch prompts if shown. Docker Desktop uses WSL 2 and does not require you to use an Ubuntu terminal. If the installation command is unavailable, follow the [Microsoft WSL installation instructions](https://learn.microsoft.com/en-us/windows/wsl/install).

### Install Docker Desktop

Download [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/). Choose the installer for your computer's architecture. Run the installer, use the WSL 2 backend and complete the onboarding. Restart if requested. Open Docker Desktop and wait until the engine is running. In Settings > General, ensure the WSL 2 based engine is enabled if that option is available. Use Linux containers, not Windows containers.

### Install Git for Windows

Download [Git for Windows](https://git-scm.com/download/win). Run the installer, keep Git Credential Manager enabled and choose an option that makes Git available from the command line. Open a new PowerShell window after installation.

## 2. Verify the tools and download the project

### Check the installation

From a normal PowerShell window (administrator privileges are not required for routine project commands), run these commands individually:

```powershell
git --version
docker --version
docker compose version
docker run --rm hello-world
```

The first three commands should display version information. The final command should download a small test image if needed and print `Hello from Docker!`. If it fails, resolve Docker Desktop or WSL issues before continuing.

### Clone the repository

The repository is private. The project owner must grant your GitHub account access before you can clone it. Accept any invitation and sign in when Git Credential Manager prompts you. Do not place a GitHub password or access token in a clone URL.

Choose a location for the project. The following commands use your Windows Documents folder:

```powershell
Set-Location "$HOME\Documents"
git clone https://github.com/dramir38/safe-ai-data-architecture.git
Set-Location .\safe-ai-data-architecture
```

Confirm that the project files are present:

```powershell
Get-ChildItem -Force | Select-Object Name
git rev-parse --short HEAD
```

You should see `docker-compose.yaml`, `.env.example`, `backend`, `UI`, `agent`, `Proxy`, `replicator` and the database directories. This guide was reviewed against commit `38ffda8`; if the cloned revision is newer, check for changes to setup instructions before proceeding. To reproduce that exact reviewed revision on a fresh clone, use `git switch --detach 38ffda801587aac7bfdb4017a017b95ad3256404` (optional; leaves the checkout detached from the branch).

**Important:** Run all remaining Docker Compose commands from the project root, the folder containing `docker-compose.yaml`. Keep Docker Desktop running. The commands below use the default Compose project name, derived from the folder name.

### Optional: isolated installation alongside an existing copy

For an existing installation, stop the original project first (from its own folder, run `docker compose down` without `-v`). Then clone into a different folder using `git clone https://github.com/dramir38/safe-ai-data-architecture.git safe-ai-setup-test` and enter that folder. Use `docker compose -p safe-ai-setup-test` in place of `docker compose` in every command below. This is the exact project name used during verification. Both projects cannot run simultaneously on the same published ports. Never delete the original volumes.

## 3. Create the environment configuration

The project does not include a ready-to-use `.env` file. The tracked `.env.example` contains placeholders for nine required credentials. These are service credentials, not the passwords used to sign in to the browser application.

### Create your local file

In the project root, run the following commands on a fresh installation only. If `.env` already exists, stop and keep it; copying the template over it can overwrite existing credentials.

```powershell
Copy-Item .env.example .env
notepad .env
```

Replace every placeholder after `=` with a different secure value. The variable names must remain exactly as written. Use random letters and numbers (hexadecimal is recommended) to avoid special-character parsing problems in the database connection URLs.

### Required values

| Variable | Purpose |
| --- | --- |
| `SECURITY_PROXY_API_KEY` | Shared backend-to-proxy authentication key |
| `PROXY_READONLY_PASSWORD_REPLICAFULL_DB` | Full replica read-only database password |
| `PROXY_READONLY_PASSWORD_REPLICAMASKED_DB` | Masked replica read-only database password |
| `MAINDB_ADMIN_PASSWORD` | Primary PostgreSQL administrator password |
| `REPLICATOR_PASSWORD_MAIN_DB` | Restricted primary database replicator password |
| `REPLICATOR_REPLICA_MASKEDDB_PASSWORD` | Masked replica administrator password |
| `REPLICATOR_REPLICA_FULLDB_PASSWORD` | Full replica administrator password |
| `MASK_KEY` | Secret used for masking operations |
| `REPLICATION_API_KEY` | Shared replicator-to-backend authentication key |

Docker Compose passes each variable to the services that need it, including the database initialization scripts. You do not need to manually create the database roles or duplicate their passwords elsewhere on a fresh installation.

## 4. Generate credentials and validate configuration

### Generate secure values in PowerShell

The following command generates nine independent 32-byte random values, each encoded as 64 hexadecimal characters. It works without installing Python. Run it in PowerShell and use one different output line for each of the nine variables in `.env`.

```powershell
1..9 | ForEach-Object {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    [BitConverter]::ToString($bytes).Replace("-", "").ToLower()
}
```

Copy the values into the corresponding lines in Notepad. For example, the line `SECURITY_PROXY_API_KEY=REPLACE WITH ...` should become `SECURITY_PROXY_API_KEY=` followed immediately by your generated value. Do not use the placeholder text, angle brackets, spaces or the same value for every variable. Save and close Notepad.

### Verify the file

```powershell
Test-Path .env
git check-ignore .env
docker compose config --quiet
```

Expected results: `True`, `.env`, and a successful Compose validation without missing-variable errors or warnings. The quiet option avoids printing resolved passwords. This validates configuration syntax; it does not prove that every credential is correct.

**Keep credentials private.** Do not commit `.env`, include its contents in screenshots, share terminal output containing generated secrets, or paste the resolved Compose configuration into support messages. Keep a secure copy of the file. Do not overwrite an existing `.env` or change database passwords casually: existing database volumes retain the passwords created during initialization. Changing `.env` alone does not update those stored passwords.

## 5. Build and start the complete application

### First startup

From the project root, run:

```powershell
docker compose up --build -d
```

Docker downloads images and builds the application's Python services. The `-d` option runs them in the background. First startup can take several minutes or longer depending on internet speed and hardware. Do not close Docker Desktop while initialization is in progress.

Check the services, including stopped containers:

```powershell
docker compose ps -a
```

| Service | Expected state after initialization |
| --- | --- |
| `backend` | Running; browser application on port 8003 |
| `agent` | Running; AI request processing |
| `proxy` | Running; SQL validation and execution |
| `db` | Running; primary Pagila database |
| `db_REPLICA_full` | Running; full replica |
| `db_REPLICA_masked` | Running; masked replica |
| `replicator` | Running; refreshes both replicas |
| `ollama` | Running and healthy; local model server |
| `ollama-pull` | Exited with code 0 after model download |

An exited `ollama-pull` container with exit code 0 is normal. The current Compose file does not run `db-provisioner` or Wireshark. No manual database provisioning step is needed on a fresh volume.

**Local demo only:** The current Compose file publishes the agent and Ollama ports on host interfaces, even though the browser application is bound to localhost. Use a trusted network and do not expose or forward ports 8000, 8003 or 11434 to other machines or the internet. This guide is not a production deployment or security-hardening procedure.

## 6. Confirm the databases, AI model and backend are ready

### Verify database replication

```powershell
docker compose logs --tail 100 replicator
```

Look for `Replication complete (full)`, `Replication complete (masked)` and the summary `FULL REPLICATION FINISHED` after both passes. The replicator runs on startup and schedules another pass every minute. Because Compose starts services before all database initialization is necessarily finished, the first attempt can fail while PostgreSQL is starting. Wait for a later successful pass and check again. During verification, the initial connection-refused error resolved automatically, and two successful cycles were recorded one minute apart. Persistent errors must be resolved before continuing.

If the log tail only shows the end of a replication pass, filter the logs for completion messages:

```powershell
docker compose logs replicator | Select-String 'Replication complete|FULL REPLICATION FINISHED'
```

A successful data copy and a successful replication audit report are separate checks. A failure to report the event to the backend does not by itself prove that the data copy failed.

### Verify the model

```powershell
docker compose logs --tail 30 ollama-pull
docker compose exec ollama ollama list
```

The list should include `qwen2.5-coder:1.5b` (approximately 986 MB in the verified deployment). Wait for the model download to complete before asking the AI a question. If the model is missing after startup, see Section 11.

### Verify the web application

```powershell
Invoke-RestMethod http://localhost:8003/api/health
```

Expected response: `status` is `running`. This checks backend availability only, not the entire AI query path. Open [http://localhost:8003](http://localhost:8003) in your browser. The application should display its sign-in screen (or redirect to it). No accounts exist until you complete the next section.

## 7. Create the first administrator account

The backend automatically initializes its SQLite application database when it starts. The administrator setup script also ensures the required tables exist. There is no default administrator username or password.

### Create the administrator

In PowerShell, with the backend container running, execute:

```powershell
docker compose exec backend python seed_admin.py
```

The terminal prompts for:

```text
Admin username:
Admin password:
Confirm password:
```

Choose a username (for example, `admin`) and a unique password of at least 12 characters. Enter the same password at the confirmation prompt. Password characters are not displayed as you type; this is expected. Store the credentials securely.

Expected output:

```text
Administrator account created successfully!
```

If the script reports `Database already contains users. Initial setup skipped.`, the application database already has accounts. Do not delete the database or its volume just to rerun setup. Use an existing administrator account or contact the project maintainer for recovery.

### Sign in

Open [http://localhost:8003](http://localhost:8003). In **Welcome back**, enter the administrator username in **Email or username**, enter your password and click **Sign in**. The application should open **Secure data chat**. The administrator should have links to **Manager Dashboard**, **User Management** and **System Logs**.

## 8. Create manager and regular user accounts

### Create a manager

1. While signed in as the administrator, open **User Management** in the sidebar.
2. In **All users**, select **Add user**.
3. Enter a unique username, for example `demo_manager`.
4. Select **Manager** in the **Role** dropdown and click **Add user**.
5. The application displays a temporary password. Copy it and store or share it securely before clicking **Done**. It will not be displayed again after the dialog closes.

![Add user dialog with Manager selected](setup-guide-images/add-manager.png)

*Figure 1. Creating a manager account during the verified deployment. Example usernames are not defaults.*

### Create a regular user

Repeat the same procedure using a different username, for example `demo_user`, and select **User** as the role. Save this account's separate temporary password. Additional administrators can also be created from the same dialog by choosing **Administrator**, but grant that role only when necessary.

### Complete the first sign-in for each new account

Sign out of the administrator account. Sign in using the manager's username and temporary password. When **Change Your Password** appears, enter the temporary password as the current password, choose a different password of at least 12 characters and confirm it. Submit the form. Sign in again with the new password if prompted after the change succeeds. Repeat these steps for the regular user.

| Account | Expected access |
| --- | --- |
| Administrator | AI chat, Manager Dashboard, User Management, System Logs; approved queries against the full replica |
| Manager | AI chat and Manager Dashboard; approved queries against the full replica |
| User | AI chat; approved queries against the masked replica |

All three roles remain subject to the security proxy's query restrictions. Full-replica access does not mean unrestricted database or administrator access.

If a temporary password is lost, ask an administrator to reset the account's password through User Management. Do not rerun the initial administrator script to create additional accounts.

## 9. Verify the application and use it day to day

### Run a first query

Sign in as the regular user. Click **New chat**, type the following question in the message box, then click the send arrow:

> How many films are in the database?

The bundled Pagila sample contains 1,000 films in the verified deployment. All three roles returned the correct count. The AI should return an answer based on the approved query results. If it asks for clarification, respond with a specific question about the total number of films. A correct count verifies the basic end-to-end path, not all security controls. The model may occasionally generate an invalid or blocked query; try a simple rephrasing.

![Administrator chat with the correct film count](setup-guide-images/administrator-query.png)

*Figure 2. Successful administrator query during the fresh installation test.*

### Check each role

- [ ] Administrator: can sign in, access User Management and System Logs, and submit the film-count question.
- [ ] Manager: can sign in, access Manager Dashboard and submit the same question; administrator-only links are not available.
- [ ] User: can sign in, submit the question and use AI chat; Manager Dashboard, User Management and System Logs are not available.
- [ ] Both new accounts changed their temporary passwords, and all three accounts can sign out and sign in again.

These are user-facing checks, not a comprehensive authorization or masking assessment.

### Compare the role interfaces

![Manager chat interface](setup-guide-images/manager-chat.png)

*Figure 3. Manager: the Manager Dashboard link is visible; administrator-only links are absent.*

![Regular user chat interface](setup-guide-images/user-chat.png)

*Figure 4. Regular user: chat is available without administrative navigation.*

### Administrative dashboards

As a manager or administrator, open **Manager Dashboard** to view request outcomes and enabled user/manager accounts. After the three test queries, the dashboard showed three approved requests, zero blocked requests and two active user/manager accounts.

![Manager Dashboard](setup-guide-images/manager-dashboard.png)

*Figure 5. Dashboard metrics after one successful query from each role.*

### Administrator: User Management

As administrator, open **User Management** to view accounts, roles and status. Use **Add user**, role selection, **Reset password** or **Deactivate** as needed. The initial verification confirmed the controls were visible; it did not exercise every account-management action.

![Administrator User Management](setup-guide-images/user-management.png)

*Figure 6. Three active accounts, including one administrator.*

### Administrator: System Logs

Open **System Logs** to review audit events. Filters are available by user, event type, request ID and date. The test confirmed recorded login, logout and replication events. The filters themselves were not independently exercised.

![Administrator System Logs](setup-guide-images/system-logs.png)

*Figure 7. Audit event history from the verified installation.*

## 10. Stop and restart without losing data

When finished, sign out and run this command from the project root:

```powershell
docker compose down
```

This stops and removes the project's containers and networks while preserving named volumes. To start again, open Docker Desktop, return to the same project folder and run:

```powershell
docker compose up -d
docker compose ps -a
```

Wait for replication and model readiness before using the app. If source code has changed, use `docker compose up --build -d` after reviewing any migration instructions. Your accounts, chat history, database data and downloaded model persist in the named volumes. **Do not use `docker compose down -v`, Docker volume pruning or a factory reset for routine shutdown.** These operations can erase saved data.

### Confirm persistence

After restarting, sign in with the existing administrator credentials. Open a previous chat, confirm its response remains, and submit another question. Check that all accounts and prior audit events remain available. All of these checks passed in the test deployment. No account reseeding or new credentials were required.

## 11. Basic troubleshooting

### Common first-time issues

| Symptom | What to do |
| --- | --- |
| Git clone returns 404 or permission denied | Confirm your GitHub account has accepted access to the private repository. Retry authentication through Git Credential Manager. |
| Docker cannot connect to the engine | Open Docker Desktop and wait for the engine. The `dockerDesktopLinuxEngine` pipe error was resolved this way during verification. Check `wsl --version`, update WSL and restart Windows if required. |
| Missing environment variable warning | Confirm `.env` is in the project root (not `.env.txt`) and all nine variables are populated. Run `docker compose config --quiet`. |
| Port already in use | Close the conflicting local application or stop an older project instance. Do not change ports without reviewing the configuration. |
| Replication fails | Check `docker compose logs --tail 100 replicator`. Allow database startup to finish and wait for a retry. Persistent password errors may indicate mismatched credentials or an existing volume. |
| AI model missing | Run `docker compose exec ollama ollama pull qwen2.5-coder:1.5b`, then `docker compose exec ollama ollama list`. |
| Web page not loading | Check `docker compose ps -a` and `docker compose logs --tail 80 backend`. Use `http://localhost:8003`, not a remote address. |
| Login or password change fails | Verify the username, password and account status. If temporarily locked, wait for the indicated lockout period. Ask an administrator for a password reset if needed. |
| AI query fails or returns no data | Confirm both replication passes succeeded, the model is installed and the backend, agent and proxy are running. Try a simple supported question. |

For a service-specific error, use `docker compose logs --tail 80 agent` or `docker compose logs --tail 80 proxy`. If requesting help, provide the command that failed, a redacted error message, your Windows version, Docker/Compose versions and the repository commit. Never include passwords, API keys, temporary credentials, or database connection strings.

## 12. Verification summary

| Checkpoint group | Result |
| --- | --- |
| SETUP-001–005: Docker availability, existing volumes and fresh clone | Passed; Docker Desktop initially needed to be opened |
| SETUP-006–011: Nine new credentials and Compose validation | Passed; `.env` ignored by Git |
| SETUP-012–016: Build, startup, replication, model and backend | Passed; initial replication recovered automatically |
| SETUP-017–024: Three accounts, sign-in and AI queries | Passed; all three returned 1,000 films |
| SETUP-025–027: Dashboard, User Management and System Logs | Passed |
| SETUP-028–031: Shutdown, restart, persistence and volume isolation | Passed; all ten original/test volumes present |

**Outcome:** 31 of 31 checkpoints completed; no source changes or unresolved installation errors. The fresh deployment was verified using preinstalled prerequisite tools, not a brand-new Windows installation. The final volume check confirmed the presence and separation of the original and test volumes; the original application's contents were not independently retested. This is an installation and usability verification, not a comprehensive security assessment.

### Documentation references

Project sources reviewed at revision `38ffda8`: [Compose](https://github.com/dramir38/safe-ai-data-architecture/blob/38ffda801587aac7bfdb4017a017b95ad3256404/docker-compose.yaml), [environment template](https://github.com/dramir38/safe-ai-data-architecture/blob/38ffda801587aac7bfdb4017a017b95ad3256404/.env.example), [database initialization](https://github.com/dramir38/safe-ai-data-architecture/tree/38ffda801587aac7bfdb4017a017b95ad3256404/db/init), [replicator](https://github.com/dramir38/safe-ai-data-architecture/blob/38ffda801587aac7bfdb4017a017b95ad3256404/replicator/replicator.py), [backend](https://github.com/dramir38/safe-ai-data-architecture/tree/38ffda801587aac7bfdb4017a017b95ad3256404/backend), [UI](https://github.com/dramir38/safe-ai-data-architecture/tree/38ffda801587aac7bfdb4017a017b95ad3256404/UI), [proxy database routing](https://github.com/dramir38/safe-ai-data-architecture/blob/38ffda801587aac7bfdb4017a017b95ad3256404/Proxy/database.py). Repository access is required to open these links.

---

## 13. Additional troubleshooting guide

The steps below reproduce the repository's existing troubleshooting guide, retained as an additional reference alongside Section 11. **Check the current deployment configuration before applying older recovery instructions.** In particular:

- **Do not run `docker compose down -v` as routine troubleshooting.** It deletes persistent database, account, conversation, and model volumes. Back up important data before any intentional reset.
- The legacy replicator-role command references `03-replicator-role.sql`; confirm the actual filename in the current `db/init` directory before attempting that repair.
- Rebuilding the backend image alone **does not** reset data kept in the persistent SQLite volume, and rerunning `seed_admin.py` does not overwrite existing users. Use the application's administrator password-reset feature or an approved account-recovery procedure instead of assuming the documented rebuild resets credentials.

## General Troubleshooting Steps

1.	Pull the latest version of the system from GitHub.
2.	Ensure your docker engine and application are up to date.
3.	Windows Only: WSL is a system dependency needed to run docker on Windows systems, and isn't installed by default in most cases. Run PowerShell as administrator and run the following commands within the PowerShell terminal: wsl --install and wsl --update
4.	Ensure the docker engine is running in the background. ![Docker Engine Running Example](../Troubleshooting%20Readme/Troubleshooting%20Readme%20Images/DockerEngineRunning.png)
Windows & macOS - Open the docker application and minimize it. There should be an indicator in the bottom right of the open docker application that says docker engine running in green text.
Linux (Common Distros) - Run sudo systemctl start docker. It'll silently start the engine in the background.
5.	Ensure you create a .env file in the main system directory and follow the .env setup found in the .env.example file. These .env files are mandatory for the system to function and must be configured on a per-deployment basis.
6.	Confirm all system containers are running by using the "docker compose ps" command. This displays all running containers relating to our system's Docker Compose setup. ![Docker ps Command Output Example](../Troubleshooting%20Readme/Troubleshooting%20Readme%20Images/DockerpsExample.png)
7.	Run docker compose logs to view troubleshooting system logs. The command docker compose logs <service> where service is replaced with a specific service name allows you to view a specific services system logs.


## Common Issues and Fixes

Issue: System is still giving random errors.
Fix: Run docker compose down and docker compose up a few times for system components to properly sync.

Issue: Replicator login credentials are being rejected by main db.
Fix: This is a known issue with how dockers init script runs SQL config files. Simply run docker compose exec db psql -U postgres -d pagila -v ON_ERROR_STOP=1 -a -f /docker-entrypoint-initdb.d/03-replicator-role.sql and restart system with docker compose down and docker compose up.

Issue: After trying the previous fixes, the system is still giving random strange errors.
Fix: Fully rebuild and pull all system images. This fix requires building container images which can take up to about an hour. This also deletes any previously used data essentially resetting the system to its initial state. Run the following commands in order: docker compose down -v --rmi all --remove-orphans, docker compose build --no-cache --pull, docker compose up -d --force-recreate. Once rebuilt, run docker compose down and docker compose up.

Issue: If UI components are being displayed improperly, or sessions aren't behaving properly
![Incognito Browser Example](../Troubleshooting%20Readme/Troubleshooting%20Readme%20Images/IncognitoExample.png) Fix 1: Connect to webpage via an incognito browser window.
Fix 2: Clear your browser's cache.
Fix 3: Temporarily disable webpage caching if your browser has that functionality.
Note: These fixes are different for every browser, look up tutorials on how to do these fixes on your browser.

Issue: Forgot admin login credentials or are having trouble logging in as the primary admin account.
Fix: Rebuild backend container from scratch and rerun the seed_admin Python script. This fix will wipe all system user account data. Run docker compose build --no-cache --pull backend and docker compose up -d --force-recreate backend to rebuild the container. Then run docker compose down and docker compose up to restart the system. Finally, run docker compose exec backend python sqlite_db.py and docker compose exec backend python seed_admin.py to recreate the database and add a new admin account.
