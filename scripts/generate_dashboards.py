#!/usr/bin/env python
"""Generate Grafana dashboard JSON files for provisioning."""
import json, os

def build_host_overview():
    panels = []
    pid = [1]
    def next_id():
        v = pid[0]; pid[0] += 1; return v

    stat_cards = [
        ("CPU 使用率", '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)', "percent", 60, 80),
        ("内存使用率", '(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100', "percent", 70, 85),
        ("磁盘使用率", '(1 - node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"}) * 100', "percent", 70, 85),
        ("系统负载 (15m)", "node_load15", "none", 4, 8),
    ]
    for i, (title, expr, unit, warn, crit) in enumerate(stat_cards):
        panels.append({
            "id": next_id(),
            "gridPos": {"h": 4, "w": 3, "x": i*3, "y": 0},
            "type": "stat", "title": title,
            "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
            "targets": [{"expr": expr, "legendFormat": title, "refId": "A"}],
            "fieldConfig": {"defaults": {"unit": unit, "color": {"mode": "thresholds"},
                "thresholds": {"steps": [{"color": "green", "value": None}, {"color": "orange", "value": warn}, {"color": "red", "value": crit}]}, "min": 0}},
            "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}, "text": {"valueSize": 24}},
        })

    panels.append({
        "id": next_id(), "gridPos": {"h": 8, "w": 12, "x": 0, "y": 4},
        "type": "timeseries", "title": "CPU 使用率趋势",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)', "legendFormat": "CPU {{ instance }}", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "percent", "min": 0, "max": 100, "custom": {"lineInterpolation": "smooth", "showPoints": "never"}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max","lastNotNull"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 8, "w": 12, "x": 12, "y": 4},
        "type": "timeseries", "title": "内存使用率趋势",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": '(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100', "legendFormat": "内存 {{ instance }}", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "percent", "min": 0, "max": 100, "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max","lastNotNull"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 8, "w": 8, "x": 0, "y": 12},
        "type": "timeseries", "title": "磁盘使用率",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": '(node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"}) * 100', "legendFormat": "剩余 {{ instance }}", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "percent", "min": 0, "max": 100, "custom": {"lineInterpolation": "smooth", "showPoints": "never"}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","lastNotNull"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 8, "w": 8, "x": 8, "y": 12},
        "type": "timeseries", "title": "网络流量",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "rate(node_network_receive_bytes_total[5m])", "legendFormat": "接收", "refId": "A"}, {"expr": "rate(node_network_transmit_bytes_total[5m])", "legendFormat": "发送", "refId": "B"}],
        "fieldConfig": {"defaults": {"unit": "Bps", "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 8, "w": 8, "x": 16, "y": 12},
        "type": "timeseries", "title": "磁盘 I/O",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "rate(node_disk_read_bytes_total[5m])", "legendFormat": "读取", "refId": "A"}, {"expr": "rate(node_disk_written_bytes_total[5m])", "legendFormat": "写入", "refId": "B"}],
        "fieldConfig": {"defaults": {"unit": "Bps", "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 7, "w": 6, "x": 0, "y": 20},
        "type": "gauge", "title": "运行进程数",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "node_procs_running", "legendFormat": "运行中", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 200},{"color": "red", "value": 500}]}}},
        "options": {"reduceOptions": {"calcs": ["lastNotNull"]}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 7, "w": 6, "x": 6, "y": 20},
        "type": "gauge", "title": "上下文切换",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "rate(node_context_switches_total[5m])", "legendFormat": "切换/秒", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "cps", "color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 5000},{"color": "red", "value": 20000}]}}},
        "options": {"reduceOptions": {"calcs": ["lastNotNull"]}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 7, "w": 6, "x": 12, "y": 20},
        "type": "stat", "title": "TCP 连接数",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "node_netstat_Tcp_CurrEstab", "legendFormat": "已建立", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 200},{"color": "red", "value": 1000}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}},
    })
    panels.append({
        "id": next_id(), "gridPos": {"h": 7, "w": 6, "x": 18, "y": 20},
        "type": "stat", "title": "Uptime",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "time() - node_boot_time_seconds", "legendFormat": "运行时长", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "seconds", "color": {"mode": "fixed", "fixedColor": "green"}}},
        "options": {"colorMode": "value", "graphMode": "none", "reduceOptions": {"calcs": ["lastNotNull"]}},
    })

    return {
        "__inputs": [{"name": "DS_PROMETHEUS", "label": "Prometheus", "pluginId": "prometheus", "pluginName": "Prometheus", "type": "datasource"}],
        "__requires": [{"type": "grafana", "id": "grafana", "name": "Grafana", "version": "11.1.0"}, {"type": "datasource", "id": "prometheus", "name": "Prometheus", "version": "2.0.0"}],
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
        "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1, "id": None, "links": [], "liveNow": False,
        "panels": panels,
        "refresh": "30s", "schemaVersion": 39, "style": "dark",
        "tags": ["monitoring", "host", "node-exporter"],
        "templating": {"list": [{"current": {"selected": True, "text": "Prometheus", "value": "${DS_PROMETHEUS}"}, "hide": 0, "includeAll": False, "multi": False, "name": "ds_prometheus", "options": [], "query": "prometheus", "queryValue": "", "refresh": 1, "regex": "", "skipUrlSync": False, "type": "datasource"}]},
        "time": {"from": "now-6h", "to": "now"},
        "timepicker": {"refresh_intervals": ["5s", "10s", "30s", "1m", "5m", "15m", "30m", "1h", "2h", "1d"]},
        "timezone": "Asia/Shanghai",
        "title": "主机概览 - Host Overview",
        "uid": "host-overview",
        "version": 1, "weekStart": "",
    }


