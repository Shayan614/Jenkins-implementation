
pipeline {
    agent any

    environment {
        IMAGE_NAME = 'shayanbaig201/jenkins-cicd-demo'
        IMAGE_TAG = "build-${BUILD_NUMBER}"
        KUBE_CONTEXT = 'docker-desktop'
        KUBE_NAMESPACE = 'default'
    }

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 20, unit: 'MINUTES')
    }

    triggers {
        pollSCM('* * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Docker Hub Authentication') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DOCKERHUB_USER',
                    passwordVariable: 'DOCKERHUB_TOKEN'
                )]) {
                    powershell '''
                        # Prevent unwanted encoding bytes.
                        $utf8 = [System.Text.UTF8Encoding]::new($false)
                        [Console]::InputEncoding = $utf8
                        [Console]::OutputEncoding = $utf8
                        $OutputEncoding = $utf8

                        # Validate credentials without exposing them.
                        if ($env:DOCKERHUB_USER -ne 'shayanbaig201') {
                            throw 'Incorrect Docker Hub username'
                        }

                        if ([string]::IsNullOrWhiteSpace($env:DOCKERHUB_TOKEN)) {
                            throw 'Docker Hub token is empty'
                        }

                        # Authenticate securely.
                        $env:DOCKERHUB_TOKEN.Trim() | docker login -u $env:DOCKERHUB_USER --password-stdin

                        if ($LASTEXITCODE -ne 0) { exit 1 }

                        Write-Host 'Docker Hub authentication successful.'
                    '''
                }
            }
        }

        stage('Install Dependencies & Test') {
            steps {
                // Test the checked-out files in a disposable Python container.
                bat '''
                    docker run --rm -e PYTHONDONTWRITEBYTECODE=1 -v "%WORKSPACE%:/app" -w "/app" python:3.14-slim sh -c "pip install --no-cache-dir -r requirements.txt && python -m pytest -v -p no:cacheprovider" || exit /b 1
                '''
            }
        }

        stage('Build Docker Image') {
            steps {
                bat '''
                    docker build -t "%IMAGE_NAME%:%IMAGE_TAG%" "." || exit /b 1
                '''
            }
        }

        stage('Push Docker Image') {
            steps {
                powershell '''
                    docker push "${env:IMAGE_NAME}:${env:IMAGE_TAG}"
                    if ($LASTEXITCODE -ne 0) { exit 1 }
                '''
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                // Render the deployment with the newly built image.
                bat '''
                    set "RENDERED_MANIFEST=%WORKSPACE%@tmp\\jenkins-cicd-demo-%IMAGE_TAG%.yaml"
                    kubectl --context "%KUBE_CONTEXT%" -n "%KUBE_NAMESPACE%" set image --local -f "deployment.yaml" "jenkins-cicd-demo=%IMAGE_NAME%:%IMAGE_TAG%" -o yaml > "%RENDERED_MANIFEST%" || exit /b 1
                    kubectl --context "%KUBE_CONTEXT%" -n "%KUBE_NAMESPACE%" apply -f "%RENDERED_MANIFEST%" || exit /b 1
                    del "%RENDERED_MANIFEST%" || exit /b 1
                    kubectl --context "%KUBE_CONTEXT%" -n "%KUBE_NAMESPACE%" apply -f "service.yaml" || exit /b 1
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                powershell '''
                    kubectl --context $env:KUBE_CONTEXT -n $env:KUBE_NAMESPACE rollout status deployment/jenkins-cicd-demo --timeout=120s
                    if ($LASTEXITCODE -ne 0) { exit 1 }

                    kubectl --context $env:KUBE_CONTEXT -n $env:KUBE_NAMESPACE get deployment,pods,service
                    if ($LASTEXITCODE -ne 0) { exit 1 }

                    $actualImage = kubectl --context $env:KUBE_CONTEXT -n $env:KUBE_NAMESPACE get deployment jenkins-cicd-demo -o 'jsonpath={.spec.template.spec.containers[0].image}'
                    if ($LASTEXITCODE -ne 0) { exit 1 }

                    $expectedImage = "${env:IMAGE_NAME}:${env:IMAGE_TAG}"

                    if ($actualImage -cne $expectedImage) {
                        Write-Host "Expected image $expectedImage but found $actualImage."
                        exit 1
                    }

                    # Allow a few seconds for the NodePort to serve the new pod.
                    for ($attempt = 1; $attempt -le 5; $attempt++) {
                        try {
                            $response = Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop 'http://localhost:30080/health'
                            $payload = $response.Content | ConvertFrom-Json -ErrorAction Stop

                            if ($response.StatusCode -eq 200 -and $payload.status -is [string] -and $payload.status -ceq 'healthy') {
                                Write-Host 'Health check passed.'
                                exit 0
                            }

                            Write-Host "Health check $attempt returned an unexpected response."
                        } catch {
                            Write-Host "Health check $attempt failed. $($_.Exception.Message)"
                        }

                        if ($attempt -lt 5) {
                            Start-Sleep -Seconds 2
                        }
                    }

                    Write-Host 'Health check failed after five attempts.'
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo "SUCCESS | http://localhost:30080 | Deployed ${env.IMAGE_NAME}:${env.IMAGE_TAG}"
        }

        failure {
            echo 'FAILURE | Check the Jenkins stage logs for details.'
        }
    }
}
