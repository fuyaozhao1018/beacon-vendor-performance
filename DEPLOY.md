# Deploy to a shareable URL

The app is ready for Streamlit Community Cloud. It uses `app.py` as its entrypoint, `requirements.txt` for Python packages, `packages.txt` for Linux OCR, and `.streamlit/config.toml` for the visual theme.

## Recommended path

1. Create a GitHub repository for this app. A private repository keeps the code private; the included `.gitignore` leaves `data/`, `deliverables/`, the original prompt, and submission materials out of Git by default. The cloud app then opens in upload mode. Review the repository contents before pushing.
2. Push the repository to GitHub.
3. Sign in at [Streamlit Community Cloud](https://share.streamlit.io/), choose **Create app**, select the repository and branch, and set the main file to `app.py`.
4. In **Advanced settings**, select Python 3.12. Choose a subdomain if desired, then deploy. The result is a stable `https://<name>.streamlit.app/` URL.
5. For a private app, add reviewers under the app's **Sharing** settings. For a public app, anyone with the URL can use the upload workflow.

If you deliberately want the supplied case data visible in the deployed app, add those files to a private repository after confirming that hosting them is allowed. Otherwise, keep the default upload-only deployment. Uploaded files are processed on the hosting server during the session, so use private access for confidential purchasing data.

The four included scanned PDFs use a hash-checked OCR cache locally. New scans on Community Cloud use Tesseract, installed from `packages.txt`; OCR output still needs buyer review.

Official setup details: [deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).
