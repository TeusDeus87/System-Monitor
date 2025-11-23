# System Monitor Web App

This project provides a system resource utilization monitoring solution built with Python/Flask and deployed using Kubernetes, Prometheus, Grafana, and Alertmanager. It periodically collects key system resource metrics (CPU, Memory, Disk, Network) using psutil, exposes them via a dedicated Prometheus endpoint, visualizes status in Grafana, and triggers Slack alerts based on system health.

## Table of Contents

- [Architecture](#architecture)  
- [Requirements](#requirements)  
- [Project Structure](#project-structure)  
- [Local Deployment (Minikube)](#local-deployment-minikube)  
- [Observability](#observability)  
- [Alerts](#alerts)  
- [System Monitor Visuals](#system-monitor-visuals)
- [License](LICENSE.md)  
- [Contributing](CONTRIBUTING.md)

---

## Architecture

-   **Flask App**: every 7 seconds checks system resources, exposes `/metrics`.
-   **Prometheus**: scrapes `/metrics` every 15 s via a ServiceMonitor.
-   **Grafana**: visualizes system `CPU Usage`, `Memory Usage` and `Network Throughput`.
-   **Alertmanager**: alerts via `Slack` when system monitoring services are up and running.
-   **Kubernetes**: orchestrates deployment via `system-monitor-deployment.yaml`, `system-monitor-service.yaml`, `service-monitor.yaml`.

---

## Requirements

-   Docker  
-   Minikube
-   kubectl  
-   Helm  
-   Python 3.9+  
-   Prometheus + Grafana + AlertManager via Helm chart  

---

## Project Structure

```
.
├── app
│   ├── app.py
│   └── requirements.txt
├── grafana
│   └── grafana-dashboards-config.yaml
├── k8s
│   ├── heml-values.yaml
│   ├── service-monitor.yaml
│   ├── service-monitor-deployment.yaml    
│   └── system-monitor.yaml
├── prometheus
│   └── prometheus-rules-config.yaml
├── screenshots
│   ├── alertmanager.png
│   ├── grafana.png
│   ├── prometheus.png 
│   └── slack.png
├── CONTRIBUTING.md
├── Dockerfile
├── LICENSE.md
└── README.md
````

---

## Local Deployment (Minikube)

1.  **Start Minikube**:
    
    This command starts the Minikube virtual machine (VM) on your local machine, creating a single-node Kubernetes cluster allocating 4 CPU cores and 8 Gigabytes (8192 MB) of RAM.
    ```bash
    minikube start --cpus 4 --memory 8192
    ```
2.  **Set Docker environment to Minikube**:
    
    This command points your local `docker` CLI to Minikube's internal Docker daemon, allowing you to build images directly into the Minikube VM.
    ```bash
    eval $(minikube -p minikube docker-env)
    ```

3.  **Build the application container image**:
    
    This command builds the application's Docker image using the Docker daemon that you configured in the previous step. 
    
    ```bash
    docker build --no-cache -t system-monitor-app:v1.0 -f Dockerfile .
    ```
    _**Note**: The `--no-cache` flag forces Docker to build the image from scratch, with the latest source code or dependencies._

4.  **Deploy the monitoring stack**:
    
    This command installs the `kube-prometheus-stack` using Helm setting up Prometheus, Grafana, and Alertmanager. 
    ```bash
    helm install prometheus prometheus-community/kube-prometheus-stack \
      --version 55.5.0 \
      --namespace monitoring --create-namespace \
      --values k8s/helm-values.yaml
    ```
    _**Note**: The `helm-values.yaml` file overrides some default configuration values of the chart to save resources and improve stability._
    
    _The `Alertmanager` configuration specification, including the global routing logic and the Slack receiver definition, is embedded within this file as well._

    _You will need to create a test Slack workspace and channel for the project if you don't already have one dedicated for testing and add the Webhook information to the **Alertmanager** `api_url` value within the `helm-values.yaml` file._

5.  **Apply the Kubernetes manifests**:

    This command creates the Kubernetes `Deployment` resource, responsible for maintaining the application's Pod replicas in the `default` namespace.
    ```bash
    kubectl apply -f k8s/system-monitor-deployment.yaml
    ```

    This command creates the stable Kubernetes `Service`, routing network traffic to the application Pods via a constant `Cluster IP` and `NodePort`.
    ```bash
    kubectl apply -f k8s/system-monitor-service.yaml
    ```

    This command creates the `ServiceMonitor` resource, instructing Prometheus to scrape metrics from the application's Service endpoint.
    ```bash
    kubectl apply -f k8s/service-monitor.yaml -n monitoring
    ``` 

    This command deploys the `PrometheusRule` custom resource, defining the health checks and alerting logic.
    ```bash
    kubectl apply -f prometheus/prometheus-rules-config.yaml -n monitoring
    ``` 

    This command creates or replaces the `ConfigMap` containing the full JSON definition of the Grafana dashboard for automated provisioning.
    ```bash
    kubectl apply -f grafana/grafana-dashboards-config.yaml -n monitoring
    ``` 

6.  **Port-forward services for local access**:

    Run these commands in **separate terminal windows** or in the background (`&`) to access the UIs.

    **Prometheus UI:**
    ```bash
    kubectl port-forward svc/prometheus-kube-prometheus-prometheus -n monitoring 9090:9090 &
    ```
    **Grafana UI:**
    ```bash
    kubectl port-forward svc/prometheus-grafana -n monitoring 3000:80 &
    ```
    **Alertmanager UI:**
    ```bash
    kubectl port-forward svc/prometheus-kube-prometheus-alertmanager -n monitoring 9093:9093 &
    ```

7.  **Access (URLs once port-forwarded):**

    **Prometheus UI:** `http://localhost:9090`

    **Alertmanager UI:** `http://localhost:9093`

    **Grafana UI:** `http://localhost:3000`
    - _Default login **admin**/**prom-operator**._
    - _Check `kubectl get secret prometheus-stack-grafana -n monitoring -o jsonpath='{.data.admin-password}' | base64 --decode` if default password is unknown._

---

## Observability

- **Dashboards**: Automatically provisioned through `grafana-dashboards-config.yaml`.

- **Visualizes**:
    - _Total CPU Usage (%)_
    - _Memory Usage (%), Memory Usage (GB)_
    - _Network Throughput (MB), Network Packet Flow_

---

## Alerts
Defined in `k8s/prometheus-rules-config.yaml`:

**Triggers**:
- `count(system_cpu_total_percent) > 0 and`
- `count(system_memory_percent) > 0`
- `count(system_memory_used_gb) > 0`
- `count(system_network_bytes_recv_mb) > 0 and`
- `count(system_network_bytes_sent_mb) > 0 and`
- `count(system_network_packets_recv) > 0 and`
- `count(system_network_packets_sent) > 0`

---

## System Monitor Visuals
This brief section showcases the application's main interfaces.

**Prometheus UI**
![Prometheus web user interface showing a graph visualization](screenshots/prometheus.png)

**Grafana Dashboard**
![Grafana dashboard displaying several panels and time-series data](screenshots/grafana.png)

**Alertmanager Status**
![Alertmanager interface showing active and suppressed alerts](screenshots/alertmanager.png)

**Slack Notification Example**
![Slack message showing a formatted alert notification with details](screenshots/slack.png)

---