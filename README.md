# 基于 Prometheus 的全栈监控告警平台

一个 Docker Compose 编排的全栈监控解决方案，集成了指标采集、多维告警、可视化分析、自动化故障自愈和压力测试能力。

---

## 架构概览

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Nginx 反向代理 (80)                           │
└────┬──────────────────────┬─────────────────────┬───────────────────┘
     │                      │                     │
┌────▼─────┐          ┌─────▼──────┐         ┌────▼──────┐
│  Grafana │          │ Prometheus │         │Alertmanager│
│  (3000)  │◄────────►│   (9090)   │◄───────►│  (9093)   │
└──────────┘          └─────┬──────┘         └────┬──────┘
                            │                    │
              ┌─────────────┼─────────────┐      │
         ┌────▼───┐   ┌────▼───┐   ┌─────▼───┐   │
         │Node    │   │cAdvisor│   │Exporter │   │
         │Exporter│   │        │   │(MySQL/  │   │
         │(9100)  │   │(8080)  │   │ Redis)  │   │
         └────────┘   └────────┘   └────┬────┘   │
                                        │        │
                              ┌─────────┴────┐    │
                              ▼              ▼    │
                        ┌──────────┐  ┌──────────┐│
                        │  MySQL   │  │  Redis   ││
                        │  :3306   │  │  :6379   ││
                        └──────────┘  └──────────┘│
                                                 │
          ┌──────────────────────────────────────┘
          ▼
   ┌──────────────┐      ┌──────────────┐
   │  飞书机器人    │      │  Auto-Heal   │
   │  (通知推送)   │      │  Webhook     │
   └──────────────┘      └──────┬───────┘
                                │
                         ┌──────▼───────┐
                         │  自愈引擎     │
                         │ (磁盘清理、   │
                         │  服务重启等)  │
                         └──────────────┘
```

## 技术栈

| 组件 | 作用 | 版本 |
|------|------|------|
| **Prometheus** | 指标采集与告警评估 | v2.53.0 |
| **Alertmanager** | 告警路由与通知分发 | v0.27.0 |
| **Grafana** | 可视化监控面板 | v11.1.0 |
| **Node Exporter** | 主机级别指标采集 (CPU/内存/磁盘/网络) | v1.8.2 |
| **cAdvisor** | 容器级别指标采集 | v0.49.1 |
| **Nginx** | 反向代理与统一入口 | 1.27-alpine |
| **MySQL** | 内部数据库服务 | 8.0.36 |
| **MySQL Exporter** | MySQL 数据库指标采集 | v0.19.0 |
| **Redis** | 内部缓存服务 | 7.2.4-alpine |
| **Redis Exporter** | Redis 缓存指标采集 | v1.60.0 |
| **Python** | 自愈脚本与 Webhook 中间件 | 3.12 |
| **JMeter** | 压力测试与阈值验证 | 5.6.3 |
| **飞书机器人** | 实时告警推送 | — |

---

## 快速开始

### 前置条件

- Linux / macOS / Windows (WSL2)
- Docker Engine >= 24.0
- Docker Compose >= 2.20
- 飞书机器人 Webhook URL（可选，用于告警通知）

### 1. 克隆项目

```bash
git clone https://github.com/foored-hash/repository.git
cd repository
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，配置关键参数：

```bash
cp .env.example .env

# 飞书 Webhook (可选，用于告警通知)
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/your-webhook-id

# Grafana 管理员密码
GRAFANA_PASSWORD=your-strong-password

# MySQL 密码 (内部容器，无需修改主机地址)
MYSQL_ROOT_PASSWORD=your-mysql-root-password
MYSQL_PASSWORD=your-mysql-exporter-password

# Redis 密码
REDIS_PASSWORD=your-redis-password
```

> **重要**：MySQL Exporter v0.15.0 起不再支持 `DATA_SOURCE_NAME` 环境变量，改为通过 `mysql-exporter/.my.cnf` 配置文件认证（该文件已加入 `.gitignore`，不会上传）。请编辑该文件，将 `user` / `password` 与 `.env` 中的 `MYSQL_USER` / `MYSQL_PASSWORD` 保持一致：
>
> ```ini
> [client]
> host=mysql
> port=3306
> user=exporter
> password=your-mysql-exporter-password
> ```
>
> 首次启动后需手动为 exporter 用户补充全局监控权限（否则部分指标无法采集）：
>
> ```bash
> docker exec -it mysql mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" \
>   -e "GRANT PROCESS, REPLICATION CLIENT, SELECT ON *.* TO 'exporter'@'%'; FLUSH PRIVILEGES;"
> ```

