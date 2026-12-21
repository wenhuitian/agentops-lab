# AgentOps Lab 系统架构

```mermaid
flowchart TD
    A[用户问题] --> B[FastAPI API]
    B --> C[意图识别]
    C --> D[LangGraph Agent State]
    D --> E{需要知识检索?}
    E -->|是| F[RAG 检索]
    E -->|否| G[诊断计划]
    F --> G
    G --> H[只读工具编排]
    H --> I[get_run]
    H --> J[get_trial]
    H --> K[get_logs]
    H --> L[compare_runs]
    H --> M[search_docs]
    I --> N[工具结果校验]
    J --> N
    K --> N
    L --> N
    M --> N
    N --> O[证据整理]
    O --> P[诊断生成]
    P --> Q[安全校验]
    Q --> R[SSE/前端渲染]

    B -.-> S[Trace / Metrics / Logs]
    C -.-> S
    H -.-> S
    Q -.-> S
```

## 设计原则

1. 第一版工具全部只读，拒绝隐式写操作。
2. 没有证据时必须明确说明无法确认，不允许编造。
3. 每个节点、模型调用和工具调用都有可追踪事件。
4. Agent 是状态图，不是一个不可调试的大 Prompt。
5. Mock 数据、离线评测和真实服务调用边界必须写清楚。
