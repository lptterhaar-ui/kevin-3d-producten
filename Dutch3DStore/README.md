# Dutch3DStore Deployment Guide

## Backend deployment on Render or Railway

This project is ready for free backend hosting with a Python web service.

### Files added
- `requirements.txt` - declares no external Python dependencies.
- `Procfile` - tells Render/Railway how to start the app with `python server.py`.

### Recommended deployment flow
1. Push this repo to GitHub.
2. Create a new web service on Render or Railway.
3. Connect the repo and select the branch.
4. Use `web: python server.py` as the start command.
5. Set the service to use a Python runtime (default is fine).

### Environment variables
Optional, but helpful for production:
- `SITE_URL` - the public site URL (example: `https://<your-service>.onrender.com`).
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` - if you want real email.
- `ADMIN_KEY` - custom admin key for backend API requests.
- `ADMIN_PASSWORD` - fallback admin password for login.
- `STRIPE_SECRET_KEY` / `PAYPAL_CLIENT_ID` / `PAYPAL_CLIENT_SECRET` - for payment processing.

### Use case
- The backend serves all frontend files and API routes from the same service.
- Access the site at the deployed service URL and login at `/admin-login.html`.

### Notes
- The app is built with the Python standard library, so the free tier should work without extra packages.
- If you want separate static hosting, you must update front-end API calls to your backend URL.
