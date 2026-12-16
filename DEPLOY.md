# Deploy to a shareable URL

The main application now uses React + TypeScript and FastAPI. It runs as one Docker web service: the Python API serves the built React assets and handles report generation. Streamlit Community Cloud can still run the legacy `app.py`, but it cannot host the React frontend.

## Render deployment

1. Open the [Deploy to Render link](https://render.com/deploy?repo=https://github.com/fuyaozhao1018/beacon-vendor-performance) and sign in to Render. The repository is public, and `render.yaml` defines one Docker web service on the free plan.
2. Review the service name and region, then approve deployment. Render builds the React frontend and Python API from `Dockerfile`; `GET /api/health` is its health check.
3. Open the generated `https://<service-name>.onrender.com/` URL. The included queue and vendor performance results should be visible without uploading files.

The free Render web service sleeps after inactivity, so its first request after a pause can take longer. Uploads are processed during the request and are not written to the repository. The included case data and generated reports are public in GitHub and in the deployed app.

## Other Docker hosts

Build with `docker build -t beacon-purchasing-desk .` and run with `docker run --rm -p 8000:8000 beacon-purchasing-desk`. The container listens on `0.0.0.0` and honors a `PORT` environment variable.

The four scanned Continental PDFs use the included hash-checked OCR cache. New scans use Tesseract from the Docker image and still need buyer review.
