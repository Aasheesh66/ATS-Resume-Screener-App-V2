# Production Deployment Guide

## Local Testing

### Using Docker
```bash
# Build image
docker build -t ats-streamlit .

# Run with API key
docker run -p 8080:8080 -e GOOGLE_API_KEY=your_key ats-streamlit
```

### Using Docker Compose
```bash
# Copy environment file
cp .env.example .env
# Edit .env with your API key

# Run application
docker-compose up --build
```

## Cloud Run Deployment

### Prerequisites
1. Google Cloud SDK installed
2. Docker installed
3. Google API key for Gemini

### Manual Deployment
```bash
# Authenticate
gcloud auth login
gcloud config set project YOUR_PROJECT_ID

# Build and push
docker build -t gcr.io/PROJECT_ID/ats-streamlit .
docker push gcr.io/PROJECT_ID/ats-streamlit

# Deploy with API key
gcloud run deploy ats-streamlit \
  --image gcr.io/PROJECT_ID/ats-streamlit \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars=GOOGLE_API_KEY=your_key \
  --memory=1Gi \
  --cpu=1 \
  --max-instances=10
```

### Using Secret Manager (Recommended)
```bash
# Create secret
echo "your_api_key" | gcloud secrets create google-api-key --data-file=-

# Deploy with secret
gcloud run deploy ats-streamlit \
  --image gcr.io/PROJECT_ID/ats-streamlit \
  --region us-central1 \
  --allow-unauthenticated \
  --update-secrets=GOOGLE_API_KEY=google-api-key:latest
```

### Using Cloud Build
```bash
# Submit build
gcloud builds submit --config cloudbuild.yaml .
```

## Production Features
- ✅ Security hardening
- ✅ Error handling & logging
- ✅ Input validation
- ✅ File size limits
- ✅ Health checks
- ✅ Non-root user
- ✅ Resource optimization