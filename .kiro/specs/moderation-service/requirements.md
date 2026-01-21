# 需求文档

## 介绍

本文档定义了一个可扩展的内容审核服务（Moderation Service），用于对生成的对话内容进行多维度审核。该服务采用可插拔的审核管道架构，支持规则检查、本地模型、第三方模型的混合审核策略，并通过向量检索历史审核结果来降低成本和提升效率。

当前重点实现亲密度审核（Intimacy Moderation），未来可扩展至拟人度审核、安全内容审核等其他维度。

## 术语表

- **Moderation_Service**: 内容审核服务，负责对生成的文本进行多维度质量检查
- **Intimacy_Checker**: 亲密度审核插件，评估对话内容的亲密程度是否合适
- **Moderation_Plugin**: 审核插件接口，定义统一的审核行为规范
- **Pipeline_Executor**: 管道执行器，按顺序或并行执行多个审核插件
- **Policy_Engine**: 策略引擎，根据审核结果决定最终动作（通过/重写/拒绝）
- **Vector_Store**: 向量数据库，存储历史审核样本的 embedding
- **Profile_Summary**: 用户画像语义摘要，用于生成 embedding 的自然语言描述
- **Embedding_Version**: Embedding 版本标识，用于管理不同模型和模板生成的向量
- **Cache_Layer**: 缓存层，用于缓存第三方 API 调用结果
- **Third_Party_Provider**: 第三方审核服务提供商（如 OpenAI Moderation API）

## 需求

### 需求 1：可插拔的审核插件架构

**用户故事：** 作为系统架构师，我希望审核服务支持可插拔的审核维度，以便未来可以灵活添加新的审核类型而不影响现有功能。

#### 验收标准

1. THE Moderation_Service SHALL 定义统一的 ModerationPlugin 抽象接口
2. WHEN 新增审核维度时，THE Moderation_Service SHALL 通过实现 ModerationPlugin 接口来扩展功能
3. THE ModerationPlugin 接口 SHALL 返回标准化的审核结果格式，包含 score、label、reason 和 extra 字段
4. THE Moderation_Service SHALL 支持通过配置启用或禁用特定审核插件
5. WHEN 多个审核插件被启用时，THE Pipeline_Executor SHALL 能够串行或并行执行这些插件

### 需求 2：亲密度审核核心功能

**用户故事：** 作为对话系统开发者，我希望系统能够评估生成内容的亲密度，确保对话推进符合当前用户关系阶段，避免过度亲密或不够亲密的表达。

#### 验收标准

1. THE Intimacy_Checker SHALL 接收文本和用户画像上下文作为输入
2. THE Intimacy_Checker SHALL 返回 1 到 100 之间的亲密度评分
3. THE Intimacy_Checker SHALL 根据评分和阈值返回 label（pass、warn、rewrite、reject）
4. THE Intimacy_Checker SHALL 支持基于规则的亲密度特征提取
5. THE Intimacy_Checker SHALL 预留本地模型接口用于未来集成自训练模型
6. THE Intimacy_Checker SHALL 预留第三方模型接口用于可选的外部 API 调用
7. THE Intimacy_Checker SHALL 融合多个评分来源（规则、本地模型、第三方）生成最终评分

### 需求 3：基于向量检索的历史样本复用

**用户故事：** 作为系统运维人员，我希望系统能够复用历史审核结果，减少对第三方 API 的重复调用，从而降低 token 成本并提升响应速度。

#### 验收标准

1. WHEN 收到审核请求时，THE Moderation_Service SHALL 首先在向量库中检索相似的历史样本
2. THE Vector_Store SHALL 存储历史审核样本的文本、用户画像、embedding 和审核结果
3. THE Moderation_Service SHALL 生成查询文本和用户画像的联合 embedding
4. WHEN 检索到相似度高于阈值的历史样本时，THE Moderation_Service SHALL 直接复用该样本的审核结果
5. THE Moderation_Service SHALL 对复用的结果标记来源为 retrieval
6. WHEN 未检索到足够相似的样本时，THE Moderation_Service SHALL 调用审核模型进行判定
7. WHEN 调用审核模型后，THE Moderation_Service SHALL 将新样本及其结果存入向量库

### 需求 4：用户画像与文本的联合 Embedding

**用户故事：** 作为算法工程师，我希望系统在检索时同时考虑文本语义和用户画像特征，确保检索到的历史样本在相似用户画像条件下才被复用。

#### 验收标准

1. THE Moderation_Service SHALL 将用户画像转换为自然语言 Profile_Summary
2. THE Profile_Summary SHALL 包含年龄、性别、人设、亲密阶段等关键字段
3. THE Moderation_Service SHALL 将文本和 Profile_Summary 拼接后生成联合 embedding
4. THE Vector_Store SHALL 存储联合 embedding 用于相似度检索
5. WHEN 检索历史样本时，THE Moderation_Service SHALL 使用联合 embedding 进行向量相似度搜索
6. THE Moderation_Service SHALL 在向量检索后进行二次过滤，确保用户画像关键字段（如亲密阶段）相近

### 需求 5：用户画像 Schema 版本化管理

**用户故事：** 作为系统架构师，我希望用户画像结构能够长期演进，支持新增字段而不破坏历史数据，确保系统可维护性。

