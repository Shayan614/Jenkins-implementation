# Jenkins CI/CD Demonstration

This Flask app is the starting point for a university demo of automated CI/CD with Jenkins, GitHub, Docker, and Kubernetes. It has a home page, an about page, and a JSON health endpoint.

## Run locally on Windows

From `jenkins-cicd-demo` in PowerShell with Python 3.14 installed:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and retry activation. Open `http://localhost:5000/` and press Ctrl+C in PowerShell to stop the server.

Run `python -m pytest` from the activated environment. To change the demo version, edit `APP_VERSION` in `app.py` and restart the server.