### 3. 启动所有服务

```bash
# 启动全部服务 (核心监控 + MySQL + Redis + Exporter + 自愈)
docker compose up -d

# 查看启动状态
docker compose ps
```

### 4. 访问服务

| 服务 | 地址 | 说明 |
|------|------|------|
| Grafana | http://localhost:3000 | 可视化面板（默认用户: admin） |
| Prometheus | http://localhost:9090 | 指标查询与告警管理 |
| Alertmanager | http://localhost:9093 | 告警路由与抑制 |
| Nginx 统一入口 | http://localhost:80 | 反向代理所有服务 |
| Node Exporter | http://localhost:9100 | 主机指标 |
| cAdvisor | http://localhost:8080 | 容器指标 |
| MySQL Exporter | http://localhost:9104 | MySQL 指标 |
| Redis Exporter | http://localhost:9121 | Redis 指标 |
| 自愈 Webhook | http://localhost:5000 | 告警自愈回调 |

---

## 项目结构

```
├── docker-compose.yml          # Docker Compose 编排 (核心)
├── .env.example                # 环境变量示例
├── prometheus/
│   ├── prometheus.yml          # Prometheus 采集配置
│   └── alert.rules.yml         # 多维告警规则 (主机/容器/服务/数据库)
├── alertmanager/
│   ├── Dockerfile              # 自定义 Alertmanager 镜像
│   ├── alertmanager.yml.template  # 告警路由模板 (启动时替换变量)
│   └── entrypoint.sh           # 启动脚本 (环境变量替换)
├── grafana/
│   ├── datasources/
│   │   └── datasources.yml     # 自动配置数据源
│   └── dashboards/
│       ├── dashboard.yml       # 仪表盘提供商配置
│       ├── host_overview.json  # 主机概览面板
│       ├── container_overview.json  # 容器概览面板
│       └── alert_overview.json      # 告警总览面板
├── nginx/
│   └── nginx.conf              # 反向代理 / URL 路由 / 安全限制
├── scripts/
│   ├── Dockerfile              # 自愈服务容器化
│   ├── auto_heal.py            # 自愈引擎 (Python)
│   ├── webhook_server.py       # Webhook 接收器 + 飞书消息中间件
│   ├── requirements.txt        # Python 依赖
│   └── generate_dashboards.py  # 仪表盘生成脚本
├── mysql-exporter/
│   └── .my.cnf                 # Exporter 认证配置 (v0.15.0+ 必需, 已 gitignore)
├── jmeter/
│   └── stress-test.jmx         # JMeter 压测计划
└── README.md                   # 本文档
```

---

## 多维告警

### 告警规则分类

平台预置了 **17 条告警规则**，覆盖五个维度：

#### 主机层面
| 告警名称 | 触发条件 | 严重级别 | 自愈支持 |
|---------|---------|---------|---------|
| HostHighCpuUsage | CPU 使用率 > 80% 持续 5 分钟 | critical | 是 |
| HostHighMemoryUsage | 内存使用率 > 85% 持续 5 分钟 | warning | 是 |
| HostDiskSpaceLow | 磁盘剩余空间 < 15% 持续 3 分钟 | critical | 是 |
| HostDiskIOHigh | 磁盘 IO 等待时间过高 | warning | 否 |
| HostLoadAverageHigh | 15 分钟负载 > CPU 核心数 × 80% | warning | 否 |
| HostNetworkReceiveErrors | 网络接收错误率 > 0.01 | warning | 否 |

#### 容器层面
| 告警名称 | 触发条件 | 严重级别 | 自愈支持 |
|---------|---------|---------|---------|
| ContainerHighCpuUsage | 容器 CPU > 80% | critical | 是 |
| ContainerHighMemoryUsage | 容器内存 > 85% | warning | 是 |
| ContainerRestartFrequent | 容器 15 分钟内重启 > 3 次 | critical | 是 |

#### Prometheus 自身
| 告警名称 | 触发条件 | 严重级别 |
|---------|---------|---------|
| PrometheusTargetMissing | 采集目标不可达 | critical |
| PrometheusJobFlapping | 采集状态频繁切换 | warning |
| PrometheusNotificationQueueFull | 通知发送失败 | warning |

#### 服务层面
| 告警名称 | 触发条件 | 严重级别 |
|---------|---------|---------|
| ServiceDown | 核心采集服务不可用 | critical |

#### 数据库层面
| 告警名称 | 触发条件 | 严重级别 |
|---------|---------|---------|
| MySQLDown | MySQL 实例不可用 | critical |
| MySQLTooManyConnections | MySQL 连接数 > 80% | warning |
| RedisDown | Redis 实例不可用 | critical |
| RedisMemoryHigh | Redis 内存 > 80% | warning |

