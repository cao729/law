# LawCloud（律智云）项目技术拆解与面试指南

> 分析口径：本文基于当前仓库代码与部署文件。标注为“已实现”的能力可在代码中找到依据；标注为“演进建议”的内容尚不能作为已上线成果陈述。仓库未提供生产 QPS、用户量、SLA 和压测报告，因此不虚构性能数字。

## 1. VibeCoding 过程（AI 辅助开发实践）

### 1.1 在本项目中的使用方式

本项目适合采用 **VibeCoding（以自然语言驱动、AI 辅助实现，再由开发者审查和验证）**，但 AI 的角色应是“高吞吐编码助手”，不能替代架构决策者和安全责任人。结合代码形态，可以把实践归纳为以下闭环：

```mermaid
flowchart LR
    A[明确业务约束和验收标准] --> B[AI 生成接口/Schema/页面骨架]
    B --> C[开发者审查领域模型与权限边界]
    C --> D[AI 补充测试与边界用例]
    D --> E[静态检查/单元测试/构建]
    E --> F{结果通过?}
    F -- 否 --> G[提供错误日志和最小复现给 AI]
    G --> C
    F -- 是 --> H[人工安全复核和提交]
```

典型场景：

| 场景 | AI 适合完成的工作 | 人工必须把关的内容 |
|---|---|---|
| CRUD 样板 | FastAPI Router、Pydantic Schema、SQLAlchemy Model、Vue API 封装 | 字段约束、数据归属、越权检查、事务边界 |
| 单元测试 | 生成正常、异常、过期 Token、重复回调等测试矩阵 | 断言是否真正约束业务，而非“200 或 400 都算成功” |
| 重构复杂函数 | 拆分支付回调、搜索双通道、文书生成解析逻辑 | 是否改变事务语义、异常是否被吞掉 |
| Bug 排查 | 根据堆栈定位异步会话、枚举转换、前后端路径问题 | 用日志、SQL 和复现步骤验证根因 |
| 部署配置 | 生成 Docker Compose、Nginx 反代、健康检查初稿 | 密钥管理、生产端口、资源限制、备份恢复 |

### 1.2 一个可复述的项目实践案例

以“登录态无感刷新”为例：先让 AI 生成 Fetch 拦截封装，再人工补上并发刷新合并。当前前端使用全局 `refreshing: Promise`，多个请求同时发现 Access Token 过期时，共享同一个刷新请求，避免 Refresh Token 轮换后其余请求继续使用旧 Token。后端则在刷新时把旧 Refresh Token 写入 Redis 黑名单并签发新 Token。

AI 很容易遗漏的点包括：刷新接口自身不能递归刷新、刷新失败应清理本地登录态、跨标签页并发仍可能竞争、`localStorage` 中的 Token 会暴露给 XSS。生产演进应考虑 **HttpOnly + Secure + SameSite Cookie**，并为 Refresh Token 增加真正随机的 `jti`。

### 1.3 效率、风险与审查清单

- 效率收益应通过“需求到合并耗时、返工次数、缺陷率、测试覆盖率”衡量，而不是主观宣称提升百分比。
- **AI 幻觉**：可能调用不存在的 SDK 方法，或把 Dify、支付宝接口字段写错；必须对照官方文档和沙箱联调。
- **安全风险**：重点检查 JWT 密钥默认值、回调验签、文件类型与大小、日志中的验证码和个人信息。
- **一致性风险**：重点检查 Redis 锁是否原子加过期、数据库是否有唯一约束、消息与数据库是否可能双写不一致。
- **测试风险**：当前测试数量较少，且存在“200 或 400 都接受”的弱断言；AI 生成测试后必须审查断言质量。

## 2. 项目概述

### 2.1 项目名称

**LawCloud（律智云）法律服务与律师协作平台**。

### 2.2 项目定位

- 一句话定位：连接普通用户、律师与平台运营方，提供律师检索、咨询预约、案件管理、AI 法律文书、法律知识检索、订阅支付和实时通知的一体化平台。
- 目标用户：需要法律咨询的个人用户；承办案件、生产文书的律师及律所团队；负责资质审核和平台运营的管理员。
- 核心价值：把获客咨询、案件履约、知识检索、文书生产和商业化结算串成闭环，减少律师在重复检索和文书起草上的时间成本。

