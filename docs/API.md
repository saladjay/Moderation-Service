# Moderation Service API 文档

本文档详细说明 Moderation Service 的 RESTful API 接口。

## 目录

- [基础信息](#基础信息)
- [认证](#认证)
- [端点列表](#端点列表)
- [数据模型](#数据模型)
- [错误处理](#错误处理)
- [使用示例](#使用示例)

## 基础信息

### Base URL

```
http://localhost:8000
```

生产环境请替换为实际的服务地址。

### API 版本

当前版本：`v1`

### 内容类型

所有请求和响应均使用 JSON 格式：

```
Content-Type: application/json
```

## 认证

当前版本暂不需要认证。未来版本可能会添加 API Key 或 OAuth2 认证。

## 端点列表

### 1. 健康检查

检查服务是否正常运行。

**端点**

```
GET /health
```

**响应**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2025-01-20T10:30:00Z"
}
```

**状态码**

- `200 OK`: 服务正常

---

### 2. 内容审核

对文本内容进行多维度审核。

**端点**

```
POST /moderation/check
```

**请求体**

```json
{
  "text": "string",
  "dimensions": ["string"],
  "context": {
    "profile": {
      "age": 0,
      "gender": "string",
      "persona": "string",
      "intimacy_stage": 0,
      "profile_version": "string"
    }
  },
  "policy": "string"
}
```

**字段说明**

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `text` | string | 是 | 待审核的文本内容 |
| `dimensions` | array[string] | 否 | 审核维度列表，默认 `["intimacy"]` |
| `context` | object | 否 | 上下文信息 |
| `context.profile` | object | 否 | 用户画像信息 |
| `context.profile.age` | integer | 否 | 用户年龄 |
| `context.profile.gender` | string | 否 | 用户性别 |
| `context.profile.persona` | string | 否 | 用户人设描述 |
| `context.profile.intimacy_stage` | integer | 否 | 亲密阶段 (1-5) |
| `context.profile.profile_version` | string | 否 | 画像版本，默认 `"v1.0"` |
| `policy` | string | 否 | 策略名称，默认 `"default"` |

**响应**

```json
{
  "decision": {
    "final": "pass",
    "by": null,
    "details": {}
  },
  "results": {
    "intimacy": {
      "score": 0.35,
      "label": "pass",
      "reason": "intimacy_score=0.35",
      "extra": {
        "rule": 0.3,
        "local": null,
        "third": null,
        "source": "retrieval",
        "similarity": 0.97,
        "confidence": 0.95
      }
    }
  },
  "metadata": {
    "request_id": "uuid",
    "latency_ms": 45,
    "vector_hit": true,
    "cache_hit": false,
    "third_party_called": false
  }
}
```

**字段说明**

| 字段 | 类型 | 说明 |
|------|------|------|
| `decision` | object | 最终决策 |
| `decision.final` | string | 最终决策：`pass`、`warn`、`rewrite`、`reject` |
| `decision.by` | string\|null | 触发决策的维度名称 |
| `decision.details` | object | 决策详情 |
| `results` | object | 各维度的审核结果 |
| `results.{dimension}` | object | 具体维度的结果 |
| `results.{dimension}.score` | float | 评分 (0-1) |
| `results.{dimension}.label` | string | 标签：`pass`、`warn`、`rewrite`、`reject` |
| `results.{dimension}.reason` | string | 决策原因 |
| `results.{dimension}.extra` | object | 额外信息 |
| `results.{dimension}.extra.source` | string | 结果来源：`retrieval`、`third_party`、`local_model`、`rule` |
| `results.{dimension}.extra.similarity` | float | 向量相似度（如果来自检索） |
| `results.{dimension}.extra.confidence` | float | 置信度 |
| `metadata` | object | 元数据 |
| `metadata.request_id` | string | 请求 ID |
| `metadata.latency_ms` | integer | 处理延迟（毫秒） |
| `metadata.vector_hit` | boolean | 是否命中向量检索 |
| `metadata.cache_hit` | boolean | 是否命中缓存 |
| `metadata.third_party_called` | boolean | 是否调用第三方 API |

**状态码**

- `200 OK`: 审核成功
- `400 Bad Request`: 请求参数错误
- `422 Unprocessable Entity`: 请求格式错误
- `500 Internal Server Error`: 服务器内部错误

---

### 3. 批量审核

批量审核多条文本内容。

**端点**

```
POST /moderation/batch
```

**请求体**

```json
{
  "items": [
    {
      "text": "string",
      "dimensions": ["string"],
      "context": {
        "profile": {}
      }
    }
  ],
  "policy": "string"
}
```

**响应**

```json
{
  "results": [
    {
      "decision": {},
      "results": {},
      "metadata": {}
    }
  ],
  "summary": {
    "total": 10,
    "passed": 8,
    "warned": 1,
    "rewritten": 1,
    "rejected": 0
  }
}
```

**状态码**

- `200 OK`: 批量审核成功
- `400 Bad Request`: 请求参数错误
- `422 Unprocessable Entity`: 请求格式错误
- `500 Internal Server Error`: 服务器内部错误

---

### 4. 获取审核历史

查询审核历史记录。

**端点**

```
GET /moderation/history
```

**查询参数**

| 参数 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `start_time` | string | 否 | 开始时间 (ISO 8601) |
| `end_time` | string | 否 | 结束时间 (ISO 8601) |
| `dimension` | string | 否 | 审核维度 |
| `decision` | string | 否 | 决策结果 |
| `limit` | integer | 否 | 返回数量限制，默认 100 |
| `offset` | integer | 否 | 偏移量，默认 0 |

**响应**

```json
{
  "items": [
    {
      "id": "uuid",
      "text": "string",
      "dimension": "intimacy",
      "score": 0.35,
      "label": "pass",
      "source": "retrieval",
      "created_at": "2025-01-20T10:30:00Z"
    }
  ],
  "total": 1000,
  "limit": 100,
  "offset": 0
}
```

**状态码**

- `200 OK`: 查询成功
- `400 Bad Request`: 查询参数错误
- `500 Internal Server Error`: 服务器内部错误

---

### 5. 获取统计信息

获取审核服务的统计信息。

**端点**

```
GET /moderation/stats
```

**查询参数**

| 参数 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `start_time` | string | 否 | 开始时间 (ISO 8601) |
| `end_time` | string | 否 | 结束时间 (ISO 8601) |

**响应**

```json
{
  "period": {
    "start": "2025-01-20T00:00:00Z",
    "end": "2025-01-20T23:59:59Z"
  },
  "total_requests": 10000,
  "decisions": {
    "pass": 8000,
    "warn": 1000,
    "rewrite": 800,
    "reject": 200
  },
  "sources": {
    "retrieval": 7000,
    "cache": 1500,
    "third_party": 1000,
    "rule": 500
  },
  "performance": {
    "avg_latency_ms": 45,
    "p50_latency_ms": 35,
    "p95_latency_ms": 80,
    "p99_latency_ms": 150
  },
  "hit_rates": {
    "vector_retrieval": 0.70,
    "cache": 0.15
  }
}
```

**状态码**

- `200 OK`: 查询成功
- `400 Bad Request`: 查询参数错误
- `500 Internal Server Error`: 服务器内部错误

## 数据模型

### ModerationRequest

审核请求模型。

```python
class ModerationRequest(BaseModel):
    text: str
    dimensions: List[str] = ["intimacy"]
    context: Optional[Dict[str, Any]] = None
    policy: Optional[str] = "default"
```

### ModerationResponse

审核响应模型。

```python
class ModerationResponse(BaseModel):
    decision: Dict[str, Any]
    results: Dict[str, Any]
    metadata: Dict[str, Any]
```

### UserProfile

用户画像模型。

```python
class UserProfile(BaseModel):
    age: Optional[int] = None
    gender: Optional[str] = None
    persona: Optional[str] = None
    intimacy_stage: Optional[int] = None
    profile_version: str = "v1.0"
    chat_style: Optional[str] = None  # v2.0+
    attachment: Optional[str] = None  # v2.0+
```

### ModerationResult

单个维度的审核结果。

```python
class ModerationResult(BaseModel):
    score: float  # 0-1
    label: str  # pass | warn | rewrite | reject
    reason: str
    extra: Dict[str, Any]
```

## 错误处理

### 错误响应格式

所有错误响应遵循统一格式：

```json
{
  "error": {
    "code": "string",
    "message": "string",
    "details": {}
  }
}
```

### 错误码

| 错误码 | HTTP 状态码 | 说明 |
|--------|-------------|------|
| `INVALID_REQUEST` | 400 | 请求参数无效 |
| `VALIDATION_ERROR` | 422 | 请求格式验证失败 |
| `INTERNAL_ERROR` | 500 | 服务器内部错误 |
| `SERVICE_UNAVAILABLE` | 503 | 服务暂时不可用 |
| `RATE_LIMIT_EXCEEDED` | 429 | 请求频率超限 |

### 错误示例

**请求参数错误**

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "text field is required",
    "details": {
      "field": "text",
      "reason": "missing required field"
    }
  }
}
```

**验证错误**

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid profile_version",
    "details": {
      "field": "context.profile.profile_version",
      "value": "invalid",
      "allowed": ["v1.0", "v2.0"]
    }
  }
}
```

## 使用示例

### Python

```python
import httpx
import asyncio

async def check_content():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/moderation/check",
            json={
                "text": "你好，很高兴认识你",
                "dimensions": ["intimacy"],
                "context": {
                    "profile": {
                        "age": 25,
                        "gender": "female",
                        "persona": "温柔体贴的女友",
                        "intimacy_stage": 1,
                        "profile_version": "v1.0"
                    }
                },
                "policy": "default"
            }
        )
        result = response.json()
        print(f"决策: {result['decision']['final']}")
        print(f"亲密度评分: {result['results']['intimacy']['score']}")

asyncio.run(check_content())
```

### JavaScript/TypeScript

```typescript
async function checkContent() {
  const response = await fetch('http://localhost:8000/moderation/check', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      text: '你好，很高兴认识你',
      dimensions: ['intimacy'],
      context: {
        profile: {
          age: 25,
          gender: 'female',
          persona: '温柔体贴的女友',
          intimacy_stage: 1,
          profile_version: 'v1.0'
        }
      },
      policy: 'default'
    })
  });
  
  const result = await response.json();
  console.log('决策:', result.decision.final);
  console.log('亲密度评分:', result.results.intimacy.score);
}

