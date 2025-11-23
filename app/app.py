import psutil
import time
import datetime
from flask import Flask, render_template, jsonify
# Import Prometheus client library components
from prometheus_client import Gauge, generate_latest, Counter, CONTENT_TYPE_LATEST
import os # Import os module to get environment variables

# --- Configuration ---
# Interval in seconds to collect data (not strictly used by Prometheus, but good for internal collection loops)
COLLECTION_INTERVAL_SECONDS = 7

# Flask application instance
app = Flask(__name__)

# --- Prometheus Metrics Initialization ---
# Define Gauges for various system metrics.
# Gauges are used for values that can go up and down.

# CPU Metrics
# Gauge to track total CPU usage percentage
cpu_total_percent_gauge = Gauge(
    'system_cpu_total_percent',
    'Total CPU usage percentage of the system.'
)
# Gauge to track per-CPU usage percentage, with a 'cpu_id' label for each core
cpu_per_cpu_percent_gauge = Gauge(
    'system_cpu_per_cpu_percent',
    'Per-CPU usage percentage of the system.',
    ['cpu_id'] # Label for individual CPU cores
)

# Memory Metrics
# Gauge for total memory in GB
memory_total_gb_gauge = Gauge(
    'system_memory_total_gb',
    'Total memory available in GB.'
)
# Gauge for available memory in GB
memory_available_gb_gauge = Gauge(
    'system_memory_available_gb',
    'Available memory in GB.'
)
# Gauge for used memory in GB
memory_used_gb_gauge = Gauge(
    'system_memory_used_gb',
    'Used memory in GB.'
)
# Gauge for memory usage percentage
memory_percent_gauge = Gauge(
    'system_memory_percent',
    'Memory usage percentage.'
)

# Disk Metrics
# Gauge for total disk space in GB, labeled by device and mountpoint
disk_total_gb_gauge = Gauge(
    'system_disk_total_gb',
    'Total disk space in GB.',
    ['device', 'mountpoint'] # Labels for disk device and mount point
)
# Gauge for used disk space in GB, labeled by device and mountpoint
disk_used_gb_gauge = Gauge(
    'system_disk_used_gb',
    'Used disk space in GB.',
    ['device', 'mountpoint'] # Labels for disk device and mount point
)
# Gauge for free disk space in GB, labeled by device and mountpoint
disk_free_gb_gauge = Gauge(
    'system_disk_free_gb',
    'Free disk space in GB.',
    ['device', 'mountpoint'] # Labels for disk device and mount point
)
# Gauge for disk usage percentage, labeled by device and mountpoint
disk_percent_gauge = Gauge(
    'system_disk_percent',
    'Disk usage percentage.',
    ['device', 'mountpoint'] # Labels for disk device and mount point
)

# Network Metrics
# Gauge for bytes sent in MB
network_bytes_sent_mb_gauge = Gauge(
    'system_network_bytes_sent_mb',
    'Network bytes sent in MB.'
)
# Gauge for bytes received in MB
network_bytes_recv_mb_gauge = Gauge(
    'system_network_bytes_recv_mb',
    'Network bytes received in MB.'
)
# Gauge for packets sent
network_packets_sent_gauge = Gauge(
    'system_network_packets_sent',
    'Network packets sent.'
)
# Gauge for packets received
network_packets_recv_gauge = Gauge(
    'system_network_packets_recv',
    'Network packets received.'
)

# --- Psutil functions (unchanged from your original code, but now also update Prometheus metrics) ---
def get_cpu_info():
    """
    Collects CPU usage information and updates Prometheus gauges.
    Returns:
        dict: A dictionary containing CPU percentage and per-CPU percentages.
    """
    cpu_percent = psutil.cpu_percent(interval=None) # Non-blocking call for total CPU
    cpu_percents = psutil.cpu_percent(interval=None, percpu=True) # Non-blocking call for per-CPU

    # Update Prometheus CPU metrics
    cpu_total_percent_gauge.set(cpu_percent) # Set the total CPU percentage gauge
    for i, percent in enumerate(cpu_percents):
        cpu_per_cpu_percent_gauge.labels(cpu_id=f'cpu{i}').set(percent) # Set per-CPU gauge with label

    return {
        "total_percent": cpu_percent,
        "per_cpu_percent": cpu_percents
    }

def get_memory_info():
    """
    Collects memory usage information and updates Prometheus gauges.
    Returns:
        dict: A dictionary containing total, available, used, and usage percentage.
    """
    mem = psutil.virtual_memory()
    
    # Calculate values in GB
    total_gb = round(mem.total / (1024**3), 2)
    available_gb = round(mem.available / (1024**3), 2)
    used_gb = round(mem.used / (1024**3), 2)

    # Update Prometheus Memory metrics
    memory_total_gb_gauge.set(total_gb)
    memory_available_gb_gauge.set(available_gb)
    memory_used_gb_gauge.set(used_gb)
    memory_percent_gauge.set(mem.percent)

    return {
        "total_gb": total_gb,
        "available_gb": available_gb,
        "used_gb": used_gb,
        "percent": mem.percent
    }

