# Deploy to a shareable URL

The app is ready for Streamlit Community Cloud. It uses `app.py` as its entrypoint, `requirements.txt` for Python packages, `packages.txt` for Linux OCR, and `.streamlit/config.toml` for the visual theme.

## Recommended path

1. The complete case, including `data/`, the OCR cache, generated deliverables, and documentation, is in the public [beacon-vendor-performance](https://github.com/fuyaozhao1018/beacon-vendor-performance) repository. The cloud app opens with the included case data.
2. Sign in at [Streamlit Community Cloud](https://share.streamlit.io/), choose **Create app**, select that repository and its `main` branch, and set the main file to `app.py`.
3. In **Advanced settings**, select Python 3.12. Choose a subdomain if desired, then deploy. The result is a stable `https://<name>.streamlit.app/` URL.
4. The app is public by default because the repository is public. Anyone with the URL can view the included case data and use the upload workflow.

The included case data and generated reports are public in GitHub and in the deployed app. Uploaded files are processed on the hosting server during the session; use a private deployment for confidential purchasing data.

The four included scanned PDFs use a hash-checked OCR cache locally. New scans on Community Cloud use Tesseract, installed from `packages.txt`; OCR output still needs buyer review.

Official setup details: [deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).