### 2.3 核心技术栈

| 层级 | 已采用技术 | 选择理由与边界 |
|---|---|---|
| 前端 | Vue 3、TypeScript、Vite、Element Plus、Pinia、Vue Router、TipTap、ECharts | Vue 生态适合中后台快速交付；TipTap 用结构化 JSON 支撑富文本。相比微前端，当前规模下单 SPA 更简单 |
| 后端 | Python、FastAPI、Pydantic 2、SQLAlchemy 2 Async、Alembic、JWT + bcrypt | I/O 密集型 API、AI/数据处理生态与异步编程匹配。相比 Django，FastAPI 更轻且类型契约明确 |
| 数据层 | MySQL 8.4、Redis 7、Elasticsearch 8.17 | MySQL 承担强一致交易数据；Redis 做 TTL、限频与锁；ES 做法律全文检索并可回退 MySQL |
| 异步设施 | Celery、RabbitMQ、Redis Result Backend、Celery Beat | RabbitMQ 提供可靠任务队列，Redis 保存结果；比全用 Redis Broker 更适合需要确认和路由的任务 |
| 接入部署 | Nginx、Docker、Docker Compose、Uvicorn | Nginx 统一静态资源、API、上传和 WebSocket 入口；Compose 适合单机/小集群交付，尚非 Kubernetes 架构 |
| 第三方 | Dify、支付宝、阿里云短信、阿里云 OSS 依赖、微信支付 SDK | Dify 承载 AI 工作流与知识库；支付宝已接入签名回调，微信支付仍有占位实现；OSS 依赖已声明但当前上传仍落本地卷 |
| 可观测性 | Python logging / Loguru 依赖、Nginx access/error log | 尚未形成指标、链路追踪和集中日志体系，不能宣称已有完整监控告警 |

## 3. 业务架构全景

```mermaid
flowchart TB
    subgraph Client[客户端]
        U[普通用户端]
        L[律师工作台]
        A[管理后台]
    end

    U & L & A -->|HTTPS / WebSocket| N[Nginx 接入层\n静态资源/反向代理/限流]
    N -->|HTTP REST| API[FastAPI 模块化单体]
    N -->|WebSocket| WS[实时通知模块]

    subgraph Modules[领域模块]
        AUTH[认证与 RBAC]
        LAWYER[律师/律所/审核]
        CONSULT[咨询预约]
        CASE[案件与期限]
        DOC[文书与合规检查]
        KNOW[法规/案例检索]
        ORDER[订单/订阅/余额]
        NOTIFY[通知与消息]
        ANALYTICS[运营分析]
    end

    API --> AUTH & LAWYER & CONSULT & CASE & DOC & KNOW & ORDER & NOTIFY & ANALYTICS
    AUTH & LAWYER & CONSULT & CASE & DOC & ORDER & NOTIFY -->|SQL/Async| MYSQL[(MySQL)]
    AUTH & CONSULT & ORDER -->|RESP| REDIS[(Redis)]
    KNOW -->|HTTP| ES[(Elasticsearch)]
    API -->|投递任务| MQ[(RabbitMQ)]
    MQ --> CELERY[Celery Worker]
    BEAT[Celery Beat] -->|周期投递| MQ
    CELERY --> MYSQL & REDIS & ES
    DOC & KNOW -->|HTTPS| DIFY[Dify AI/知识库]
    ORDER -->|HTTPS 回调/查询| PAY[支付宝/微信支付]
    AUTH -->|HTTPS| SMS[阿里云短信]
    DOC -.演进.-> OSS[阿里云 OSS]
    NOTIFY --> WS
```

当前采用的是 **模块化单体 + 独立异步 Worker**，而不是微服务。认证、订单、咨询等通过 Python 函数和同一数据库事务协作，没有内部 RPC。这个选择符合当前团队和规模：比微服务少了分布式事务、服务发现、链路追踪和部署编排成本，同时领域目录已为未来拆分保留边界。