checkContent();
```

### cURL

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
        "persona": "温柔体贴的女友",
        "intimacy_stage": 1,
        "profile_version": "v1.0"
      }
    },
    "policy": "default"
  }'
```

### Go

```go
package main

import (
    "bytes"
    "encoding/json"
    "fmt"
    "net/http"
)

type ModerationRequest struct {
    Text       string                 `json:"text"`
    Dimensions []string               `json:"dimensions"`
    Context    map[string]interface{} `json:"context"`
    Policy     string                 `json:"policy"`
}

func main() {
    req := ModerationRequest{
        Text:       "你好，很高兴认识你",
        Dimensions: []string{"intimacy"},
        Context: map[string]interface{}{
            "profile": map[string]interface{}{
                "age":            25,
                "gender":         "female",
                "persona":        "温柔体贴的女友",
                "intimacy_stage": 1,
                "profile_version": "v1.0",
            },
        },
        Policy: "default",
    }

    jsonData, _ := json.Marshal(req)
    resp, err := http.Post(
        "http://localhost:8000/moderation/check",
        "application/json",
        bytes.NewBuffer(jsonData),
    )
    if err != nil {
        panic(err)
    }
    defer resp.Body.Close()

    var result map[string]interface{}
    json.NewDecoder(resp.Body).Decode(&result)
    fmt.Printf("决策: %v\n", result["decision"].(map[string]interface{})["final"])
}
```

