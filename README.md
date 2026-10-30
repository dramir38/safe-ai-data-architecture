# <p align="center"> Safe AI Data Architecture </p>


## <p align="center"> General Information </p>

### Overview
This project focus on creating AI safety tools for models that interact with sensitive databases, primarily using replication of data.

<div align="center">

![Project Flowchart](Misc/SafeAiDataArchitechtureFlowchart.png)

</div>

### Dependencies
- Docker

### Notes
- **[IMPORTANT]:** When done run '<span style="color:darkred">docker compose down</span>'. When starting up again, run '<span style="color:darkred">docker compose down</span>'**
- On initial docker compose, it will take some time to build images, this is normal.
- On initial docker compose, the ollama-pull image needs to run, but will then stop. Subsequent docker composes won't require ollama-pull to run at all. This is intended behavior.


## <p align="center"> Set-up </p>

### Steps
1. Install Docker at https://www.docker.com/products/docker-sandboxes/. If on Windows, install both the engine and the desktop client application.
2. Open the Client application and follow the onboarding. Once through, check the bottom left corner of the application and make use it says "Engine running".
3. Pull GitHub repository down to your local machine.
4. Open a project with all files and directory structure included in the GitHub repository.
5. If your project is in a virtual environment, navigate through your IDE settings to connect your docker runtime to the virtual environment.
6. Through your terminal run '<span style="color:darkgreen">docker compose up --build</span>'
7. Give it time to build the container images, this may take a little bit.   
8. Once complete, you're ready to use.

### How To Interact
- **To connect to main DB directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-db-1 psql -U postgres -d pagila</span>'
- **To connect to Replica db (full replica) directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-db_REPLICA_full-1 psql -U replica_user -d Replica</span>'   
- **To connect to Replica db (masked replica) directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-db_REPLICA_masked-1 psql -U replica_user -d Replica</span>'  
- **To connect to Agent chat directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-agent-1 python test_agent.py</span>'
- **To connect to UI with backend directly:** '<span style="color:lightgreen">
- 
- Step 1 build and start the container: docker compose up --build -d backend
- Step 2 (first time only) initialize SQLite: docker compose exec backend python sqlite_db.py
- Step 3 (first time only) create admin creds: docker compose exec backend python seed_admin.py
- Step 4 access the app: 
- UI: http://localhost:8003
- API/Admin controls: http://localhost:8003/docs


- First login as admin
- Go to /api/login, click try it out, enter credentials, and click execute
- You will see code 200 as well as 
- {authenticated: true, username: admin, role: admin}

- Logging out
- Go to /api/logout, try it out, then execute. You do not have to enter anything.

- Create a user account (you must have admin credentials)
- Go to /api/add_user, click try it out on the right. In the edit value field, replace string with a username and, if you like, change the role, then click execute
- You will see code 200 as well as:
- {"status": "success","response": "User created successfully. First-time password is WbSe#0W-!aM."}

- Change user role (you must have admin credentials)
- Go to /api/change_user_role, click try it out on the right. In the edit value field, change strings to username and role. Execute.
- You will see code 200 indicating success.

- Change password
- Go to /api/change_password, click try it out on the right. In the edit value field, change strings to reflect expected values. Execute.
- You will see code 200 indicating success.

- Try admin controls using user account.
- Try logging in with UI at http://0.0.0.0:8003 with any created username/passwords.
- 
- </span>**Using Replicator Version 1:**<span style="color:lightgreen">
- first go to docker compose file and change the REPLICATION_MODE environment variable to either (full) or (masked), full is default for now.
- full simply one to one replicates the database data.
- masked reads the rules.json file and masks specified column's data.
- currently, masking id values are complex and not fully functional yet.
- when changing the environment variable it's important to either rebuild the image or run the script manually, for the replication to actually occur.
- the default rules.json file matches what we believe masks sensitive data for user, changing the file allows for customization of rules.
- 


## <p align="center"> Troubleshooting </p>  

- **Issue with page** pull the github before composing.
- **Windows** -> Try installing WSL. In the "Turn Windows features on or off" wizard, click and add "Windows Subsystem for Linux".
- **Issue with page** -> Inspect page, go to network tab, disable cache, reload page
- 

## <p align="center"> To Do </p>  

- Connect agent to database
- Replicate database
- Secure database key
- Create UI stack
- General securing of stack
