# Makefile for Python SDK GCS Mounting System

# Variables
PROJECT_ID := $(shell gcloud config get-value project)
IMAGE_NAME := sandbox-runtime-python-sdk
IMAGE_TAG := latest
IMAGE_URI := us-central1-docker.pkg.dev/$(PROJECT_ID)/agent-sandbox-repo/$(IMAGE_NAME):$(IMAGE_TAG)

.PHONY: build push deploy test clean help

# Build the Docker image
build:
	@echo "🔨 Building Python SDK runtime image..."
	docker build -t $(IMAGE_URI) -f runtime/Dockerfile .
	@echo "✅ Image built: $(IMAGE_URI)"

# Push the Docker image
push:
	@echo "📤 Pushing image to Google Artifact Registry..."
	docker push $(IMAGE_URI)
	@echo "✅ Image pushed: $(IMAGE_URI)"

# Deploy to Kubernetes
deploy:
	@echo "🚀 Deploying to Kubernetes..."
	kubectl apply -f k8s-manifests/sandbox-template-gvisor.yaml
	@echo "✅ Sandbox template deployed"

# Run comprehensive tests
test:
	@echo "🧪 Running comprehensive tests..."
	cd tester && python3 comprehensive_gvisor_test.py

# Test in Kubernetes
test-k8s:
	@echo "🧪 Testing in Kubernetes..."
	kubectl apply -f k8s-manifests/comprehensive-gvisor-test.yaml
	@echo "✅ Test pod deployed, check logs with: kubectl logs comprehensive-gvisor-test-v2"

# Clean up resources
clean:
	@echo "🧹 Cleaning up..."
	docker rmi $(IMAGE_URI) 2>/dev/null || true
	kubectl delete -f k8s-manifests/sandbox-template-gvisor.yaml --ignore-not-found=true
	kubectl delete -f k8s-manifests/comprehensive-gvisor-test.yaml --ignore-not-found=true
	@echo "✅ Clean up complete"

# Show status
status:
	@echo "📊 System Status:"
	@echo "================"
	@echo "Project: $(PROJECT_ID)"
	@echo "Image: $(IMAGE_URI)"
	@echo ""
	@echo "Kubernetes Resources:"
	@kubectl get sandboxtemplate || echo "No sandbox templates found"
	@echo ""
	@echo "Test Pods:"
	@kubectl get pods -l app=comprehensive-gvisor-test || echo "No test pods found"

# All-in-one deployment
all: build deploy test-k8s

# Help target
help:
	@echo "Available targets:"
	@echo "  build      - Build the Docker image"
	@echo "  deploy     - Deploy to Kubernetes"
	@echo "  test       - Run local tests"
	@echo "  test-k8s   - Run tests in Kubernetes"
	@echo "  status     - Show system status"
	@echo "  clean      - Clean up resources"
	@echo "  all        - Build, deploy, and test"
	@echo "  help       - Show this help"
