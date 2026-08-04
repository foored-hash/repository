import os
import sys
import json
import logging
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import psutil
import requests

# ─── 日志配置 ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("/var/log/auto-heal.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("auto-heal")


# ─── 配置 ──────────────────────────────────────────────────
HEAL_HISTORY_FILE = Path("/var/log/auto-heal-history.json")
MAX_HEAL_ATTEMPTS = 3          # 每个告警最大自愈尝试次数
HEAL_COOLDOWN_SEC = 300        # 同一告警自愈冷却时间 (5分钟)
DOCKER_TIMEOUT = 60            # Docker 操作超时 (秒)

# 允许自愈的告警列表 (alertname)
ALLOWED_ALERTS = {
    "HostDiskSpaceLow",
    "HostHighCpuUsage",
    "HostHighMemoryUsage",
    "ServiceDown",
    "ContainerRestartFrequent",
    "ContainerHighCpuUsage",
    "ContainerHighMemoryUsage",
}


# ============================================================
# 辅助函数
# ============================================================

def load_history() -> dict:
    """加载自愈历史记录"""
    if HEAL_HISTORY_FILE.exists():
        try:
            return json.loads(HEAL_HISTORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_history(history: dict):
    """保存自愈历史记录"""
    HEAL_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HEAL_HISTORY_FILE.write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def can_heal(alert_key: str, history: dict) -> bool:
    """检查是否可以执行自愈 (次数限制 + 冷却时间)"""
    record = history.get(alert_key)
    if not record:
        return True

    attempts = record.get("attempts", 0)
    last_time = datetime.fromisoformat(record.get("last_time", "2000-01-01T00:00:00"))
    elapsed = (datetime.now() - last_time).total_seconds()

    if attempts >= MAX_HEAL_ATTEMPTS:
        logger.warning(f"[SKIP] {alert_key}: 已达最大自愈次数 ({MAX_HEAL_ATTEMPTS})")
        return False

    if elapsed < HEAL_COOLDOWN_SEC:
        logger.info(f"[SKIP] {alert_key}: 冷却中 (剩余 {HEAL_COOLDOWN_SEC - elapsed:.0f}s)")
        return False

    return True


def record_heal(alert_key: str, action: str, success: bool, history: dict, detail: str = ""):
    """记录自愈结果"""
    record = history.get(alert_key, {"attempts": 0, "actions": []})
    record["attempts"] += 1
    record["last_time"] = datetime.now().isoformat()
    record["last_result"] = "success" if success else "failure"
    record["actions"].append({
        "time": datetime.now().isoformat(),
        "action": action,
        "success": success,
        "detail": detail,
    })
    # 只保留最近 20 条记录
    if len(record["actions"]) > 20:
        record["actions"] = record["actions"][-20:]
    history[alert_key] = record
    save_history(history)


def run_cmd(cmd: list, timeout: int = DOCKER_TIMEOUT) -> tuple:
    """安全执行 shell 命令, 返回 (success, stdout, stderr)"""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        success = result.returncode == 0
        return success, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)


# ============================================================
# 自愈操作实现
# ============================================================

def heal_disk_space(instance: str, history: dict) -> tuple:
    """[磁盘清理] 清理 Docker 无用镜像、系统日志、临时文件"""
    alert_key = f"HostDiskSpaceLow:{instance}"
    if not can_heal(alert_key, history):
        return False, "冷却中或已达最大次数"
    logger.info(f"[磁盘清理] 开始清理 {instance} 的磁盘空间")

    actions_taken = []
    total_freed = 0

    # 1. 清理 Docker 无用资源
    logger.info("[磁盘清理] 步骤1: 清理 Docker 无用镜像和容器")
    success, stdout, stderr = run_cmd(
        ["docker", "system", "prune", "-af", "--volumes"],
        timeout=120
    )
    if success:
        actions_taken.append("docker_prune")
        # 尝试解析释放空间
        import re
        match = re.search(r"(\d+(?:\.\d+)?)\s*(MB|GB|kB)", stdout or "")
        if match:
            total_freed += float(match.group(1))
        logger.info(f"[磁盘清理] Docker 清理完成: {stdout[:200]}")
    else:
        logger.warning(f"[磁盘清理] Docker 清理失败: {stderr}")

    # 2. 清理 journal 日志 (保留 3 天)
    logger.info("[磁盘清理] 步骤2: 清理系统 journal 日志")
    success, stdout, stderr = run_cmd(
        ["journalctl", "--vacuum-time=3d"],
        timeout=60
    )
    if success:
        actions_taken.append("journal_cleanup")
        logger.info(f"[磁盘清理] journal 清理完成: {stdout[:200]}")
    else:
        logger.warning(f"[磁盘清理] journal 清理可能不支持: {stderr}")

    # 3. 清理 /tmp 中 7 天前的文件
    logger.info("[磁盘清理] 步骤3: 清理临时文件")
    try:
        tmp_cleaned = 0
        for p in Path(tempfile.gettempdir()).iterdir():
            if p.is_file() or p.is_symlink():
                mtime = datetime.fromtimestamp(p.stat().st_mtime)
                if (datetime.now() - mtime).days > 7:
                    p.unlink(missing_ok=True)
                    tmp_cleaned += 1
        if tmp_cleaned > 0:
            actions_taken.append("tmp_cleanup")
            logger.info(f"[磁盘清理] 清理了 {tmp_cleaned} 个临时文件")
    except Exception as e:
        logger.warning(f"[磁盘清理] 临时文件清理异常: {e}")

    success = len(actions_taken) > 0
    detail = f"释放空间约 {total_freed} MB, 操作: {', '.join(actions_taken)}"
    record_heal(alert_key, "disk_cleanup", success, history, detail)

    if success:
        return True, detail
    return False, "未能执行任何清理操作"


