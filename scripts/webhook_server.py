#!/usr/bin/env python3
"""
Webhook Server — 接收 Alertmanager 的告警通知并触发自愈引擎
同时作为飞书消息格式转换的中间件

Usage:
    python webhook_server.py
    # 或通过 Docker 运行
"""

import os
import json
import logging
from datetime import datetime

from flask import Flask, request, jsonify

from auto_heal import process_webhook_payload, load_history, HEAL_HISTORY_FILE

# ─── 配置 ──────────────────────────────────────────────────
HOST = os.getenv("HEAL_HOST", "0.0.0.0")
PORT = int(os.getenv("HEAL_WEBHOOK_PORT", "5000"))
FEISHU_WEBHOOK_URL = os.getenv(
    "FEISHU_WEBHOOK_URL",
    "https://open.feishu.cn/open-apis/bot/v2/hook/your-webhook-id"
)

# ─── 日志 ──────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("/var/log/webhook-server.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("webhook-server")

# ─── Flask App ─────────────────────────────────────────────
app = Flask(__name__)


# ============================================================
# 飞书消息格式转换
# ============================================================

def build_feishu_alert_card(alert: dict) -> dict:
    """将 Alertmanager 告警转换为飞书消息卡片格式"""
    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    status = alert.get("status", "firing")
    alertname = labels.get("alertname", "未知告警")
    severity = labels.get("severity", "unknown")
    instance = labels.get("instance", "unknown")
    summary = annotations.get("summary", alertname)
    description = annotations.get("description", "")
    runbook = annotations.get("runbook", "")
    starts_at = alert.get("startsAt", datetime.now().isoformat())

    color_map = {
        "critical": "red",
        "warning": "yellow",
        "info": "blue",
    }
    color = color_map.get(severity, "blue")

    title = f"[{'恢复' if status == 'resolved' else '告警'}] {severity.upper()}: {summary}"

    elements = [
        {"tag": "markdown", "content": f"**{description}**"},
        {"tag": "hr"},
        {
            "tag": "column_set",
            "flex_mode": "none",
            "background_style": "default",
            "columns": [
                {
                    "tag": "column",
                    "width": "weighted",
                    "weight": 1,
                    "elements": [
                        {"tag": "markdown", "content": f"**类型**\n{alertname}"},
                    ],
                },
                {
                    "tag": "column",
                    "width": "weighted",
                    "weight": 1,
                    "elements": [
                        {"tag": "markdown", "content": f"**级别**\n{severity}"},
                    ],
                },
                {
                    "tag": "column",
                    "width": "weighted",
                    "weight": 1,
                    "elements": [
                        {"tag": "markdown", "content": f"**实例**\n{instance}"},
                    ],
                },
                {
                    "tag": "column",
                    "width": "weighted",
                    "weight": 1,
                    "elements": [
                        {"tag": "markdown", "content": f"**时间**\n{starts_at[:19]}"},
                    ],
                },
            ],
        },
    ]

    if runbook:
        elements.append({"tag": "hr"})
        elements.append({
            "tag": "markdown",
            "content": f"📋 **处理建议**\n{runbook}"
        })

    return {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": title[:150]},
                "template": color,
            },
            "elements": elements,
        },
    }