### 告警通知 — 飞书机器人

所有告警通过 **Alertmanager Webhook** 发送至 `webhook_server.py`，该服务会将 Prometheus 告警转换为**飞书消息卡片**格式：

- **严重告警 (critical)**：红色模版，立即通知，每 1 小时重复推送
- **警告告警 (warning)**：黄色模版，每 4 小时重复推送
- **信息告警 (info)**：蓝色模版，每 8 小时重复推送
- **告警恢复**：自动推送恢复通知

飞书卡片包含：告警名称、级别、实例、触发时间、当前值、处理建议。

### 告警抑制

配置了层级抑制规则，避免告警风暴：

- critical 告警触发时，自动抑制相同 `alertname` 和 `job` 的 warning/info 告警

---

## 可视化分析

### 预置 Grafana 面板

平台通过 Provisioning 机制自动加载三个预置面板：

#### 1. 主机概览 — `host-overview`
- CPU / 内存 / 磁盘 / 负载四维状态卡片
- CPU 使用率趋势（时序图）
- 内存使用率趋势
- 磁盘使用率趋势
- 网络流量（接收/发送）
- 磁盘 I/O（读取/写入）
- 运行进程数、上下文切换（仪表盘）
- TCP 连接数、系统运行时间

#### 2. 容器概览 — `container-overview`
- 运行中容器数 / CPU / 内存 / 重启次数的状态卡片
- 容器 CPU 趋势（按容器名分组）
- 容器内存趋势
- 容器网络 I/O
- 容器块 I/O

#### 3. 告警总览 — `alert-overview`
- 活跃告警数、严重告警数、待处理告警数
- 当前活跃告警列表（可排序表格）

---

## 故障自愈

### 自愈引擎架构

```
Alertmanager → POST /alert → webhook_server.py
                                    │
                          ┌─────────┴──────────┐
                          ▼                     ▼
                    auto_heal.py          飞书机器人通知
                          │
              ┌───────────┼───────────┐
              ▼           ▼           ▼
         磁盘清理     重启容器     释放内存
```

### 自愈能力

| 告警类型 | 自愈操作 | 成功条件 |
|---------|---------|---------|
| 磁盘空间不足 | 1. Docker 系统清理 (prune) → 2. Journal 日志清理 (保留 3 天) → 3. 临时文件清理 (>7天) | 至少一项操作成功 |
| CPU 过高 | 查找并重启频繁重启的异常容器 | 发现并处理异常容器 |
| 内存过高 | 重启内存占用高的容器 | 至少重启一个容器 |
| 服务不可用 | 重启对应 Docker 容器 | 命令成功 |
| 容器频繁重启 | 1. 收集最近 50 行日志 → 2. 重启容器 | 重启成功 |

### 安全机制

- **次数限制**：每条告警最多自愈 3 次
- **冷却时间**：同一告警 5 分钟内不重复执行
- **历史记录**：所有操作记录在 `/var/log/auto-heal-history.json`
- **飞书通知**：自愈操作结果通过飞书卡片通知

### API 接口

自愈 Webhook 服务暴露以下端点：

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 + 自愈统计 |
| `/alert` | POST | Alertmanager Webhook 接收 |
| `/history` | GET | 查看自愈历史 |
| `/stats` | GET | 查看自愈统计 |

---

## 压测验证

### JMeter 压测计划

[`jmeter/stress-test.jmx`](jmeter/stress-test.jmx) 包含完整的压测计划，设计了三类测试场景：

#### 线程组 1: 主压测 — 高并发请求 (CPU/内存压力)
- **线程数**: 100 (可通过 `-Jthreads=N` 调整)
- **Ramp-Up**: 30 秒
- **持续时间**: 300 秒 (5 分钟)
- **场景分布**:
  - 60% Grafana 仪表盘浏览 (首页 / API / PromQL 查询)
  - 40% 模拟业务 API 压力 (REST API / 大文件 / 慢查询)

#### 线程组 2: 流量突增 — 告警阈值验证
- **延迟启动**: 60 秒后开始
- **线程数**: 200 (突增)
- **Ramp-Up**: 5 秒 (瞬时突增)
- **持续时间**: 120 秒
- **目的**: 验证告警阈值准确性和系统稳定性

#### 采样线程: 压测期间系统监控
- 每 10 秒采集一次 Prometheus 指标
- 采样指标：CPU、内存、磁盘、活跃告警数
- 用于验证监控体系在流量突增场景下的响应准确性

