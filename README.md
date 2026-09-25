# <p align="center"> Safe AI Data Architecture </p>


## <p align="center"> General Information </p>

### Overview
This project focus on creating AI safety tools for models that interact with sensitive databases, primarily using replication of data.

### Dependencies
- Docker

### Notes
- **When done run '<span style="color:red">Docker compose down</span>'. When starting up again, run '<span style="color:red">Docker compose down</span>'**
- On initial docker compose, it will take some time to build images, this is normal.
- On initial docker compose, the ollama-pull image needs to run, but will then stop. Subsequent docker composes won't require ollama-pull to run at all. This is intended behavior.


## <p align="center"> Set-up </p>

### Steps
1. Install Docker at https://www.docker.com/products/docker-sandboxes/.
2. Pull GitHub repository down locally.
3. Open a project with all files and directory structure included in the GitHub repository.
4. If your project is in a virtual environment, navigate through your IDE settings to connect your docker runtime to the virtual environment.
5. Through your terminal run 'docker compose up --build'
6. Let it cook. 
7. Once complete, you're ready to use.

### How To Interact
- **To connect to main DB directly:** 'docker exec -it safe-ai-data-architecture-db-1 psql -U postgres -d pagila'
- **To connect to Agent chat directly:** 'docker exec -it safe-ai-data-architecture-agent-1 python test_agent.py' 

## <p align="center"> To Do </p>  

- Connect agent to database
- Replicate database
- Secure database key
- Create UI stack
- General securing of stack