职责边界如下：API 层只做协议解析、依赖注入和响应封装；Service 层承载状态流转和事务内业务；Model 层定义持久化结构；Celery 承担长耗时、定时和可重试任务；Nginx 负责入口限流而非业务权限。支付回调等关键逻辑必须保留在 Service，避免 Web 回调与主动查单走出两套逻辑。

## 4. 核心业务流程详解

### 4.1 登录、刷新与主动注销

```mermaid
sequenceDiagram
    actor User as 用户
    participant FE as Vue/Pinia
    participant API as FastAPI Auth
    participant DB as MySQL
    participant R as Redis

    User->>FE: 手机号 + 密码登录
    FE->>API: POST /auth/login
    API->>DB: 查询用户并校验 bcrypt
    DB-->>API: 用户、角色、启用状态
    API-->>FE: Access Token(15min) + Refresh Token(7d)
    FE->>API: 携带 Bearer Token 请求
    API->>R: EXISTS blacklist:token:{jti}
    API->>DB: 查询用户当前状态
    API-->>FE: 业务结果
    FE->>API: Access 过期后 POST /auth/refresh
    API->>R: 检查旧 Refresh 黑名单
    API->>R: SETEX 旧 Refresh jti 7d
    API-->>FE: 新 Access + 新 Refresh
    User->>FE: 退出登录
    FE->>API: POST /auth/logout
    API->>R: SETEX Access jti 剩余寿命
```

1. 密码使用 bcrypt 单向哈希，登录同时校验 `is_active`，避免被禁用用户继续获取新令牌。
2. 每个受保护请求先验签和验证 Token 类型，再查 Redis 黑名单，最后查 MySQL 用户状态；角色权限由 FastAPI Dependency 统一拦截。
3. Refresh Token 采用轮换策略，旧 Token 用过即进入黑名单。前端用共享 Promise 合并同一页面内的并发刷新。
4. Redis 当前是强依赖：黑名单查询异常会导致认证请求失败，属于偏安全的 fail-closed。演进时应显式设置短超时、熔断和安全策略，不能静默放行。

### 4.2 订阅下单与支付宝支付

```mermaid
sequenceDiagram
    actor User as 用户
    participant API as 订单 API
    participant DB as MySQL
    participant Ali as 支付宝
    participant R as Redis
    participant Beat as Celery Beat

    User->>API: 选择套餐并创建订单
    API->>DB: 写 PENDING 订单，30 分钟过期
    API->>Ali: 生成签名支付 URL
    API-->>User: order_no + pay_url
    Ali-->>API: 异步支付通知
    API->>API: 验签、校验交易状态和金额
    API->>R: SETNX lock:order:{orderNo}
    API->>DB: 检查 PENDING，更新 PAID
    API->>DB: 开通订阅 + 交易流水 + 通知
    API->>R: 删除锁
    API-->>Ali: success
    Beat->>DB: 每分钟关闭超时 PENDING 订单
```

关键校验包括平台签名、订单存在、订单仍为 `PENDING`、实付金额与订单金额按两位小数一致。业务写入在同一个数据库会话中完成，路由依赖在请求结束时提交；任何异常回滚，支付平台收到 `failure` 后可重试。

幂等采用两层防线：Redis 订单锁削峰，订单状态机让重复通知直接返回已有结果。为什么不只用锁？锁会过期或 Redis 可能故障；数据库状态才是最终事实。当前仍应增加数据库行锁/乐观版本和 `payment_trade_no` 唯一约束，否则锁过期与多实例竞态下仍有重复流水风险。

降级路径是前端主动调用查单接口，服务端向支付宝查询真实交易状态后复用同一支付处理函数。异步化用于超时订单扫描；回调本身保持同步，以便明确回复支付平台是否处理成功。

### 4.3 AI 文书生成与法律知识检索

```mermaid
flowchart TD
    A[律师创建文书 DRAFT] --> B[校验文书归属和输入]
    B --> C{Dify Key 可用?}
    C -- 是 --> D[调用 Dify Workflow blocking]
    D --> E{响应成功且有输出?}
    E -- 是 --> F[转换为 TipTap JSON 并保存]
    E -- 否 --> G[生成占位模板]
    C -- 否 --> G
    F --> H[人工编辑/批注/定稿 FINAL]
    G --> H

    I[法规或案例检索] --> J{ES ping TTL 缓存可用?}
    J -- 是 --> K[ES 全文检索/高亮/过滤]
    J -- 否 --> L[MySQL LIKE 查询降级]
    K --> M[统一结果 DTO]
    L --> M
```

