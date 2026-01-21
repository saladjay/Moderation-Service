# FastAPI 服务模式使用指南

本文档介绍如何使用 Moderation Service 的 FastAPI 服务模式。

## 概述

服务模式将 Moderation Service 部署为独立的 FastAPI 微服务，通过 HTTP API 提供审核能力。

### 特点

- **RESTful API**: 标准的 HTTP 接口
- **自动文档**: Swagger UI 和 ReDoc
- **异步处理**: 基于 asyncio 的高性能处理
- **灵活配置**: 支持多种第三方适配器
- **缓存集成**: 内置 Redis 缓存支持

## 快速开始

### 1. 安装依赖

```bash
pip install -e .
```

### 2. 启动服务器

#### 使用默认配置（Mock 适配器）

```bash
python run_api_server.py
```

#### 使用 OpenAI 适配器

```bash
export OPENAI_API_KEY=sk-your-api-key-here
python run_api_server.py
```

#### 使用 uvicorn 直接启动

```bash
uvicorn moderation_service.api.app:app --reload
```

### 3. 访问 API 文档

启动服务器后，访问以下 URL：

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json

## API 端点

### POST /moderation/check

执行内容审核。

#### 请求示例

```bash
curl -X POST "http://localhost:8000/moderation/check" \
     -H "Content-Type: application/json" \
     -d '{
           "text": "你好，很高兴认识你",
           "dimensions": ["intimacy"],
           "context": {
             "profile": {
               "age": 25,
               "gender": "female",
               "persona": "温柔体贴",
               "intimacy_stage": 1
             },
             "profile_version": "v1.0"
           },
           "policy": "default"
         }'
```

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| text | string | 是 | 待审核文本 |
| dimensions | array[string] | 否 | 审核维度列表，如 ["intimacy"]。默认使用服务配置 |
| context | object | 否 | 上下文信息，包含用户画像等 |
| policy | string | 否 | 策略名称，默认为 "default" |

#### 响应示例

```json
{
  "decision": {
    "final": "pass",
    "by": null,
    "details": {}
  },
  "results": {
    "intimacy": {
      "score": 0.3,
      "label": "pass",
      "reason": "intimacy_score=0.30",
      "extra": {
        "rule": 0.2,
        "local": null,
        "third": 0.4,
        "source": "computed"
      }
    }
  },
  "metadata": {
    "dimensions": ["intimacy"],
    "policy": "default",
    "duration_ms": 125.5
  }
}
```

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| decision.final | string | 最终决策：pass/warn/rewrite/reject |
| decision.by | string | 触发决策的插件名称 |
| results | object | 各审核维度的详细结果 |
| metadata.dimensions | array | 实际使用的审核维度 |
| metadata.policy | string | 使用的策略名称 |
| metadata.duration_ms | float | 审核耗时（毫秒） |

### GET /moderation/health

健康检查端点。

#### 请求示例

```bash
curl http://localhost:8000/moderation/health
```

#### 响应示例

```json
{
  "status": "healthy"
}
```

## 配置

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| API_HOST | 服务监听地址 | 0.0.0.0 |
| API_PORT | 服务监听端口 | 8000 |
| REDIS_URL | Redis 连接 URL | redis://localhost:6379/0 |
| OPENAI_API_KEY | OpenAI API 密钥 | 无（使用 Mock 适配器） |

### 自定义配置

```python
from moderation_service.api import create_app, OpenAIAdapter
from moderation_service.infrastructure.cache import CacheLayer

# 创建缓存层
cache = CacheLayer("redis://localhost:6379/0")

# 创建适配器
adapter = OpenAIAdapter(
    api_key="sk-your-api-key",
    model="gpt-4",
    cache=cache,
)

# 配置插件
plugin_config = {
    "intimacy": {
        "threshold": 0.7,  # 自定义阈值
        "third_party_adapter": adapter,
        "cache": cache,
    }
}

# 创建应用
app = create_app(
    plugin_config=plugin_config,
    default_policy="strict",
    default_dimensions=["intimacy"],
)

# 启动服务器
import uvicorn
uvicorn.run(app, host="0.0.0.0", port=8000)
```

