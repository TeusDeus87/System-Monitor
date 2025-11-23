# Uses slim version to keep the image size small.
FROM python:3.9-slim-buster

# Set the working directory in the container to /app.
WORKDIR /app

# Copy the requirements file from the 'app/' directory of your host
# into the current working directory (/app) inside the container.
COPY app/requirements.txt .

# Install any needed packages specified in 'requirements.txt'.
# The --no-cache-dir flag helps keep the image size down by not storing pip's cache.
# The --upgrade pip ensures pip itself is up-to-date.
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the rest of your application code (app.py) from the 'app/' directory
# into the current working directory (/app) inside the container.
COPY app/app.py .

# Expose port 5000 from the container.
# This informs Docker that the container will listen on this port at runtime.
EXPOSE 5000

# Define the command to run your application using Gunicorn.
# - '0.0.0.0:5000' specifies that Gunicorn should listen on all network interfaces on port 5000.
# - 'app:app' tells Gunicorn to find the Flask application instance named 'app'
#   within the 'app.py' file (module named 'app'). This is updated from 'main:app'.
# - '-w 4' specifies 4 worker processes. Adjust this based on your available CPU cores.
# - '--threads 2' specifies 2 threads per worker.
# - '--timeout 120' sets the worker timeout to 120 seconds.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app", "-w", "4", "--threads", "2", "--timeout", "120"]