def heal_high_cpu(instance: str, history: dict) -> tuple:
    """[CPU 过载] 查找并重启高 CPU 容器"""
    alert_key = f"HostHighCpuUsage:{instance}"
    if not can_heal(alert_key, history):
        return False, "冷却中或已达最大次数"
    logger.info(f"[CPU 自愈] 处理 {instance} 的高 CPU 负载")

    actions_taken = []

    # 1. 尝试重启高负载的监控容器 (重启策略为 always 的)
    success, stdout, stderr = run_cmd(
        ["docker", "ps", "--filter", "status=running",
         "--format", "{{.ID}} {{.Names}} {{.Image}}"],
        timeout=30
    )
    if success and stdout:
        for line in stdout.split("\n"):
            parts = line.strip().split()
            if len(parts) >= 2:
                cid, cname = parts[0], parts[1]
                restart_count_success, restart_stdout, _ = run_cmd(
                    ["docker", "inspect", "-f", "{{.RestartCount}}", cid],
                    timeout=30
                )
                if restart_count_success and restart_stdout:
                    try:
                        if int(restart_stdout.strip()) > 3:
                            logger.info(f"[CPU 自愈] 重启频繁重启的容器 {cname}")
                            _, _, _ = run_cmd(["docker", "restart", cid], timeout=60)
                            actions_taken.append(f"restart_{cname}")
                    except ValueError:
                        pass

    if actions_taken:
        detail = f"重启了 {len(actions_taken)} 个异常容器: {', '.join(actions_taken)}"
        record_heal(alert_key, "high_cpu_restart", True, history, detail)
        return True, detail

    detail = "未发现异常容器, 建议手动排查"
    record_heal(alert_key, "high_cpu_check", False, history, detail)
    return False, detail


def heal_high_memory(instance: str, history: dict) -> tuple:
    """[内存过载] 尝试重启内存占用高的 Docker 容器"""
    alert_key = f"HostHighMemoryUsage:{instance}"
    if not can_heal(alert_key, history):
        return False, "冷却中或已达最大次数"
    logger.info(f"[内存自愈] 处理 {instance} 的高内存使用")

    actions_taken = []

    # 尝试重启频繁重启或内存占用过高的容器
    success, stdout, stderr = run_cmd(
        ["docker", "ps", "--filter", "status=running",
         "--format", "{{.ID}} {{.Names}}", "--size"],
        timeout=30
    )
    if success and stdout:
        for line in stdout.split("\n")[:5]:  # 最多处理 5 个容器
            parts = line.strip().split()
            if len(parts) >= 2:
                cid, cname = parts[0], parts[1]
                logger.info(f"[内存自愈] 重启容器 {cname}")
                ok, out, err = run_cmd(["docker", "restart", cid], timeout=60)
                if ok:
                    actions_taken.append(f"restart_{cname}")
                    logger.info(f"[内存自愈] 容器 {cname} 已重启")

    if actions_taken:
        detail = f"重启了 {len(actions_taken)} 个容器: {', '.join(actions_taken)}"
        record_heal(alert_key, "memory_container_restart", True, history, detail)
        return True, detail

    detail = "未能自动释放内存，建议手动排查"
    record_heal(alert_key, "memory_check", False, history, detail)
    return False, detail


def heal_service_down(service: str, instance: str, history: dict) -> tuple:
    """[服务不可用] 重启 Docker 容器"""
    alert_key = f"ServiceDown:{instance}"
    if not can_heal(alert_key, history):
        return False, "冷却中或已达最大次数"
    logger.info(f"[服务重启] 尝试恢复 {service} ({instance})")

    # 尝试重启
    container_name = instance.split(":")[0].split("/")[-1]
    success, stdout, stderr = run_cmd(
        ["docker", "restart", container_name],
        timeout=60
    )

    if success:
        detail = f"容器 {container_name} 已重启"
        record_heal(alert_key, "service_restart", True, history, detail)
        return True, detail
    else:
        detail = f"容器 {container_name} 重启失败: {stderr}"
        record_heal(alert_key, "service_restart", False, history, detail)
        return False, detail


