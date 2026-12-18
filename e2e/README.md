# Browser test

One run-through of the whole site in a real browser: sign up, post a project, approve it, apply, accept, message and change a password.

Start the site first, then:

```powershell
pip install -r e2e/requirements.txt
playwright install chromium
$env:ADMIN_PASSWORD = "the ADMIN_PASSWORD from your .env"
python -m pytest e2e
```

It creates new accounts on every run, so use it on a test installation, not on a public site. It also runs automatically on GitHub (see `.github/workflows/checks.yml`).