文书以 TipTap JSON 保存，而不是纯 HTML：结构更可控，便于标题、段落、批注和后续协同编辑。Dify 输出会从常见字段中提取文本并转换为编辑器结构；第三方不可用时保存占位模板，保证核心编辑功能仍可使用。但当前是阻塞调用，Nginx 已将读取超时放宽到 300 秒；生产应改为 Celery 异步任务，返回任务 ID，由轮询或 WebSocket 通知完成状态。

知识检索优先走 Elasticsearch，以分词、相关度、高亮和复杂过滤解决法律长文本检索；ES 探活结果带 TTL 缓存，故障时降级为 MySQL `LIKE`。不直接只用 MySQL，是因为大文本模糊匹配难以获得稳定相关度且索引利用差；不只依赖 ES，是因为法律原始数据和交易元数据仍需 MySQL 作为事实源，且 ES 故障不能让查询完全不可用。

## 5. 关键架构决策与知识点（重点展开）

### 5.1 模块化单体而非微服务

- **场景/问题**：平台包含认证、咨询、案件、文书、支付等多个领域，但它们在下单、通知、权限判断上存在强关联。
- **方案选型**：选择 FastAPI 模块化单体，不直接拆微服务。当前规模下，微服务会引入服务治理、分布式事务和独立运维成本；模块化单体仍能用 Router/Service/Model 保持边界，并共享本地事务。
- **实现细节**：`api/v1` 负责 HTTP，`services` 负责用例，`models` 负责持久化，Celery Worker 单独伸缩。模块之间调用 Service，而不跨模块直接拼 HTTP。
- **性能/可用性**：异步 SQLAlchemy 避免 I/O 阻塞；数据库池配置为 20 + 40 overflow。扩容 API 前要先核算 `实例数 × 每实例最大连接数`，避免压垮 MySQL。
- **坑与优化**：当前启动时同时 `create_all`，又存在 Alembic。生产应只运行一次迁移 Job，应用实例不得自行改表。按“独立数据所有权 + 独立扩缩容需求 + 团队所有权”达到阈值后，再优先拆搜索/文书任务，而非按名词拆服务。

### 5.2 JWT、Refresh Token 轮换与 Redis 黑名单

- **场景/问题**：纯 JWT 无状态、扩容简单，但签发后难以主动注销；只用服务端 Session 则每次请求都依赖会话存储。
- **方案选型**：短效 Access Token + 长效 Refresh Token + Redis 黑名单。相比纯 JWT，多了主动注销；相比全 Session，普通鉴权仍可本地验签，仅黑名单和用户状态需要存储查询。
- **数据结构**：`blacklist:token:{sub}:{iat}` 和 `blacklist:refresh:{sub}:{iat}` 使用 Redis String，值为 `1`；Access 黑名单 TTL 等于令牌剩余寿命，Refresh 当前固定 7 天。短信验证码使用 `sms:code:{phone}`（300 秒），限频使用 `sms:ratelimit:{phone}`（60 秒）。
- **拦截时机**：FastAPI `get_current_user` Dependency 在所有受保护接口执行，顺序为验签、检查 `type=access`、查黑名单、查用户启用状态、再执行 RBAC。

```python
payload = decode_token(token)
if not payload or payload.get("type") != "access":
    raise UnauthorizedException()
jti = f"{payload['sub']}:{payload['iat']}"
if await redis.exists(f"blacklist:token:{jti}"):
    raise UnauthorizedException("Token 已注销")
```

- **坑与优化**：当前 `jti` 是 `sub + iat`，同一用户同一秒签发的 Token 可能冲突；应写入 `uuid4()`。刷新时“查旧 Token”和“拉黑旧 Token”不是原子操作，跨标签页可能同时刷新成功，应使用 Lua 脚本 `SET key 1 NX EX ttl`，失败即判为重放。前端 Token 存 localStorage 有 XSS 风险，生产建议 Refresh Token 放 HttpOnly Cookie。