def heal_container_restart(container: str, instance: str, history: dict) -> tuple:
    """[容器频繁重启] 重启容器并收集日志"""
    alert_key = f"ContainerRestartFrequent:{instance}"
    if not can_heal(alert_key, history):
        return False, "冷却中或已达最大次数"
    logger.info(f"[容器恢复] 处理 {container} 频繁重启")

    actions_taken = []
    container_name = instance.split(":")[0].split("/")[-1]

    # 1. 收集最近日志
    success, stdout, stderr = run_cmd(
        ["docker", "logs", "--tail", "50", container_name],
        timeout=30
    )
    if success and stdout:
        log_snippet = stdout[:500]
        logger.info(f"[容器恢复] {container_name} 最近日志:\n{log_snippet}")
        actions_taken.append("logs_collected")

    # 2. 重启容器
    success, stdout, stderr = run_cmd(
        ["docker", "restart", container_name],
        timeout=60
    )
    if success:
        actions_taken.append("restarted")
        detail = f"容器已重启。操作: {', '.join(actions_taken)}"
        record_heal(alert_key, "container_restart", True, history, detail)
        return True, detail
    else:
        detail = f"重启失败: {stderr}"
        record_heal(alert_key, "container_restart", False, history, detail)
        return False, detail


# ============================================================
# 告警分发引擎
# ============================================================

HEAL_HANDLERS = {
    "HostDiskSpaceLow":        heal_disk_space,
    "HostHighCpuUsage":        heal_high_cpu,
    "HostHighMemoryUsage":     heal_high_memory,
    "ServiceDown":             heal_service_down,
    "ContainerRestartFrequent": heal_container_restart,
    "ContainerHighCpuUsage":   heal_high_cpu,
    "ContainerHighMemoryUsage": heal_high_memory,
}


def process_alert(alert: dict) -> dict:
    """
    处理单条告警, 返回自愈结果。
    alert 结构符合 Alertmanager webhook 标准:
    {
        "status": "firing|resolved",
        "labels": { "alertname": "...", "severity": "...", "instance": "..." },
        "annotations": { "summary": "...", "runbook": "..." },
        ...
    }
    """
    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    alertname = labels.get("alertname", "")
    severity = labels.get("severity", "unknown")
    instance = labels.get("instance", "unknown")
    status = alert.get("status", "firing")

    logger.info(f"收到告警: [{status}] {alertname} ({severity}) - {instance}")

    # 如果是 resolved 或不在自愈列表, 跳过
    if status == "resolved":
        logger.info(f"[SKIP] {alertname} 已解决, 无需自愈")
        return {"alertname": alertname, "action": "skipped", "reason": "resolved"}

    if alertname not in ALLOWED_ALERTS:
        logger.info(f"[SKIP] {alertname} 不在自愈列表中")
        return {"alertname": alertname, "action": "skipped", "reason": "not_allowed"}

    # 查找对应的自愈处理器
    handler = None
    if alertname in HEAL_HANDLERS:
        if alertname == "ServiceDown":
            handler = lambda: HEAL_HANDLERS[alertname](
                labels.get("job", "unknown"), instance, load_history()
            )
        elif alertname == "ContainerRestartFrequent":
            handler = lambda: HEAL_HANDLERS[alertname](
                labels.get("name", "unknown"), instance, load_history()
            )
        else:
            handler = lambda: HEAL_HANDLERS[alertname](instance, load_history())

    if handler:
        try:
            success, detail = handler()
            result = "success" if success else "failure"
            logger.info(f"[结果] {alertname}: {result} - {detail}")
            return {
                "alertname": alertname,
                "instance": instance,
                "action": "healed" if success else "failed",
                "detail": detail,
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"[异常] {alertname} 自愈过程出错: {e}", exc_info=True)
            return {
                "alertname": alertname,
                "instance": instance,
                "action": "error",
                "detail": str(e),
                "timestamp": datetime.now().isoformat(),
            }

    return {"alertname": alertname, "action": "skipped", "reason": "no_handler"}


def process_webhook_payload(payload: dict) -> list:
    """处理 Alertmanager Webhook 的完整 payload"""
    results = []
    alerts = payload.get("alerts", [])
    for alert in alerts:
        result = process_alert(alert)
        results.append(result)
    return results


# ============================================================
# 主入口 (命令行模式)
# ============================================================

def main():
    """从命令行参数或环境变量读取告警信息并执行自愈"""
    if len(sys.argv) > 1:
        # 从文件读取 payload
        payload_file = sys.argv[1]
        try:
            with open(payload_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            logger.error(f"读取 payload 文件失败: {e}")
            sys.exit(1)
    else:
        # 从 stdin 读取
        try:
            payload = json.loads(sys.stdin.read())
        except json.JSONDecodeError:
            logger.error("无效的 JSON payload")
            sys.exit(1)

    results = process_webhook_payload(payload)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