### 运行压测

```bash
# 使用 GUI 模式编辑/查看
jmeter -t jmeter/stress-test.jmx

# 命令行无头模式运行
jmeter -n -t jmeter/stress-test.jmx \
  -Jhost=monitor.local \
  -Jport=80 \
  -Jthreads=100 \
  -Jduration=300 \
  -Jspike_threads=200 \
  -l results.jtl \
  -e -o report/

# 参数说明:
#   -Jhost:        目标主机 (默认 monitor.local)
#   -Jport:        目标端口 (默认 80)
#   -Jthreads:     并发线程数 (默认 100)
#   -Jduration:    测试持续时间 (默认 300 秒)
#   -Jspike_threads: 突增线程数 (默认 200)
```

---

## 快速参考

### 常用命令

```bash
# 启动所有服务
docker compose up -d

# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f prometheus grafana alertmanager

# 重启指定服务
docker compose restart prometheus

# 停止所有服务
docker compose down

# 停止并清理数据卷
docker compose down -v

# 热加载 Prometheus 配置
curl -X POST http://localhost:9090/-/reload

# 热加载 Alertmanager 配置
curl -X POST http://localhost:9093/-/reload
```

### PromQL 常用查询

```promql
# 节点 CPU 使用率
100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)

# 节点内存使用率
(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100

# 节点磁盘剩余百分比
node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} * 100

# 容器 CPU 使用率
sum by(name) (rate(container_cpu_usage_seconds_total{container_label_monitoring_role!=""}[5m])) * 100

# MySQL 连接数使用率
max by(instance) (mysql_global_status_threads_connected) / mysql_global_variables_max_connections * 100

# Redis 内存使用率
redis_memory_used_bytes / redis_memory_max_bytes * 100

# 当前活跃告警数
count(ALERTS{alertstate="firing"})

# 指标采集健康度
up
```

### 健康检查

```bash
# 检查 Nginx
curl http://localhost/health

# 检查 Prometheus
curl http://localhost:9090/-/healthy

# 检查 Alertmanager
curl http://localhost:9093/-/ready

# 检查自愈服务
curl http://localhost:5000/health

# 查看自愈统计
curl http://localhost:5000/stats
```

---

## 配置说明

### 修改告警规则

编辑 [`prometheus/alert.rules.yml`](prometheus/alert.rules.yml) 后执行:

```bash
# 热加载 Prometheus 配置
curl -X POST http://localhost:9090/-/reload
```

### 修改告警通知路由

编辑 [`alertmanager/alertmanager.yml.template`](alertmanager/alertmanager.yml.template) 后执行:

```bash
# 重建 Alertmanager 容器 (模板文件在启动时处理)
docker compose restart alertmanager
```

### 添加自定义面板

在 [`grafana/dashboards/`](grafana/dashboards/) 目录下放置 JSON 格式面板文件，Grafana 会自动加载。

### 修改环境变量

编辑 `.env` 文件后执行:

```bash
# 重建受影响的服务
docker compose up -d --force-recreate
```

---

## 故障排除

### Prometheus 无法采集目标

```bash
# 检查目标状态
curl http://localhost:9090/api/v1/targets

# 查看采集日志
docker compose logs prometheus

# 检查容器间网络连通性
docker compose exec prometheus wget -q -O- http://node-exporter:9100/metrics
```

### 告警未触发

```bash
# 检查告警规则解析
curl http://localhost:9090/api/v1/rules

# 手动评估
curl "http://localhost:9090/api/v1/query?query=up==0"
```

### MySQL Exporter 连接失败

```bash
# 检查 MySQL 容器状态
docker compose logs mysql

# 检查 MySQL Exporter 日志
docker compose logs mysql-exporter

# 测试 MySQL 连接
docker compose exec mysql mysql -u exporter -p"$MYSQL_PASSWORD" -e "SELECT 1"
```

### 自愈脚本不生效

```bash
# 检查自愈服务日志
docker compose logs auto-heal

# 检查 Docker Socket 权限
ls -l /var/run/docker.sock

# 手动测试自愈 API
curl http://localhost:5000/health
curl http://localhost:5000/stats
```

### 飞书通知未收到

```bash
# 验证 Webhook URL
curl -X POST -H "Content-Type: application/json" \
  -d '{"msg_type":"text","content":{"text":"测试消息"}}' \
  $FEISHU_WEBHOOK_URL

# 检查 Alertmanager 日志
docker compose logs alertmanager

# 检查 auto-heal 日志
docker compose logs auto-heal
```

---

## License

MIT