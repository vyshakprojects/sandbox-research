#!/bin/bash

# Setup script for Python SDK GCS Mounting System
# This script sets up the complete POC environment

set -e

echo "🚀 Setting up Python SDK GCS Mounting System"
echo "============================================"

# Check prerequisites
echo "📋 Checking prerequisites..."

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl is not installed. Please install kubectl first."
    exit 1
fi

# Check if gcloud is available
if ! command -v gcloud &> /dev/null; then
    echo "❌ gcloud is not installed. Please install gcloud CLI first."
    exit 1
fi

# Check if we're authenticated with GCP
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | head -1 > /dev/null; then
    echo "❌ Not authenticated with GCP. Please run 'gcloud auth login' first."
    exit 1
fi

echo "✅ Prerequisites check passed"

# Get project ID
PROJECT_ID=$(gcloud config get-value project)
echo "📂 Using project: $PROJECT_ID"

# Set up Artifact Registry repository
echo "📦 Setting up Artifact Registry..."
if ! gcloud artifacts repositories describe agent-sandbox-repo --location=us-central1 &> /dev/null; then
    echo "Creating Artifact Registry repository..."
    gcloud artifacts repositories create agent-sandbox-repo \
        --repository-format=docker \
        --location=us-central1 \
        --description="Agent Sandbox Docker Images"
else
    echo "✅ Artifact Registry repository already exists"
fi

# Enable required APIs
echo "🔧 Enabling required APIs..."
gcloud services enable artifactregistry.googleapis.com
gcloud services enable container.googleapis.com
gcloud services enable iam.googleapis.com

# Create service account for GCS access
echo "🔐 Setting up service account..."
if ! gcloud iam service-accounts describe sandbox-gcs-sa &> /dev/null; then
    echo "Creating service account..."
    gcloud iam service-accounts create sandbox-gcs-sa \
        --description="Service account for sandbox GCS access" \
        --display-name="Sandbox GCS Service Account"
else
    echo "✅ Service account already exists"
fi

# Get service account email
SA_EMAIL=$(gcloud iam service-accounts list --filter="displayName:Sandbox GCS Service Account" --format="value(email)")

# Grant necessary roles to service account
echo "🔑 Granting IAM roles..."
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_EMAIL" \
    --role="roles/storage.objectViewer"

gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_EMAIL" \
    --role="roles/iam.workloadIdentityUser"

# Apply Kubernetes manifests
echo "☸️  Applying Kubernetes manifests..."
kubectl apply -f k8s-manifests/sandbox-template-gvisor.yaml

# Build and push Docker image
echo "🐳 Building and pushing Docker image..."
make build

echo "📤 Pushing to Artifact Registry..."
docker push us-central1-docker.pkg.dev/$PROJECT_ID/agent-sandbox-repo/sandbox-runtime-python-sdk:latest

# Update image reference in template
echo "🔄 Updating Kubernetes template with correct image..."
sed -i "s|us-central1-docker.pkg.dev/project-f4bf14cd-283f-4722-b76/agent-sandbox-repo/sandbox-runtime:latest|us-central1-docker.pkg.dev/$PROJECT_ID/agent-sandbox-repo/sandbox-runtime-python-sdk:latest|g" k8s-manifests/sandbox-template-gvisor.yaml

# Re-apply with updated image
kubectl apply -f k8s-manifests/sandbox-template-gvisor.yaml

echo ""
echo "🎉 Setup completed successfully!"
echo ""
echo "📋 Next steps:"
echo "1. Test the system: make test-k8s"
echo "2. Check status: make status"
echo "3. Run example: python3 example_usage.py"
echo ""
echo "📚 Documentation:"
echo "- README.md: Complete documentation"
echo "- docs/README-Dynamic-GCS-Mounting.md: Detailed explanation"
echo "- example_usage.py: Code examples"
echo ""
echo "🔧 Useful commands:"
echo "- make status: Show system status"
echo "- make test: Run local tests"
echo "- make test-k8s: Run Kubernetes tests"
echo "- make clean: Clean up resources"
echo ""
echo "✅ Your Python SDK GCS mounting system is ready!"
