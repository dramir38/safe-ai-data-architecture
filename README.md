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
3. Open a project with all files and directory structure included in the GitHub repository.
4. If your project is in a virtual environment, navigate through your IDE settings to connect your docker runtime to the virtual environment.
5. Through your terminal run '<span style="color:darkgreen">docker compose up --build</span>'
6. Give it time to build the container images, this may take a little bit.   
7. Once complete, you're ready to use.

### How To Interact
- **To connect to main DB directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-db-1 psql -U postgres -d pagila</span>'
- **To connect to Replica DB directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-db_REPLICA-1 psql -U Replica_User -d Replica</span>'
- **To connect to Agent chat directly:** '<span style="color:lightgreen">docker exec -it safe-ai-data-architecture-agent-1 python test_agent.py</span>'
- **To connect to UI directly:** '<span style="color:lightgreen">docker compose up --build backend</span>' then click http://0.0.0.0:8000

## <p align="center"> Troubleshooting </p>  

- **Windows** -> Try installing WSL. In the "Turn Windows features on or off" wizard, click and add "Windows Subsystem for Linux". 
- Replicate database
- Secure database key
- Create UI stack
- General securing of stack

## <p align="center"> To Do </p>  

- Connect agent to database
- Replicate database
- Secure database key
- Create UI stack
- General securing of stack
