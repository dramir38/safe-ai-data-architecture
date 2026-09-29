#This file automates verbose docker commands and will be helpful later on, leave it blank for now.

#work in progress

# Variables
# example: test_agent.py = my-app

.PHONY: dbrun, agentrun, build,

# Build the Docker image
build:
	docker compose build $(IMAGE_NAME):$(TAG)

# Run database CLI
dbrun:
	docker exec -it safe-ai-data-architecture-db-1 psql -U postgres -d pagila

# Run test_agent.py
agentrun:
	docker exec -it safe-ai-data-architecture-agent-1 python test_agent.py
