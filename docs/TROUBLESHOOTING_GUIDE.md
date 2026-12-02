<h1 align="center">TROUBLESHOOTING GUIDE</h1>

<p align="center">
  <a href="../README.md">Overview</a> |
  <a href="SETUP_GUIDE.md">Setup Guide</a> |
  <a href="USER_GUIDE.md">User Guide</a> |
  <a href="TROUBLESHOOTING_GUIDE.md">Troubleshooting Guide</a>
</p>

## General Troubleshooting Steps

1.	Pull the latest version of the system from GitHub.
2.	Ensure your docker engine and application are up to date.
3.	Windows Only: WSL is a system dependency needed to run docker on Windows systems, and isn't installed by default in most cases. Run PowerShell as administrator and run the following commands within the PowerShell terminal: wsl --install and wsl --update
4.	Ensure the docker engine is running in the background. ![Docker Engine Running Example](Troubleshooting Readme/Troubleshooting Readme Images/DockerEngineRunning.png)
Windows & macOS - Open the docker application and minimize it. There should be an indicator in the bottom right of the open docker application that says docker engine running in green text.
Linux (Common Distros) - Run sudo systemctl start docker. It'll silently start the engine in the background.
5.	Ensure you create a .env file in the main system directory and follow the .env setup found in the .env.example file. These .env files are mandatory for the system to function and must be configured on a per-deployment basis.
6.	Confirm all system containers are running by using the "docker compose ps" command. This displays all running containers relating to our system's Docker Compose setup. ![Docker ps Command Output Example](Troubleshooting Readme/Troubleshooting Readme Images/DockerpsExample.png)
7.	Run docker compose logs to view troubleshooting system logs. The command docker compose logs <service> where service is replaced with a specific service name allows you to view a specific services system logs.


## Common Issues and Fixes

Issue: System is still giving random errors.
Fix: Run docker compose down and docker compose up a few times for system components to properly sync.

Issue: Replicator login credentials are being rejected by main db.
Fix: This is a known issue with how dockers init script runs SQL config files. Simply run docker compose exec db psql -U postgres -d pagila -v ON_ERROR_STOP=1 -a -f /docker-entrypoint-initdb.d/03-replicator-role.sql and restart system with docker compose down and docker compose up.

Issue: After trying the previous fixes, the system is still giving random strange errors.
Fix: Fully rebuild and pull all system images. This fix requires building container images which can take up to about an hour. This also deletes any previously used data essentially resetting the system to its initial state. Run the following commands in order: docker compose down -v --rmi all --remove-orphans, docker compose build --no-cache --pull, docker compose up -d --force-recreate. Once rebuilt, run docker compose down and docker compose up.

Issue: If UI components are being displayed improperly, or sessions aren't behaving properly
![Incognito Browser Example](Troubleshooting Readme/Troubleshooting Readme Images/IncognitoExample.png) Fix 1: Connect to webpage via an incognito browser window.
Fix 2: Clear your browser's cache.
Fix 3: Temporarily disable webpage caching if your browser has that functionality.
Note: These fixes are different for every browser, look up tutorials on how to do these fixes on your browser.

Issue: Forgot admin login credentials or are having trouble logging in as the primary admin account.
Fix: Rebuild backend container from scratch and rerun the seed_admin Python script. This fix will wipe all system user account data. Run docker compose build --no-cache --pull backend and docker compose up -d --force-recreate backend to rebuild the container. Then run docker compose down and docker compose up to restart the system. Finally, run docker compose exec backend python sqlite_db.py and docker compose exec backend python seed_admin.py to recreate the database and add a new admin account.
<img width="468" height="648" alt="image" src="https://github.com/user-attachments/assets/abdf2244-907b-459a-9072-a96342513d07" />
