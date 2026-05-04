# Makefile for GCSFuse Sandbox Runtime

# Variables
PROJECT_ID := $(shell gcloud config get-value project)
IMAGE_NAME := sandbox-runtime-gcsfuse
IMAGE_TAG := latest
IMAGE_URI := us-central1-docker.pkg.dev/$(PROJECT_ID)/agent-sandbox-repo/$(IMAGE_NAME):$(IMAGE_TAG)

.PHONY: build push clean test

# Build the Docker image
build:
	@echo "🔨 Building GCSFuse sandbox runtime image..."
	docker build -t $(IMAGE_URI) .
	@echo "✅ Image built: $(IMAGE_URI)"

# Push the Docker image to Google Artifact Registry
push: build
	@echo "📤 Pushing image to Google Artifact Registry..."
	docker push $(IMAGE_URI)
	@echo "✅ Image pushed: $(IMAGE_URI)"

# Clean up local Docker image
clean:
	@echo "🧹 Cleaning up local Docker image..."
	docker rmi $(IMAGE_URI) 2>/dev/null || true
	@echo "✅ Clean up complete"

# Test the image locally
test:
	@echo "🧪 Testing GCSFuse runtime locally..."
	docker run --rm --privileged \
		-e GOOGLE_APPLICATION_CREDENTIALS=/tmp/creds.json \
		-v $(shell gcloud auth application-default print-access-token):/tmp/creds.json \
		-p 8888:8888 \
		$(IMAGE_URI)

# Deploy to Kubernetes (requires gVisor-enabled template)
deploy: push
	@echo "🚀 Deploying to Kubernetes..."
	kubectl apply -f ../k8s-manifests/sandbox-template-gcsfuse.yaml
	@echo "✅ Deployment complete"

# All targets
all: clean build push

# Help target
help:
	@echo "Available targets:"
	@echo "  build    - Build the Docker image"
	@echo "  push     - Build and push to Artifact Registry"
	@echo "  test     - Test the image locally"
	@echo "  deploy   - Deploy to Kubernetes"
	@echo "  clean    - Clean up local image"
	@echo "  all      - Clean, build, and push"