### 5.3 支付回调幂等与事务一致性

- **场景/问题**：支付平台会重复通知，用户也会主动查单；重复处理会导致重复开通订阅或记账。
- **方案选型**：Redis 锁 + 订单状态机 + MySQL 事务。只用 Redis 锁不能形成最终一致性；只查订单状态在高并发下仍可能同时读到 `PENDING`。
- **实现细节**：锁键为 `lock:order:{orderNo}`，30 秒 TTL；处理前验签和验金额；事务内完成 `PENDING -> PAID`、旧订阅失效、新订阅创建、交易流水和通知写入。

```python
lock_key = f"lock:order:{order_no}"
locked = await redis.set(lock_key, "1", nx=True, ex=30)
if not locked:
    raise ConflictException("订单处理中")
try:
    order = await db.scalar(
        select(Order).where(Order.order_no == order_no).with_for_update()
    )
    if order.status != OrderStatus.PENDING:
        return order
    if order.amount != paid_amount:
        raise PaymentException("金额不一致")
    order.status = OrderStatus.PAID
    # 开通权益、写唯一支付流水、写通知
finally:
    # 生产实现需比较锁 value 后再删除，避免删除后来者的锁
    await release_by_lua(lock_key, lock_value)
```

- **坑与优化**：当前代码分两步 `SETNX`、`EXPIRE`，进程在中间崩溃会留下永久锁；应使用原子 `SET NX EX`。删除锁未校验随机 value，可能误删新锁。建议给交易平台流水号加唯一索引，并用行锁形成最后防线。跨 RabbitMQ 的副作用应采用 **Outbox Pattern**，事务提交后可靠投递。

### 5.4 Elasticsearch 检索与 MySQL 降级

- **场景/问题**：法规与裁判案例是长文本，需要相关度排序、高亮、分类过滤；MySQL `LIKE '%词%'` 在数据增长后扫描成本高。
- **方案选型**：MySQL 作事实源，Elasticsearch 作搜索投影。相比 MongoDB，业务核心有明确关系、交易和事务约束，MongoDB 不能替代 MySQL；相比只用 ES，双存储允许重建索引和故障降级。
- **实现细节**：异步 ES Client 查询；探活状态做 TTL 缓存，避免每个请求 ping；法规按状态、分类过滤，结果统一映射为 DTO。同步工具从 MySQL 批量重建索引。
- **一致性**：搜索允许最终一致。正确生产方案是业务事务写 MySQL + Outbox 事件，Worker 消费后按业务 ID upsert ES；失败进入重试/死信，并用每日对账任务修复漏同步。
- **坑与优化**：MySQL 降级只能保证“可查”，不保证相同排序和高亮。中文法律检索需配置中文分词、同义词和法条编号 keyword 子字段；深分页用 `search_after`，不用大 offset。必须监控索引延迟、零结果率和降级比例。

### 5.5 Dify AI 文书生成与可降级设计

- **场景/问题**：法律文书生成耗时、输出字段可能变化，第三方网络和模型存在不稳定性；又不能让 AI 失败阻断人工编辑。
- **方案选型**：Dify Workflow 承载提示词和模型编排，平台保存结构化文书。相比在后端硬编码模型调用，Dify 更利于工作流迭代；相比完全托管给 Dify，平台持有最终文书和权限，避免业务数据失控。
- **实现细节**：输入包含标题、模板与用户变量，调用 `/workflows/run`；解析 `text/content/result/output` 等输出，转换为 TipTap JSON；无 Key、超时或异常时写入可编辑占位模板。
- **异步化演进**：创建 `document_generation_tasks` 记录 `PENDING/RUNNING/SUCCEEDED/FAILED`、请求哈希和重试次数；API 投递 Celery 后返回 `202 + task_id`；Worker 超时重试，结果落库，再通过 WebSocket 通知。相同请求哈希可避免重复计费。
- **坑与优化**：当前 blocking 模式占用 API 连接，合规检查仍是占位结果。法律 AI 必须显示引用来源、模型版本和生成时间，并要求律师最终确认；敏感案情传给第三方前需脱敏、授权和审计，不能把降级占位内容标为“AI 审核通过”。

