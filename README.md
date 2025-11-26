# OpenRouter 类似系统性能测试框架

这是一个用于测试 OpenRouter 类似 AI 路由系统的性能测试框架。

## 功能特性

### 传统性能测试
- ✅ 并发测试
- ✅ 压力测试
- ✅ 稳定性测试
- ✅ 容量规划测试

### AI 特定性能测试
- ✅ Token 计算性能测试
- ✅ 流式响应测试（TTFT、Token 生成速率）
- ✅ 模型切换测试
- ✅ 多模型并发测试
- ✅ Key 池管理测试

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 使用 Python 框架测试

```python
import asyncio
from performance_test_framework import PerformanceTestFramework

async def main():
    async with PerformanceTestFramework(
        base_url="https://api.example.com",
        api_key="your-api-key"
    ) as framework:
        # 并发测试
        await framework.concurrent_test(
            model="gpt-3.5-turbo",
            prompt="Hello",
            concurrent_users=10,
            requests_per_user=5
        )
        
        # 生成报告
        report = framework.generate_report()
        print(report)

asyncio.run(main())
```

### 3. 使用 Locust 进行负载测试

```bash
# 启动 Locust Web UI
locust -f locust_test_example.py --host=https://api.example.com

# 或使用命令行模式
locust -f locust_test_example.py \
    --host=https://api.example.com \
    --users 100 \
    --spawn-rate 10 \
    --run-time 5m \
    --headless
```

## 测试场景

### 场景 1: 基础并发测试
测试系统在 100 并发用户下的表现。

### 场景 2: 压力测试
逐步增加负载，找到系统性能极限。

### 场景 3: 流式响应测试
测试流式响应的首 Token 时间和生成速率。

### 场景 4: 模型切换测试
测试在不同模型间切换的性能。

### 场景 5: 多模型并发测试
测试同时处理多个模型请求的能力。

## 性能指标

### 系统指标
- QPS（每秒查询数）
- 响应时间（P50, P95, P99）
- 错误率
- 吞吐量

### AI 特定指标
- TTFT（Time To First Token）
- Token 生成速率
- Token 计算准确性
- 模型切换延迟

## 配置说明

在运行测试前，需要配置以下参数：

1. **API 地址**: 修改 `base_url`
2. **API Key**: 修改 `api_key` 或使用环境变量
3. **测试模型**: 根据实际情况修改模型列表
4. **测试参数**: 调整并发数、请求数等参数

## 报告生成

测试框架会自动收集性能指标并生成报告，包括：

- 请求统计（总数、成功数、失败数）
- 响应时间分布
- TTFT 统计
- Token 生成速率
- 按模型分组的统计

## 注意事项

1. **API 成本**: AI API 调用会产生费用，注意控制测试规模
2. **限流**: 注意 API 提供商的限流策略
3. **测试环境**: 建议在独立的测试环境中进行
4. **数据隐私**: 使用测试数据，避免泄露敏感信息

## 扩展开发

### 添加新的测试场景

```python
async def custom_test(self, ...):
    """自定义测试场景"""
    # 实现你的测试逻辑
    pass
```

### 集成监控系统

可以集成 Prometheus、Grafana 等监控工具：

```python
from prometheus_client import Counter, Histogram

request_counter = Counter('requests_total', 'Total requests')
response_time = Histogram('response_time_seconds', 'Response time')
```

## 参考文档

详细方案请参考：[OpenRouter性能测试方案.md](./OpenRouter性能测试方案.md)
