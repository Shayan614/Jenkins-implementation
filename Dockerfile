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
