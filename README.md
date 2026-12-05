# Jenkins CI/CD Demonstration

A Windows-based Applied DevOps lab that takes a Flask code change from GitHub through automated testing, image publishing, and a Kubernetes rolling update.

## Contents

1. [Project overview](#1-project-overview)
2. [Prerequisites](#2-prerequisites)
3. [Starting and stopping Jenkins](#3-starting-and-stopping-jenkins)
4. [Running Flask locally](#4-running-flask-locally)
5. [Understanding and building the Docker image](#5-understanding-and-building-the-docker-image)
6. [Running the Docker container](#6-running-the-docker-container)
7. [Creating a Docker Hub repository](#7-creating-a-docker-hub-repository)
8. [Manual Kubernetes deployment](#8-manual-kubernetes-deployment)
9. [Configuring Docker Hub credentials in Jenkins](#9-configuring-docker-hub-credentials-in-jenkins)
10. [Creating the Jenkins pipeline](#10-creating-the-jenkins-pipeline)
11. [Understanding the Jenkinsfile](#11-understanding-the-jenkinsfile)
12. [Live CI/CD demonstration](#12-live-cicd-demonstration)
13. [Troubleshooting](#13-troubleshooting)
14. [Resetting for another demonstration](#14-resetting-for-another-demonstration)
15. [Command and port reference](#15-command-and-port-reference)

## 1. Project overview

| Component | Role |
|---|---|
| Flask | Serves the home and about pages and provides an HTTP health endpoint. |
| GitHub | Stores the application, tests, manifests, and pipeline definition on `main`. |
| Jenkins | Polls GitHub, runs the tests, builds and pushes an image, deploys it, and checks the rollout. |
| Docker | Packages the app and its dependencies into an image that can run as a container. |
| Docker Hub | Stores the published images so Kubernetes can pull them. |
| Kubernetes | Runs the Flask container in a Pod and exposes it through a Service. |

```text
Developer pushes to GitHub (main)
        |
        v
Jenkins checks out code, tests it, and builds a Docker image
        |
        v
Docker Hub stores the image tagged build-<number>
        |
        v
Kubernetes pulls the image and rolls out the new Pod
        |
        v
Browser opens http://localhost:30080 through the NodePort Service
```

## 2. Prerequisites

Install Python 3.14 for local testing, Git for Windows, Docker Desktop in Linux container mode, and `kubectl`. Start Docker Desktop, enable Kubernetes in its settings, and wait for the cluster to start. Install a 64-bit Java JDK supported by your Jenkins release and install Jenkins with the Windows MSI. Complete the first-run setup with the suggested plugins so Pipeline, Git, and credentials binding are available. [Windows installer](https://www.jenkins.io/doc/book/installing/windows/) · [Jenkins Java support policy](https://www.jenkins.io/doc/administration/requirements/java/) · [Docker Desktop Kubernetes setup](https://docs.docker.com/desktop/use-desktop/kubernetes/)

Open PowerShell in the cloned repository so the relative file paths below resolve correctly. If you still need the source, run:

```powershell
git clone https://github.com/Shayan614/Jenkins-implementation.git
Set-Location Jenkins-implementation
```

Check the tools and cluster before proceeding:

```powershell
python --version
git --version
docker version
kubectl version --client
java -version
javac -version
Get-Service Jenkins
kubectl config use-context docker-desktop
kubectl get nodes
```

`docker version` should show both client and server information. The Kubernetes node should show `Ready`. The pipeline uses the `docker-desktop` context and the `default` namespace. Run the manual commands in that context and namespace too. The Windows account running Jenkins needs Git, Docker, and `kubectl` on its PATH, access to the running Docker engine and workspace mounts, and a kubeconfig with permission to deploy to `default`. Jenkins runs the tests in a Python container.

## 3. Starting and stopping Jenkins

Jenkins is installed as a Windows service. Open PowerShell as Administrator and run the command for the action you need.

```powershell
Start-Service Jenkins
Stop-Service Jenkins
Get-Service Jenkins
```

Open [the Jenkins dashboard](http://localhost:8080) once the service is running. To manage it graphically, run `services.msc`, find **Jenkins**, and use **Start** or **Stop** from its context menu. To start Jenkins only when needed, open **Properties**, set **Startup type** to **Manual**, and click **Apply**.

## 4. Running Flask locally

Create and activate a virtual environment, install the pinned Flask and pytest dependencies, and start the server.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

If `python` points to another installed version, use `py -3.14 -m venv .venv` for the first command. If activation is blocked by PowerShell policy, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and retry in the same window.

Open [the local application](http://localhost:5000).

| Endpoint | Purpose |
|---|---|
| `/` | Renders the home page with the current `APP_VERSION`. |
| `/about` | Renders the about page. |
| `/health` | Returns HTTP 200 and JSON `{"status":"healthy"}` for probe and deployment checks. |

Press **Ctrl+C** to stop Flask and free port 5000 before starting the standalone Docker container. In the activated environment, run the four tests for the home response, version display, about response, and health payload.

```powershell
python -m pytest -v
```

## 5. Understanding and building the Docker image

The repository uses this Dockerfile.

```dockerfile
# Use a small Python 3.14 base image.
FROM python:3.14-slim

# Run all following commands from the application directory.
WORKDIR /app

# Skip bytecode files and send Python logs straight to Docker.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Copy the dependency list first so code changes can reuse the install layer.
COPY requirements.txt .

# Install the app and test dependencies without retaining pip downloads.
RUN pip install --no-cache-dir -r requirements.txt

# Include the Flask entry point and the tests for in-container verification.
COPY app.py test_app.py ./

# Include the HTML pages Flask renders.
COPY templates/ templates/

# Include the stylesheet served by Flask.
COPY static/ static/

# Document the HTTP port used by Flask.
EXPOSE 5000

# Start the Flask app by default.
CMD ["python", "app.py"]
```

| Instruction | Purpose |
|---|---|
| `FROM` | Starts from the slim Python 3.14 Linux image. |
| `WORKDIR` | Sets `/app` as the working directory. |
| `ENV` | Suppresses bytecode files and sends Python output to container logs without buffering. |
| `COPY requirements.txt` | Copies dependencies first so code edits can reuse the install layer. |
| `RUN pip install` | Installs Flask and pytest without retaining pip's download cache. |
| Remaining `COPY` instructions | Add the app, tests, templates, and static assets to the image. |
| `EXPOSE` | Documents the container's HTTP port. Publishing it requires a runtime mapping such as `-p`. |
| `CMD` | Defaults to starting Flask with `python app.py`. |

Build from the current directory and list the resulting image.

```powershell
docker build -t jenkins-cicd-demo:1.0 .
docker images
```

A **Dockerfile** is a build recipe. An **image** is the packaged build output. A **container** is an instance created from an image. A **repository** groups related images under one name. A **tag** is a label that identifies an image in that repository. The tag `1.0` is independent of `APP_VERSION` in `app.py`. For a Version 1.0 baseline, set the source value before building. The current source already displays Version 2.0, so follow the baseline preparation in [section 12](#12-live-cicd-demonstration) before rehearsing the transition.

## 6. Running the Docker container

Create and start the container in the background, then check its status.

```powershell
docker run -d --name jenkins-demo-container -p 5000:5000 jenkins-cicd-demo:1.0
docker ps
docker ps -a
```

In `-p 5000:5000`, the first port belongs to Windows and the second belongs to the container. Open [the standalone container](http://localhost:5000). `docker ps` lists running containers, and `docker ps -a` includes stopped containers.

`docker run` creates and starts a new container. `docker start` restarts an existing stopped container with its original image and settings. Use these commands as needed. Stop a running container before removing it.

```powershell
docker stop jenkins-demo-container
docker start jenkins-demo-container
docker stop jenkins-demo-container
docker rm jenkins-demo-container
```

After editing the source, rebuild the image, stop and remove the old container, then repeat `docker run` to create one from the rebuilt image.

## 7. Creating a Docker Hub repository

Sign in to Docker Hub, open **Repositories**, and select **Create repository**. Use namespace `shayanbaig201`, name `jenkins-cicd-demo`, and visibility **Public**. If it already exists and you have push access, use the existing repository. [Create a Docker Hub repository](https://docs.docker.com/docker-hub/repos/create/)

Sign in from PowerShell with the Docker Hub username and supply your personal access token at the password prompt. [Create a personal access token](#9-configuring-docker-hub-credentials-in-jenkins)

```powershell
docker login -u shayanbaig201
docker tag jenkins-cicd-demo:1.0 shayanbaig201/jenkins-cicd-demo:1.0
docker push shayanbaig201/jenkins-cicd-demo:1.0
```

```text
docker tag LOCAL_IMAGE:TAG USERNAME/REPOSITORY:TAG
```

The local image name is `jenkins-cicd-demo`, the Docker Hub username and namespace are `shayanbaig201`, the remote repository name is `jenkins-cicd-demo`, and the tag is `1.0`. Tagging adds a registry-qualified reference to the same image. Docker Hub distributes the image to Kubernetes nodes, where the container runtime runs the application.

## 8. Manual Kubernetes deployment

Use this path after pushing the `1.0` image. Check that the node is ready, apply the Deployment, then apply the Service. The read commands show the corresponding resources as they become available.

```powershell
kubectl get nodes
kubectl apply -f deployment.yaml
kubectl get deployments
kubectl get pods
kubectl apply -f service.yaml
kubectl get services
kubectl get all
kubectl rollout status deployment/jenkins-cicd-demo --timeout=120s
```

Open [the Kubernetes application](http://localhost:30080) after the rollout completes. Reapplying the checked-in Deployment after a Jenkins rollout selects the manual `:1.0` image again.

### Deployment manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jenkins-cicd-demo
  labels:
    app: jenkins-cicd-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jenkins-cicd-demo
  template:
    metadata:
      labels:
        app: jenkins-cicd-demo
    spec:
      containers:
        - name: jenkins-cicd-demo
          image: shayanbaig201/jenkins-cicd-demo:1.0
          imagePullPolicy: Always
          ports:
            - containerPort: 5000
          livenessProbe:
            httpGet:
              path: /health
              port: 5000
            initialDelaySeconds: 5
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /health
              port: 5000
            initialDelaySeconds: 2
            periodSeconds: 5
```

| Field | Meaning |
|---|---|
| `apiVersion`, `kind` | `apps/v1` identifies the API group and version for the Deployment. |
| `metadata` | Names the resource `jenkins-cicd-demo` and applies its resource label. |
| `spec.replicas` | Requests one Pod at steady state. |
| `spec.selector.matchLabels` | Matches the Pods with `app: jenkins-cicd-demo` managed by this Deployment. |
| `spec.template` | Defines new Pods, including their labels, containers, and probes. |
| Container `name` | Identifies `jenkins-cicd-demo` inside the Pod and gives Jenkins the name to target when setting the image. |
| `image` | Uses the public Docker Hub image tagged `1.0` for manual deployment. |
| `imagePullPolicy` | `Always` tells Kubernetes to resolve the tag through the registry each time the container starts. Cached layers can be reused. |
| `containerPort` | Declares that the container listens on port 5000. |

The **Deployment** manages releases through **ReplicaSets**. Each ReplicaSet maintains its desired number of **Pods** for a given Pod template. A Pod is the unit Kubernetes schedules and contains the **container**, which runs Flask. A **Service** provides stable access to matching Pods as those Pods are replaced.

Both probes send HTTP requests to `/health` on container port 5000. The liveness probe starts after a 5-second delay and checks every 10 seconds. After consecutive failures reach the threshold, Kubernetes restarts the container. The readiness probe starts after a 2-second delay and checks on a 5-second schedule. When readiness fails enough times, Kubernetes stops routing Service traffic to the Pod until it recovers. Both use the default failure threshold of three. [Kubernetes probe behavior](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)

### Service manifest

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jenkins-cicd-demo-service
  labels:
    app: jenkins-cicd-demo
spec:
  type: NodePort
  selector:
    app: jenkins-cicd-demo
  ports:
    - port: 5000
      targetPort: 5000
      nodePort: 30080
      protocol: TCP
```

| Field | Meaning |
|---|---|
| `apiVersion`, `kind` | `v1` identifies the core Kubernetes API version for the Service. |
| `metadata` | Names the resource `jenkins-cicd-demo-service` and applies its resource label. |
| `selector` | Sends traffic to ready Pods with `app: jenkins-cicd-demo`, the label set in the Deployment's Pod template. |
| `type` | `NodePort` exposes the Service on a fixed port on the Kubernetes node. |
| `port` | Opens port 5000 on the Service's internal IP. |
| `targetPort` | Forwards traffic to port 5000 on the selected Pod. |
| `nodePort` | Exposes port 30080 for browser access on Docker Desktop. |
| `protocol` | Uses TCP to carry HTTP traffic. |

NodePort gives the demo a fixed browser URL without setting up an Ingress or load balancer. Port 30080 is within the default NodePort range of 30000–32767. The request path is Windows port 30080 → Service port 5000 → Pod port 5000. [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/#type-nodeport)

## 9. Configuring Docker Hub credentials in Jenkins

In Docker Home, go to **Settings → Personal access tokens → Generate new token**. Name it for the Jenkins demo, set an expiration, and choose **Repo Read & Write** so Jenkins can push to the repository. Copy the token when it is shown and store it securely. [Docker personal access tokens](https://docs.docker.com/security/access-tokens/personal-access-tokens/)

In Jenkins, go to **Manage Jenkins → Credentials → System → Global credentials (unrestricted) → Add Credentials**.

| Field | Value |
|---|---|
| Kind | Username with password |
| Scope | Global |
| Username | `shayanbaig201` |
| Password | Docker Hub Personal Access Token |
| ID | `dockerhub-credentials` |
| Description | Docker Hub Credentials |

Jenkins needs the credentials to authenticate Docker before publishing the image. The Jenkinsfile refers to the credential ID and binds its fields inside the authentication stage. Keep the token out of source files, GitHub commits, command arguments, and logs. A recreated pipeline can reuse the same valid credentials.

## 10. Creating the Jenkins pipeline

From the Jenkins dashboard, select **New Item**, enter the item name, choose **Pipeline**, and click **OK**. In the **Pipeline** section, use these settings.

| Field | Value |
|---|---|
| Item name | `jenkins-cicd-demo` |
| Item type | Pipeline |
| Definition | Pipeline script from SCM |
| SCM | Git |
| Repository URL | `https://github.com/Shayan614/Jenkins-implementation.git` |
| Credentials | None, because the repository is public |
| Branch Specifier | `*/main` |
| Script Path | `Jenkinsfile` |
| Lightweight checkout | Enabled |

SCM stands for source control management. Keeping the Jenkinsfile in GitHub lets Jenkins load the pipeline definition from the same repository and branch as the app. Lightweight checkout retrieves the script when supported. The pipeline's Checkout stage retrieves the project files for the build.

Click **Save**, then **Build Now** to run the first build and initialize the polling trigger. Open the build number under **Build History**, then select **Console Output** to follow the stages and see the final deployment result.

## 11. Understanding the Jenkinsfile

| Order | Stage | What it does |
|---|---|---|
| 1 | Checkout | Runs `checkout scm` to fetch the configured Git revision into the Jenkins workspace. |
| 2 | Docker Hub Authentication | Binds `dockerhub-credentials` to `DOCKERHUB_USER` and `DOCKERHUB_TOKEN`, validates the username and token presence, and pipes the token to `docker login --password-stdin`. |
| 3 | Install Dependencies & Test | Mounts the workspace into a disposable `python:3.14-slim` container, installs `requirements.txt`, and runs pytest. A failed test stops the pipeline before publishing. |
| 4 | Build Docker Image | Builds the Dockerfile and tags the result with the configured Docker Hub repository and build number. |
| 5 | Push Docker Image | Pushes that tagged image to Docker Hub. |
| 6 | Deploy to Kubernetes | Uses `kubectl set image --local` to render a temporary YAML file with the new image, applies it, removes the temporary file, and applies `service.yaml`. The checked-in manifest retains its manual `1.0` tag. |
| 7 | Verify Deployment | Waits up to 120 seconds for rollout completion, lists Deployments, Pods, and Services, and compares the Deployment's configured image with the expected tag. It tries the NodePort `/health` endpoint up to five times, requiring HTTP 200 and a JSON status of `healthy`. |

| Variable | Value and purpose |
|---|---|
| `IMAGE_NAME` | `shayanbaig201/jenkins-cicd-demo`, the publish and pull location. |
| `IMAGE_TAG` | `build-${BUILD_NUMBER}`, such as `build-7`. Jenkins increments `BUILD_NUMBER` within the job so successive runs have distinct tags. Recreating the job can restart numbering. |
| `KUBE_CONTEXT` | `docker-desktop`, the target cluster. |
| `KUBE_NAMESPACE` | `default`, the target namespace. |

The pipeline uses any eligible agent, so the eligible executor for this demo must support Windows batch and PowerShell. It skips the implicit checkout, prevents concurrent runs of the job, and caps each run at 20 minutes. `pollSCM('* * * * *')` checks for changes approximately every minute and schedules a build when GitHub's configured branch changes.

The rendered manifest keeps the same Deployment kind, name, and namespace. Applying it updates the existing Deployment. When the Pod template's image reference changes, Kubernetes creates a new ReplicaSet and scales down the old one as the new Pod becomes ready. The Service keeps its address and routes to matching ready Pods during the rollout. [Kubernetes rolling updates](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)

## 12. Live CI/CD demonstration

1. **Prepare Version 1.0 before the presentation.** The current source is at Version 2.0. Follow the source reset in [section 14](#14-resetting-for-another-demonstration) to commit and push `APP_VERSION = "1.0"` to `main`. If using the manual baseline, build and publish `:1.0` from that source before applying the manifests.
2. Start Docker Desktop with Kubernetes enabled, start the Jenkins service, and confirm the node is ready.
3. Open [the Kubernetes application](http://localhost:30080) and verify that it displays **Version 1.0**. If the baseline is missing or polling has yet to be initialized, click **Build Now** with Version 1.0 on `main`, wait for success, then check the browser again.
4. In `app.py`, change `APP_VERSION = "1.0"` to `APP_VERSION = "2.0"` and save.
5. Commit and push the application change.

   ```powershell
   git add app.py
   git commit -m "Update application to version 2.0"
   git push origin main
   ```

6. Within about a minute, SCM polling detects the new commit. Open the new Jenkins build and watch the stages in **Console Output**. After the push stage, check the Docker Hub repository's **Tags** view for the corresponding `build-<number>` tag.
7. Watch the Deployment roll out and check the image, Pods, and Service using the commands below.
8. Once Jenkins reports success, refresh [the application](http://localhost:30080) and confirm **Version 2.0** appears.

After the Git push, Jenkins handles the Docker build, Docker push, and Kubernetes deployment automatically. These commands only observe the rollout and query the deployed state.

```powershell
kubectl rollout status deployment/jenkins-cicd-demo --timeout=120s
kubectl get deployment jenkins-cicd-demo -o 'jsonpath={.spec.template.spec.containers[0].image}'
kubectl get pods -l app=jenkins-cicd-demo
kubectl get services
```

## 13. Troubleshooting

| Problem | What to check |
|---|---|
| Jenkins dashboard fails to open | Check `Get-Service Jenkins`, start it from administrator PowerShell if stopped, and retry port 8080. If startup fails, check the Windows service logs and the Java installation. |
| Docker Desktop is stopped | Start it and wait until `docker version` reports the server. If Docker works interactively but fails in Jenkins, check access from the Jenkins service account. |
| Kubernetes node is missing or `NotReady` | Check Docker Desktop's Kubernetes status and `kubectl config current-context`. Wait for `kubectl get nodes` to report `Ready`. |
| Docker Hub authentication fails | Verify `dockerhub-credentials`, the namespace username, token validity, and read/write permissions. Check that the account can push to the repository. |
| Image tag is incorrect | Compare the Deployment image with the Docker Hub tag list. The manual manifest expects `:1.0`, while Jenkins publishes `:build-<number>`. |
| Old application version appears | Check `APP_VERSION` in the revision Jenkins checked out, confirm rollout completion and the deployed tag, then refresh the browser at port 30080. Port 5000 can still show a separate local or standalone instance. |
| Port 5000 is occupied | Stop the Flask server with **Ctrl+C** or stop the container publishing that port. Use the commands below if the owner is unclear. |
| Container name already exists | Check `docker ps -a`. Use `docker start jenkins-demo-container` for a stopped container you want to reuse. For a replacement, stop the old container if running, remove it, then run a new one. |
| Pod stays unready | Use `kubectl describe pod POD_NAME` for events and `kubectl logs POD_NAME` for Flask output. Replace `POD_NAME` with a name from `kubectl get pods`. Check image pull errors and probe failures on `/health`. |
| Jenkins build fails | In **Console Output**, find the first failed stage. Check its error and verify Docker, Git, and cluster access under the Jenkins account. |
| SCM polling misses the change | Run the first build manually if needed. Confirm the commit is on GitHub's `main`, the branch specifier is `*/main`, and **Git Polling Log** shows Jenkins can contact GitHub. Check the queue for a build waiting on an executor or an earlier run. |

For a port conflict, look for a `LISTENING` row whose local address ends in `:5000`. Read the PID in the last column and substitute it for `PROCESS_ID` below.

```powershell
netstat -ano | findstr :5000
tasklist /FI "PID eq PROCESS_ID"
```

After confirming the PID belongs to your own Flask process, stop it from its original terminal if possible. If that terminal is unavailable, use `Stop-Process -Id PROCESS_ID` with the confirmed numeric PID. If Docker owns the listener, stop the specific container with `docker stop`. Rerun the port check before restarting Flask or Docker.

## 14. Resetting for another demonstration

1. Wait for any active Jenkins run to finish. Open the `jenkins-cicd-demo` job and use **Delete Pipeline** or **Delete Project** in its menu, then confirm deletion. The existing Jenkins credential can be reused.
2. Confirm you are targeting `docker-desktop` and the `default` namespace. Delete the demo Deployment and Service. The file identifies the Deployment by name even if Jenkins changed its image.

   ```powershell
   kubectl config current-context
   kubectl delete -f deployment.yaml
   kubectl delete -f service.yaml
   kubectl get all
   ```

3. Stop and remove the standalone container if present. If it is already stopped, proceed to removal.

   ```powershell
   docker ps -a
   docker stop jenkins-demo-container
   docker rm jenkins-demo-container
   docker ps -a
   ```

4. List local images and remove only this project's tags that you intend to discard. Substitute your actual build number for the example `build-7`.

   ```powershell
   docker images
   docker rmi jenkins-cicd-demo:1.0
   docker rmi shayanbaig201/jenkins-cicd-demo:1.0
   docker rmi shayanbaig201/jenkins-cicd-demo:build-7
   docker images
   ```

   Check for containers using an image if Docker reports that it is in use. Local tag removal leaves Docker Hub tags available.
5. Optionally delete and recreate the public Docker Hub repository from [section 7](#7-creating-a-docker-hub-repository) if you own it and intend to discard every published tag. To retain the repository, keep it and delete only any specific demo tags you want removed. Publish the image again before deploying if its tag was removed remotely.
6. Set `APP_VERSION = "1.0"` in `app.py`. If it changed, commit and push the baseline to `main` so Jenkins will build that version.

   ```powershell
   git add app.py
   git commit -m "Reset application to version 1.0 for demonstration"
   git push origin main
   ```

7. Repeat the implementation steps. Build and publish the Version 1.0 image for the manual walkthrough, recreate the Jenkins job with its existing credentials, and run its initial build before the live change.

## 15. Command and port reference

| Area | Commands | Use |
|---|---|---|
| Git | `git status`, `git add app.py`, `git commit -m "Describe change"`, `git push origin main` | Inspect, stage, commit, and publish the demo change. |
| Docker | `docker build -t jenkins-cicd-demo:1.0 .`, `docker images`, `docker ps -a` | Build the image and inspect images and containers. |
| Docker Hub | `docker login -u shayanbaig201`, `docker tag jenkins-cicd-demo:1.0 shayanbaig201/jenkins-cicd-demo:1.0`, `docker push shayanbaig201/jenkins-cicd-demo:1.0` | Authenticate, assign a registry tag, and publish it. |
| Kubernetes | `kubectl get nodes`, `kubectl get deployment,pods,service`, `kubectl rollout status deployment/jenkins-cicd-demo` | Check the cluster, list resources, and track rollout progress. |
| Jenkins | `Start-Service Jenkins`, `Stop-Service Jenkins`, `Get-Service Jenkins` | Control and inspect the Windows service from administrator PowerShell. |

| Port | Purpose |
|---|---|
| 5000 | Flask application and standalone Docker container |
| 30080 | Kubernetes NodePort |
| 8080 | Jenkins dashboard |