def build_container_overview():
    panels = []
    pid = [1]
    def next_id():
        v = pid[0]; pid[0] += 1; return v

    panels.append({"id": next_id(), "gridPos": {"h": 3, "w": 6, "x": 0, "y": 0}, "type": "stat", "title": "运行中容器数",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'count(container_last_seen{container_label_monitoring_role!=""})', "legendFormat": "容器数", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 10},{"color": "red", "value": 20}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 3, "w": 6, "x": 6, "y": 0}, "type": "stat", "title": "CPU 总量",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'sum(rate(container_cpu_usage_seconds_total{container_label_monitoring_role!=""}[5m])) * 100', "legendFormat": "CPU", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "percent", "color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 60},{"color": "red", "value": 80}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 3, "w": 6, "x": 12, "y": 0}, "type": "stat", "title": "内存总量",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'sum(container_memory_usage_bytes{container_label_monitoring_role!=""})', "legendFormat": "内存", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "bytes", "color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 1073741824},{"color": "red", "value": 4294967296}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 3, "w": 6, "x": 18, "y": 0}, "type": "stat", "title": "重启次数",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": "sum(rate(container_last_seen{container_label_monitoring_role!=\"\"}[15m]))", "legendFormat": "重启", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 5},{"color": "red", "value": 10}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 8, "w": 12, "x": 0, "y": 3},
        "type": "timeseries", "title": "容器 CPU 趋势",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'sum by(name) (rate(container_cpu_usage_seconds_total{container_label_monitoring_role!=""}[5m])) * 100', "legendFormat": "{{ name }}", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "percent", "min": 0, "custom": {"lineInterpolation": "smooth", "showPoints": "never"}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}}})
    panels.append({"id": next_id(), "gridPos": {"h": 8, "w": 12, "x": 12, "y": 3},
        "type": "timeseries", "title": "容器内存趋势",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'container_memory_usage_bytes{container_label_monitoring_role!=""}', "legendFormat": "{{ name }}", "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": "bytes", "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}}})
    panels.append({"id": next_id(), "gridPos": {"h": 7, "w": 12, "x": 0, "y": 11},
        "type": "timeseries", "title": "容器网络 I/O",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'rate(container_network_receive_bytes_total{container_label_monitoring_role!=""}[5m])', "legendFormat": "接收 - {{ name }}", "refId": "A"}, {"expr": 'rate(container_network_transmit_bytes_total{container_label_monitoring_role!=""}[5m])', "legendFormat": "发送 - {{ name }}", "refId": "B"}],
        "fieldConfig": {"defaults": {"unit": "Bps", "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}}})
    panels.append({"id": next_id(), "gridPos": {"h": 7, "w": 12, "x": 12, "y": 11},
        "type": "timeseries", "title": "容器块 I/O",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'rate(container_fs_reads_bytes_total{container_label_monitoring_role!=""}[5m])', "legendFormat": "读取 - {{ name }}", "refId": "A"}, {"expr": 'rate(container_fs_writes_bytes_total{container_label_monitoring_role!=""}[5m])', "legendFormat": "写入 - {{ name }}", "refId": "B"}],
        "fieldConfig": {"defaults": {"unit": "Bps", "custom": {"lineInterpolation": "smooth", "showPoints": "never", "fillOpacity": 10}}, "overrides": []},
        "options": {"legend": {"calcs": ["mean","max"], "displayMode": "table", "placement": "bottom"}, "tooltip": {"mode": "multi"}}})

    return {"__inputs": [{"name": "DS_PROMETHEUS", "label": "Prometheus", "pluginId": "prometheus", "pluginName": "Prometheus", "type": "datasource"}],
        "__requires": [{"type": "grafana", "id": "grafana", "name": "Grafana", "version": "11.1.0"}, {"type": "datasource", "id": "prometheus", "name": "Prometheus", "version": "2.0.0"}],
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
        "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1, "id": None, "links": [], "liveNow": False,
        "panels": panels, "refresh": "30s", "schemaVersion": 39, "style": "dark",
        "tags": ["monitoring", "container", "cadvisor"],
        "templating": {"list": [{"current": {"selected": True, "text": "Prometheus", "value": "${DS_PROMETHEUS}"}, "hide": 0, "includeAll": False, "multi": False, "name": "ds_prometheus", "options": [], "query": "prometheus", "queryValue": "", "refresh": 1, "regex": "", "skipUrlSync": False, "type": "datasource"}]},
        "time": {"from": "now-6h", "to": "now"}, "timepicker": {"refresh_intervals": ["5s","10s","30s","1m","5m","15m","30m","1h","2h","1d"]},
        "timezone": "Asia/Shanghai", "title": "容器概览 - Container Overview", "uid": "container-overview", "version": 1, "weekStart": ""}


def build_alert_overview():
    panels = []
    pid = [1]
    def next_id():
        v = pid[0]; pid[0] += 1; return v

    panels.append({"id": next_id(), "gridPos": {"h": 4, "w": 8, "x": 0, "y": 0}, "type": "stat", "title": "活跃告警数",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'count(ALERTS{alertstate="firing"})', "legendFormat": "活跃告警", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 3},{"color": "red", "value": 10}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 4, "w": 8, "x": 8, "y": 0}, "type": "stat", "title": "严重告警",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'count(ALERTS{alertstate="firing",severity="critical"})', "legendFormat": "严重", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 1},{"color": "red", "value": 3}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 4, "w": 8, "x": 16, "y": 0}, "type": "stat", "title": "待处理告警",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'count(ALERTS{alertstate="pending"})', "legendFormat": "待处理", "refId": "A"}],
        "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "thresholds": {"steps": [{"color": "green", "value": None},{"color": "orange", "value": 5},{"color": "red", "value": 20}]}}},
        "options": {"colorMode": "background", "graphMode": "sparkline", "reduceOptions": {"calcs": ["lastNotNull"]}}})
    panels.append({"id": next_id(), "gridPos": {"h": 10, "w": 24, "x": 0, "y": 4},
        "type": "table", "title": "当前活跃告警",
        "datasource": {"type": "prometheus", "uid": "${ds_prometheus}"},
        "targets": [{"expr": 'ALERTS{alertstate="firing"}', "legendFormat": "", "refId": "A", "instant": True}],
        "fieldConfig": {"defaults": {"custom": {"align": "left"}}, "overrides": [
            {"matcher": {"id": "byName", "options": "alertname"}, "properties": [{"id": "custom.width", "value": 200}, {"id": "displayName", "value": "告警名称"}]},
            {"matcher": {"id": "byName", "options": "severity"}, "properties": [{"id": "custom.width", "value": 80}, {"id": "displayName", "value": "级别"}]},
            {"matcher": {"id": "byName", "options": "instance"}, "properties": [{"id": "custom.width", "value": 200}, {"id": "displayName", "value": "实例"}]},
            {"matcher": {"id": "byName", "options": "job"}, "properties": [{"id": "custom.width", "value": 120}, {"id": "displayName", "value": "任务"}]},
            {"matcher": {"id": "byName", "options": "Value"}, "properties": [{"id": "custom.width", "value": 100}, {"id": "displayName", "value": "当前值"}]}]},
        "options": {"footer": {"show": False}, "sortBy": [{"displayName": "级别", "desc": True}]}})

    return {"__inputs": [{"name": "DS_PROMETHEUS", "label": "Prometheus", "pluginId": "prometheus", "pluginName": "Prometheus", "type": "datasource"}],
        "__requires": [{"type": "grafana", "id": "grafana", "name": "Grafana", "version": "11.1.0"}, {"type": "datasource", "id": "prometheus", "name": "Prometheus", "version": "2.0.0"}],
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
        "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1, "id": None, "links": [], "liveNow": False,
        "panels": panels, "refresh": "30s", "schemaVersion": 39, "style": "dark",
        "tags": ["monitoring", "alert", "alertmanager"],
        "templating": {"list": [{"current": {"selected": True, "text": "Prometheus", "value": "${DS_PROMETHEUS}"}, "hide": 0, "includeAll": False, "multi": False, "name": "ds_prometheus", "options": [], "query": "prometheus", "queryValue": "", "refresh": 1, "regex": "", "skipUrlSync": False, "type": "datasource"}]},
        "time": {"from": "now-6h", "to": "now"}, "timepicker": {"refresh_intervals": ["5s","10s","30s","1m","5m","15m","30m","1h","2h","1d"]},
        "timezone": "Asia/Shanghai", "title": "告警总览 - Alert Overview", "uid": "alert-overview", "version": 1, "weekStart": ""}


if __name__ == "__main__":
    os.makedirs("grafana/dashboards", exist_ok=True)
    for name, builder in [("host_overview.json", build_host_overview), ("container_overview.json", build_container_overview), ("alert_overview.json", build_alert_overview)]:
        with open(f"grafana/dashboards/{name}", "w", encoding="utf-8") as f:
            json.dump(builder(), f, indent=2, ensure_ascii=False)
        print(f"Created grafana/dashboards/{name}")
