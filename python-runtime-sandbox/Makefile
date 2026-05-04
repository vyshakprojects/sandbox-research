# Makefile for building and pushing the Python Runtime Sandbox image to GCR (Artifact Registry)
#
# Usage:
#   make build        - Build and push the image to Artifact Registry
#   make build-only   - Build the image locally only
#   make push-only    - Push the already-built image

PROJECT_ID := project-f4bf14cd-283f-4722-b76
REGION := us-central1
REPO := agent-sandbox-repo
IMAGE_NAME := sandbox-runtime
TAG := latest

FULL_IMAGE := $(REGION)-docker.pkg.dev/$(PROJECT_ID)/$(REPO)/$(IMAGE_NAME):$(TAG)

.PHONY: build build-only push-only configure-docker

# Configure Docker to authenticate with Artifact Registry
configure-docker:
	gcloud auth configure-docker $(REGION)-docker.pkg.dev --quiet

# Build the image locally
build-only:
	docker build -t $(FULL_IMAGE) .

# Push the image to Artifact Registry
push-only:
	docker push $(FULL_IMAGE)

# Build and push (the main target)
build: configure-docker build-only push-only
	@echo "✅ Image built and pushed to $(FULL_IMAGE)"