## 第三方适配器

### OpenAI 适配器

使用 OpenAI API 进行亲密度评估。

```python
from moderation_service.api import OpenAIAdapter
from moderation_service.infrastructure.cache import CacheLayer

cache = CacheLayer("redis://localhost:6379/0")

adapter = OpenAIAdapter(
    api_key="sk-your-api-key",
    model="gpt-4",
    base_url="https://api.openai.com/v1",
    cache=cache,
    timeout=30.0,
)
```

### Mock 适配器

用于测试和开发，不调用外部 API。

```python
from moderation_service.api import MockThirdPartyAdapter

adapter = MockThirdPartyAdapter(default_score=0.5)
```

### 自定义适配器

实现 `ThirdPartyAdapter` 接口：

```python
from moderation_service.infrastructure.adapters import ThirdPartyAdapter

class MyCustomAdapter(ThirdPartyAdapter):
    async def get_intimacy_score(self, text: str, context: dict) -> float:
        # 实现你的逻辑
        return 0.5
```

## 部署

### Docker 部署

创建 `Dockerfile`:

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY . .

RUN pip install -e .

EXPOSE 8000

CMD ["python", "run_api_server.py"]
```

构建和运行：

```bash
docker build -t moderation-service .
docker run -p 8000:8000 \
  -e REDIS_URL=redis://redis:6379/0 \
  -e OPENAI_API_KEY=sk-your-api-key \
  moderation-service
```

### Kubernetes 部署

创建 `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: moderation-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: moderation-service
  template:
    metadata:
      labels:
        app: moderation-service
    spec:
      containers:
      - name: moderation-service
        image: moderation-service:latest
        ports:
        - containerPort: 8000
        env:
        - name: REDIS_URL
          value: "redis://redis:6379/0"
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: openai-secret
              key: api-key
```

## 监控和日志

### 日志配置

服务使用 Python 标准 logging 模块。可以通过环境变量配置日志级别：

```bash
export LOG_LEVEL=DEBUG
python run_api_server.py
```

### 性能监控

响应中的 `metadata.duration_ms` 字段记录了审核耗时，可用于性能监控。

### 健康检查

使用 `/moderation/health` 端点进行健康检查：

```bash
# 在 Kubernetes 中配置 liveness probe
livenessProbe:
  httpGet:
    path: /moderation/health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 30
```

## 错误处理

### 错误响应格式

```json
{
  "error": "ValidationError",
  "message": "Invalid request parameters",
  "details": {
    "field": "text",
    "issue": "Field required"
  }
}
```

### 常见错误

| 状态码 | 错误类型 | 说明 |
|--------|----------|------|
| 400 | ValidationError | 请求参数错误 |
| 404 | NotFound | 端点不存在 |
| 500 | InternalServerError | 服务器内部错误 |

## 最佳实践

1. **使用缓存**: 启用 Redis 缓存以降低第三方 API 调用成本
2. **配置超时**: 为第三方 API 调用设置合理的超时时间
3. **监控性能**: 定期检查 `duration_ms` 指标
4. **错误处理**: 实现客户端重试逻辑
5. **安全性**: 在生产环境中限制 CORS 允许的域名

## 示例代码

完整示例请参考：
- `examples/fastapi_service_example.py`: 各种使用场景的示例
- `run_api_server.py`: 服务器启动脚本

## 故障排查

### 服务无法启动

1. 检查端口是否被占用
2. 检查 Redis 连接是否正常
3. 检查依赖是否完整安装

### API 调用失败

1. 检查请求格式是否正确
2. 查看服务器日志
3. 验证第三方 API 密钥是否有效

### 性能问题

1. 启用 Redis 缓存
2. 调整第三方 API 超时时间
3. 考虑使用向量检索复用历史结果

## 相关文档

- [库模式使用指南](../README.md)
- [设计文档](../.kiro/specs/moderation-service/design.md)
- [需求文档](../.kiro/specs/moderation-service/requirements.md)