#### 验收标准

1. THE Moderation_Service SHALL 以 JSON 格式存储用户画像的 raw_profile
2. THE Moderation_Service SHALL 为每个样本记录 profile_version 字段
3. THE Moderation_Service SHALL 支持只新增字段的 Schema 演进，禁止删除或重命名字段
4. THE Moderation_Service SHALL 使用版本化模板生成 Profile_Summary
5. WHEN 用户画像版本升级时，THE Moderation_Service SHALL 保持老字段在 Profile_Summary 中的顺序不变
6. THE Moderation_Service SHALL 支持不同版本的用户画像样本共存于向量库中
7. WHEN 处理老版本样本时，THE Moderation_Service SHALL 能够正确解析缺失的新字段

### 需求 6：Embedding 版本化与切换

**用户故事：** 作为系统运维人员，我希望系统支持 embedding 模型和模板的升级，能够平滑切换到新版本而不影响线上服务稳定性。

#### 验收标准

1. THE Moderation_Service SHALL 为每个向量记录 embedding_model、embedding_version 和 profile_version
2. THE Vector_Store SHALL 按 embedding_version 物理隔离不同版本的向量
3. THE Moderation_Service SHALL 禁止跨 embedding_version 混合检索
4. WHEN 切换 embedding 版本时，THE Moderation_Service SHALL 支持双写期（同时写入新旧向量库）
5. WHEN 切换 embedding 版本时，THE Moderation_Service SHALL 支持灰度期（部分流量使用新库）
6. WHEN 切换 embedding 版本时，THE Moderation_Service SHALL 支持主库切换（全量流量使用新库）
7. THE Moderation_Service SHALL 保留旧版本向量库用于回滚和审计

### 需求 7：第三方模型调用与缓存

**用户故事：** 作为系统开发者，我希望系统能够调用第三方审核 API 作为兜底方案，并通过缓存机制降低重复调用成本。

#### 验收标准

1. THE Moderation_Service SHALL 封装第三方审核 API 调用为统一的 Adapter 接口
2. WHEN 调用第三方 API 前，THE Cache_Layer SHALL 检查是否存在缓存结果
3. THE Cache_Layer SHALL 使用文本和模型版本生成缓存 key
4. WHEN 缓存命中时，THE Moderation_Service SHALL 直接返回缓存结果而不调用第三方 API
5. WHEN 缓存未命中时，THE Moderation_Service SHALL 调用第三方 API 并将结果写入缓存
6. THE Cache_Layer SHALL 为缓存结果设置合理的过期时间（如 7 天）
7. THE Moderation_Service SHALL 记录第三方调用的 provider 和 model_version 用于追溯

### 需求 8：策略引擎与决策逻辑

**用户故事：** 作为产品经理，我希望系统能够根据审核结果做出灵活的决策（通过、警告、重写、拒绝），并支持不同产品线使用不同的策略配置。

#### 验收标准

1. THE Policy_Engine SHALL 接收所有审核插件的结果作为输入
2. THE Policy_Engine SHALL 根据配置的策略名称应用不同的决策规则
3. WHEN 任一审核插件返回 reject 时，THE Policy_Engine SHALL 返回最终决策为 reject
4. WHEN 任一审核插件返回 rewrite 且无 reject 时，THE Policy_Engine SHALL 返回最终决策为 rewrite
5. WHEN 所有审核插件返回 pass 时，THE Policy_Engine SHALL 返回最终决策为 pass
6. THE Policy_Engine SHALL 在决策结果中标注触发决策的审核维度
7. THE Policy_Engine SHALL 支持通过配置文件定义不同的策略规则

### 需求 9：RESTful API 接口

**用户故事：** 作为客户端开发者，我希望通过标准的 RESTful API 调用审核服务，并能够灵活指定审核维度和策略。

#### 验收标准

1. THE Moderation_Service SHALL 提供 POST /moderation/check 端点用于通用审核
2. THE Moderation_Service SHALL 接收包含 text、dimensions、context 和 policy 的请求体
3. THE Moderation_Service SHALL 返回包含 decision 和 results 的响应体
4. THE Moderation_Service SHALL 支持通过 dimensions 参数指定启用的审核维度列表
5. THE Moderation_Service SHALL 支持通过 policy 参数指定使用的策略名称
6. THE Moderation_Service SHALL 在响应中返回每个审核维度的详细结果
7. THE Moderation_Service SHALL 在响应中返回最终决策和触发决策的维度

### 需求 10：可观测性与审计

**用户故事：** 作为系统运维人员，我希望系统提供完整的审计日志和监控指标，便于追踪审核决策和优化系统性能。

#### 验收标准

1. THE Moderation_Service SHALL 记录每次审核请求的完整输入和输出
2. THE Moderation_Service SHALL 记录向量检索的命中率和相似度分布
3. THE Moderation_Service SHALL 记录第三方 API 调用次数和响应时间
4. THE Moderation_Service SHALL 记录缓存命中率
5. THE Moderation_Service SHALL 为每个审核样本记录 source 字段（retrieval、third_party、local_model、rule）
6. THE Moderation_Service SHALL 为每个审核样本记录 confidence 字段表示结果置信度
7. THE Moderation_Service SHALL 支持按时间范围、审核维度、决策结果查询审计日志