## 自动生成的文档

启动服务后，可以访问以下地址查看自动生成的交互式 API 文档：

### Swagger UI

```
http://localhost:8000/docs
```

提供交互式 API 测试界面，可以直接在浏览器中测试 API。

### ReDoc

```
http://localhost:8000/redoc
```

提供更美观的 API 文档阅读界面。

### OpenAPI Schema

```
http://localhost:8000/openapi.json
```

获取 OpenAPI 3.0 格式的 API 规范，可用于生成客户端 SDK。

## 最佳实践

### 1. 批量处理

对于大量文本审核，使用批量接口可以提高效率：

```python
# 不推荐：逐条调用
for text in texts:
    result = await client.post("/moderation/check", json={"text": text})

# 推荐：批量调用
result = await client.post("/moderation/batch", json={"items": items})
```

### 2. 错误重试

对于临时性错误（如网络超时），建议实现重试机制：

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
async def check_with_retry(text, profile):
    return await client.post("/moderation/check", json={
        "text": text,
        "context": {"profile": profile}
    })
```

### 3. 超时设置

设置合理的超时时间，避免长时间等待：

```python
async with httpx.AsyncClient(timeout=5.0) as client:
    response = await client.post("/moderation/check", json=data)
```

### 4. 连接池

对于高并发场景，使用连接池可以提高性能：

```python
# 创建全局客户端
client = httpx.AsyncClient(
    timeout=5.0,
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=100)
)

# 复用客户端
async def check_content(text):
    return await client.post("/moderation/check", json={"text": text})
```

## 性能指标

### 延迟

- P50: ~35ms（向量检索命中）
- P95: ~80ms
- P99: ~150ms（第三方 API 调用）

### 吞吐量

- 单实例：~200 QPS
- 4 workers：~800 QPS

### 资源消耗

- 内存：~500MB（单实例）
- CPU：~1 core（单实例，中等负载）

## 版本历史

### v1.0.0 (2025-01-20)

- 初始版本
- 支持亲密度审核
- 向量检索和缓存机制
- 库模式和服务模式

## 支持

如有问题或建议，请：

1. 查看 [README](../README.md)
2. 查看 [开发者指南](DEVELOPER_GUIDE.md)
3. 提交 Issue
4. 联系开发团队