### 5.6 Celery + RabbitMQ 异步任务

- **场景/问题**：数据同步、文书处理、超时订单和期限提醒不应占用 Web 请求线程。
- **方案选型**：RabbitMQ 作 Broker、Redis 作 Result Backend、Celery Worker 执行、Beat 调度。RabbitMQ 相比 Redis Broker 对确认、路由和队列语义支持更完整；Redis 保留作短期结果查询。
- **实现细节**：JSON 序列化，`acks_late=True`，Worker 丢失时拒绝并重投；`prefetch_multiplier=1` 防止单 Worker 抢占大量长任务；每子进程最多 100 个任务，缓解库泄漏；软/硬超时为 20/30 分钟。Beat 每分钟取消过期订单，每小时计算标签和期限提醒，每日同步第三方数据。
- **坑与优化**：`acks_late` 意味着任务必须幂等。当前配置注释称有死信队列，但未见 RabbitMQ DLX 声明，不能宣称已经落地。应为任务设置 `autoretry_for`、指数退避、业务幂等键、失败告警；Beat 只能单实例或使用分布式调度锁。

### 5.7 实时通知：MySQL 持久化 + WebSocket 推送

- **场景/问题**：支付、咨询和案件期限既要实时提醒，也不能因用户离线而丢失。
- **方案选型**：MySQL 保存通知真相，WebSocket 只做在线加速。相比只用 WebSocket，离线可补拉；相比纯轮询，在线体验和无效请求更少。
- **实现细节**：通知先写数据库，再按 `user_id -> WebSocket[]` 推送；断线连接发送失败后清理；前端可通过列表与未读数接口补偿。
- **一致性/扩展性**：当前连接字典位于进程内存，多实例时 A 实例创建通知无法直接推到连接在 B 实例的用户。演进为 Redis Pub/Sub 或 Streams：所有实例订阅通知频道，命中本机连接才推送；需要更强可靠性时用 RabbitMQ/Streams，并依赖 MySQL 未读列表兜底。
- **坑与优化**：应加入心跳、重连退避、连接鉴权续期、每用户连接上限和消息序号。数据库提交前推送可能出现“客户端收到但事务回滚”，应在提交后发布 Outbox 事件。

### 5.8 Redis 秒杀库存与原子性

- **场景/问题**：公益咨询名额高并发争抢，直接查 MySQL 再扣减容易超卖。
- **方案选型**：当前使用 Redis 库存键 `pro_bono:stock:{activityId}` 和活动级锁。相比数据库悲观锁，Redis 延迟低；但全局活动锁将请求串行化，吞吐受限。
- **实现细节**：初始化 String 库存，抢占时加 10 秒锁、读取库存、`DECR`，负数则 `INCR` 回滚，然后创建预约。
- **更优实现**：使用 Lua 一次完成“用户去重 + 库存判断 + 扣减”，成功后发送预约创建消息；数据库以 `(activity_id, user_id)` 唯一约束兜底。消息失败通过库存流水和对账补偿。

```lua
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then return -2 end
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if stock <= 0 then return -1 end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return stock - 1
```

- **坑与优化**：当前 Redis 扣减成功、MySQL 写预约失败时库存不会恢复，存在双写不一致；`lawyer_id=0` 还要求数据库外键策略允许。应通过消息最终一致、补偿任务与唯一约束闭环，而不是只依赖分布式锁。

## 6. 技术亮点总结

1. **分层认证与主动注销**：短效 Access、Refresh 轮换、Redis 黑名单和后端 RBAC 组合，在无状态扩容与安全控制之间取得平衡。
2. **搜索双通道**：Elasticsearch 提供法律长文本检索能力，MySQL 保留事实源和故障降级路径，提高功能可用性。
3. **支付统一状态机**：异步回调和主动查单复用同一处理函数，并用锁、金额校验、订单状态与事务降低重复入账风险。
4. **AI 能力不绑架核心业务**：Dify 不可用时仍可进入 TipTap 人工编辑流程，明确区分 AI 增强与基础文书能力。
5. **同步请求与后台任务分治**：RabbitMQ/Celery/Beat 承担同步、提醒和超时关闭，Web API 保持面向交互；生产化重点是补齐幂等、死信与监控。