def get_disk_info():
    """
    Collects disk usage information for specified relevant partitions and updates Prometheus gauges.
    By default, it focuses on the root partition '/'.
    Returns:
        list: A list of dictionaries, each containing disk usage for a relevant partition.
    """
    disk_partitions = psutil.disk_partitions()
    disk_usages = []
    # Define a list of relevant mount points to monitor
    # You can extend this list if you want to include other main partitions like '/home', '/var', etc.
    # Note: On Windows, mountpoints might look like 'C:\\'
    RELEVANT_MOUNT_POINTS = ["/", "C:\\"] # Added C:\\ for Windows compatibility

    for partition in disk_partitions:
        # Only process partitions that are in our relevant list
        if partition.mountpoint in RELEVANT_MOUNT_POINTS:
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                
                # Calculate values in GB
                total_gb = round(usage.total / (1024**3), 2)
                used_gb = round(usage.used / (1024**3), 2)
                free_gb = round(usage.free / (1024**3), 2)

                # Update Prometheus Disk metrics with labels
                disk_total_gb_gauge.labels(device=partition.device, mountpoint=partition.mountpoint).set(total_gb)
                disk_used_gb_gauge.labels(device=partition.device, mountpoint=partition.mountpoint).set(used_gb)
                disk_free_gb_gauge.labels(device=partition.device, mountpoint=partition.mountpoint).set(free_gb)
                disk_percent_gauge.labels(device=partition.device, mountpoint=partition.mountpoint).set(usage.percent)

                disk_usages.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "total_gb": total_gb,
                    "used_gb": used_gb,
                    "free_gb": free_gb,
                    "percent": usage.percent
                })
            except PermissionError:
                # Handle cases where access to a partition might be denied
                print(f"Warning: Permission denied for disk partition: {partition.mountpoint}")
                continue
    return disk_usages

def get_network_info():
    """
    Collects network I/O statistics and updates Prometheus gauges.
    Returns:
        dict: A dictionary containing bytes sent, bytes received, and packet counts.
    """
    net_io = psutil.net_io_counters()
    
    # Calculate values in MB
    bytes_sent_mb = round(net_io.bytes_sent / (1024**2), 2)
    bytes_recv_mb = round(net_io.bytes_recv / (1024**2), 2)

    # Update Prometheus Network metrics
    network_bytes_sent_mb_gauge.set(bytes_sent_mb)
    network_bytes_recv_mb_gauge.set(bytes_recv_mb)
    network_packets_sent_gauge.set(net_io.packets_sent)
    network_packets_recv_gauge.set(net_io.packets_recv)

    return {
        "bytes_sent_mb": bytes_sent_mb,
        "bytes_recv_mb": bytes_recv_mb,
        "packets_sent": net_io.packets_sent,
        "packets_recv": net_io.packets_recv
    }

def collect_all_metrics():
    """
    Collects all system metrics and ensures Prometheus gauges are updated.
    Returns:
        dict: A comprehensive dictionary of current system metrics.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    
    # Call each function to collect data and implicitly update Prometheus gauges
    cpu_info = get_cpu_info()
    memory_info = get_memory_info()
    disk_info = get_disk_info()
    network_info = get_network_info()

    metrics = {
        "timestamp": timestamp,
        "cpu": cpu_info,
        "memory": memory_info,
        "disk": disk_info,
        "network": network_info
    }
    return metrics


# Flask routes
@app.route('/')
def index():
    """
    Renders the main dashboard page.
    Initial data is provided, but updates will come via API.
    """
    # Initial data fetch for the first page load
    # This also updates the Prometheus gauges
    system_metrics = collect_all_metrics()
    return render_template('index.html', metrics=system_metrics)

@app.route('/api/metrics')
def api_metrics():
    """
    API endpoint that returns real-time system metrics as JSON.
    This also updates the Prometheus gauges.
    """
    system_metrics = collect_all_metrics()
    return jsonify(system_metrics) # Use jsonify to return JSON

@app.route('/metrics')
def prometheus_metrics():
    """
    Prometheus endpoint that exposes collected metrics in a format Prometheus can scrape.
    When Prometheus scrapes this endpoint, it will receive the latest values of our gauges.
    """
    # Ensure all metrics are collected and updated before exposure
    collect_all_metrics()
    # Generate the latest metrics in Prometheus exposition format
    return generate_latest().decode('utf-8'), 200, {'Content-Type': CONTENT_TYPE_LATEST}

# --- Run the Flask Application ---
if __name__ == '__main__':
    # You can change the port here if needed.
    # It's good practice to get the port from an environment variable for Docker/Kubernetes deployments.
    PORT = int(os.environ.get("PORT", 5000)) 
    print(f"Starting Flask application on http://0.0.0.0:{PORT}") # Listen on all interfaces
    print("Access this URL in your browser to view system metrics.")
    print(f"API endpoint for JSON metrics: http://0.0.0.0:{PORT}/api/metrics")
    print(f"Prometheus metrics endpoint: http://0.0.0.0:{PORT}/metrics")
    
    # Set debug=True for development, disable for production.
    # For production, consider using a production-ready WSGI server like Gunicorn.
    app.run(debug=True, host='0.0.0.0', port=PORT)





