def build_feishu_batch_payload(alerts: list) -> dict:
    """将多条告警合并为一条飞书消息 (取第一条为主)"""
    if not alerts:
        return None
    # 只取前5条, 避免消息过长
    alerts = alerts[:5]
    primary_alert = alerts[0]
    status = primary_alert.get("status", "firing")

    if len(alerts) == 1:
        return build_feishu_alert_card(primary_alert)

    # 多条告警合并
    labels = primary_alert.get("labels", {})
    severity = labels.get("severity", "unknown")
    summary = primary_alert.get("annotations", {}).get("summary", "多条告警")

    color_map = {"critical": "red", "warning": "yellow", "info": "blue"}
    color = color_map.get(severity, "blue")

    title = f"[{'恢复' if status == 'resolved' else '告警'}] {severity.upper()}: {summary} (共{len(alerts)}条)"

    element_lines = []
    for a in alerts:
        a_labels = a.get("labels", {})
        a_annotations = a.get("annotations", {})
        a_name = a_labels.get("alertname", "未知")
        a_instance = a_labels.get("instance", "unknown")
        a_severity = a_labels.get("severity", "unknown")
        a_summary = a_annotations.get("summary", a_name)
        emoji = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(a_severity, "⚪")
        element_lines.append(f"{emoji} [{a_severity}] {a_summary} ({a_instance})")

    return {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": title[:150]},
                "template": color,
            },
            "elements": [
                {"tag": "markdown", "content": "\n".join(element_lines)},
            ],
        },
    }


def send_to_feishu(payload: dict) -> bool:
    """发送消息到飞书机器人"""
    if "your-webhook-id" in FEISHU_WEBHOOK_URL:
        logger.warning("飞书 Webhook 未配置, 跳过飞书推送")
        return False

    try:
        import requests
        resp = requests.post(
            FEISHU_WEBHOOK_URL,
            json=payload,
            timeout=10,
            headers={"Content-Type": "application/json"},
        )
        result = resp.json()
        if result.get("code") == 0:
            logger.info("飞书消息发送成功")
            return True
        else:
            logger.error(f"飞书消息发送失败: {result}")
            return False
    except Exception as e:
        logger.error(f"飞书消息发送异常: {e}")
        return False


# ============================================================
# API 路由
# ============================================================

@app.route("/health", methods=["GET"])
def health():
    """健康检查端点"""
    history = load_history()
    return jsonify({
        "status": "ok",
        "healed_count": len(history),
        "heal_history_file": str(HEAL_HISTORY_FILE),
    })


@app.route("/alert", methods=["POST"])
def alert_webhook():
    """
    接收 Alertmanager Webhook 告警
    同时触发自愈引擎和飞书通知
    """
    try:
        payload = request.get_json(force=True)
    except Exception as e:
        logger.error(f"解析 payload 失败: {e}")
        return jsonify({"error": "Invalid JSON"}), 400

    logger.info(f"收到 webhook 通知, 包含 {len(payload.get('alerts', []))} 条告警")

    # 1. 触发自愈引擎
    heal_results = process_webhook_payload(payload)
    healed_count = sum(1 for r in heal_results if r.get("action") == "healed")
    if healed_count > 0:
        logger.info(f"自愈引擎成功处理 {healed_count} 条告警")

    # 2. 构建飞书消息并发送
    alerts = payload.get("alerts", [])
    feishu_payload = build_feishu_batch_payload(alerts)
    if feishu_payload:
        send_to_feishu(feishu_payload)

    return jsonify({
        "received": len(alerts),
        "healed": healed_count,
        "results": heal_results,
    })


@app.route("/history", methods=["GET"])
def heal_history():
    """查看自愈历史"""
    return jsonify(load_history())


@app.route("/stats", methods=["GET"])
def stats():
    """查看自愈统计"""
    history = load_history()
    total_attempts = sum(
        r.get("attempts", 0) for r in history.values()
    )
    total_success = sum(
        1 for r in history.values()
        if r.get("last_result") == "success"
    )
    return jsonify({
        "total_alerts": len(history),
        "total_attempts": total_attempts,
        "total_success": total_success,
        "total_failure": total_attempts - total_success,
    })


# ============================================================
# 启动
# ============================================================

if __name__ == "__main__":
    logger.info(f"启动 Webhook 服务: http://{HOST}:{PORT}")
    logger.info(f"飞书 Webhook: {'已配置' if 'your-webhook-id' not in FEISHU_WEBHOOK_URL else '未配置'}")
    app.run(host=HOST, port=PORT, debug=False)