以上亮点属于设计收益。由于仓库没有压测与生产监控数据，面试时不应声称具体 QPS 提升或故障率下降；可以陈述机制、验证方法和待采集指标。

## 7. 常见面试追问（附参考答案）

### 7.1 项目并发量多大？QPS 翻 10 倍后瓶颈在哪里？

仓库没有生产数据，因此先说明不能编造 QPS。压测应拆成登录、搜索、支付回调、文书生成四类场景。最先出现的瓶颈可能是 MySQL 连接总数、每次鉴权的用户查询、ES 查询、阻塞式 Dify 调用和单实例 WebSocket。优化顺序是建立 P95/P99 基线，异步化 AI，缓存低变更用户状态，检查慢 SQL 与索引，独立扩容 Worker/ES，最后才扩 API 实例。

### 7.2 Redis 挂了，认证和支付如何降级？

安全能力不能统一“放行”。Token 黑名单应 fail-closed 或在短时故障下只接受仍很短寿命的 Access Token，具体由风险等级决定；短信、秒杀直接暂停；支付不能因拿不到 Redis 锁就跳过幂等，应退回 MySQL 行锁 + 状态机 + 唯一约束。部署层使用 Redis Sentinel/Cluster、短超时、熔断并监控降级率。

### 7.3 为什么核心数据用 MySQL，不用 MongoDB？

订单、订阅、用户、案件有稳定结构、外键关系和事务一致性需求，MySQL 的约束、事务和查询能力更匹配。文书 TipTap JSON 虽然半结构化，也可以作为 JSON 字段或文本存储，不足以证明要引入 MongoDB。法律全文检索交给 ES，形成 MySQL 管真相、ES 管搜索的职责分离。

### 7.4 支付重复通知时怎样保证幂等？

先验签、核对商户订单号和金额，再获取带随机 value 的 Redis `SET NX EX` 锁；数据库对订单行 `SELECT FOR UPDATE`，仅允许 `PENDING -> PAID`；支付平台流水号设唯一约束；订阅、流水和 Outbox 同事务提交。锁只是削峰，数据库状态和唯一约束才是最终防线。处理成功才返回 `success`，失败让平台重试。

### 7.5 JWT 放在哪里？如何踢人下线？

当前前端把 Access/Refresh Token 放 localStorage/sessionStorage，后端通过 Redis 黑名单实现注销，用户禁用还会在每次请求查库时生效。其优点是实现直接，缺点是 XSS 可读。生产推荐 Access Token 仅内存短存，Refresh Token 放 HttpOnly、Secure、SameSite Cookie；每个 Token 用随机 `jti`，踢人时拉黑会话或提升用户 `token_version`。

### 7.6 Elasticsearch 与 MySQL 如何保证一致？

搜索属于最终一致，不做分布式事务。MySQL 事务同时写业务表和 Outbox，Worker 消费事件后按业务主键幂等 upsert ES；失败指数退避并进入死信队列；定时任务按更新时间和数据摘要对账。查询时 ES 故障回退 MySQL，但要明确降级后的排序、性能和高亮能力变弱。

### 7.7 Dify 挂了或生成了错误法律内容怎么办？

技术上使用超时、有限重试、熔断和 Celery 异步化，失败进入可人工编辑的模板，不阻断案件工作流。业务上展示 AI 生成标识、引用法条来源、模型/提示词版本，保存审计记录，并要求执业律师确认后才能定稿。敏感材料先做权限验证、脱敏和用户授权。当前合规检查是占位实现，不能包装成生产级法律审查。

### 7.8 当前架构最需要优先修复的三个问题是什么？

第一，支付锁改成原子 `SET NX EX`，增加随机锁值、行锁和支付流水唯一约束，并完成微信验签。第二，把 Dify 阻塞调用改为任务状态机 + Celery + WebSocket 通知。第三，补齐生产可观测性：依赖型健康检查、结构化日志、指标、Trace ID、Celery 队列积压与 ES 降级告警。随后再处理 WebSocket 多实例广播、上传迁移 OSS、文件内容校验和测试覆盖。

