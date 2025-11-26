"""
OpenRouter 类似系统的性能测试框架
支持传统性能测试和 AI 特定测试
"""

import time
import json
import asyncio
import aiohttp
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import statistics


@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    request_id: str
    model: str
    response_time: float
    ttft: Optional[float] = None  # Time To First Token
    token_count: Optional[int] = None
    token_rate: Optional[float] = None  # tokens/second
    status_code: int = 200
    error: Optional[str] = None
    timestamp: float = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()


class PerformanceTestFramework:
    """性能测试框架主类"""
    
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url
        self.api_key = api_key
        self.metrics: List[PerformanceMetrics] = []
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def send_request(
        self,
        model: str,
        prompt: str,
        stream: bool = False,
        request_id: Optional[str] = None
    ) -> PerformanceMetrics:
        """发送单个请求并收集性能指标"""
        if request_id is None:
            request_id = f"{int(time.time() * 1000)}"
        
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": stream
        }
        
        start_time = time.time()
        ttft = None
        token_count = 0
        first_token_time = None
        
        try:
            if stream:
                async with self.session.post(url, json=payload, headers=headers) as response:
                    status_code = response.status
                    error = None
                    
                    if response.status == 200:
                        async for line in response.content:
                            if line:
                                line_text = line.decode('utf-8')
                                if line_text.startswith('data: '):
                                    data_str = line_text[6:].strip()
                                    if data_str == '[DONE]':
                                        break
                                    try:
                                        data = json.loads(data_str)
                                        if first_token_time is None:
                                            first_token_time = time.time()
                                            ttft = (first_token_time - start_time) * 1000
                                        
                                        if 'choices' in data and len(data['choices']) > 0:
                                            delta = data['choices'][0].get('delta', {})
                                            if 'content' in delta:
                                                token_count += len(delta['content'].split())
                                    except json.JSONDecodeError:
                                        pass
                    else:
                        error = await response.text()
            else:
                async with self.session.post(url, json=payload, headers=headers) as response:
                    status_code = response.status
                    if status_code == 200:
                        result = await response.json()
                        if 'usage' in result:
                            token_count = result['usage'].get('total_tokens', 0)
                        error = None
                    else:
                        error = await response.text()
            
            end_time = time.time()
            response_time = (end_time - start_time) * 1000  # 转换为毫秒
            
            token_rate = None
            if token_count > 0 and response_time > 0:
                token_rate = token_count / (response_time / 1000)
            
            return PerformanceMetrics(
                request_id=request_id,
                model=model,
                response_time=response_time,
                ttft=ttft,
                token_count=token_count,
                token_rate=token_rate,
                status_code=status_code,
                error=error
            )
        
        except Exception as e:
            end_time = time.time()
            response_time = (end_time - start_time) * 1000
            return PerformanceMetrics(
                request_id=request_id,
                model=model,
                response_time=response_time,
                status_code=0,
                error=str(e)
            )
    
    async def concurrent_test(
        self,
        model: str,
        prompt: str,
        concurrent_users: int,
        requests_per_user: int,
        stream: bool = False
    ) -> List[PerformanceMetrics]:
        """并发测试"""
        print(f"开始并发测试: {concurrent_users} 并发用户, 每用户 {requests_per_user} 请求")
        
        async def user_simulation(user_id: int):
            user_metrics = []
            for i in range(requests_per_user):
                request_id = f"user_{user_id}_req_{i}"
                metric = await self.send_request(model, prompt, stream, request_id)
                user_metrics.append(metric)
                await asyncio.sleep(0.1)  # 请求间隔
            return user_metrics
        
        tasks = [user_simulation(i) for i in range(concurrent_users)]
        results = await asyncio.gather(*tasks)
        
        all_metrics = []
        for user_metrics in results:
            all_metrics.extend(user_metrics)
        
        self.metrics.extend(all_metrics)
        return all_metrics
    
    async def stress_test(
        self,
        model: str,
        prompt: str,
        initial_users: int,
        max_users: int,
        step: int,
        duration_per_step: int,
        stream: bool = False
    ) -> Dict:
        """压力测试 - 逐步增加负载"""
        print(f"开始压力测试: {initial_users} -> {max_users} 用户, 每步 {step} 用户")
        
        results = {}
        current_users = initial_users
        
        while current_users <= max_users:
            print(f"测试 {current_users} 并发用户...")
            start_time = time.time()
            metrics = []
            
            # 在指定时间内持续发送请求
            end_time = start_time + duration_per_step
            request_count = 0
            
            async def continuous_requests():
                nonlocal request_count
                while time.time() < end_time:
                    metric = await self.send_request(
                        model, prompt, stream, f"stress_{current_users}_{request_count}"
                    )
                    metrics.append(metric)
                    request_count += 1
                    await asyncio.sleep(0.1)
            
            tasks = [continuous_requests() for _ in range(current_users)]
            await asyncio.gather(*tasks)
            
            # 计算指标
            response_times = [m.response_time for m in metrics if m.status_code == 200]
            error_count = sum(1 for m in metrics if m.status_code != 200)
            
            if response_times:
                results[current_users] = {
                    "total_requests": len(metrics),
                    "successful_requests": len(response_times),
                    "error_count": error_count,
                    "error_rate": error_count / len(metrics) * 100,
                    "avg_response_time": statistics.mean(response_times),
                    "p50_response_time": statistics.median(response_times),
                    "p95_response_time": self._percentile(response_times, 95),
                    "p99_response_time": self._percentile(response_times, 99),
                    "qps": len(metrics) / duration_per_step
                }
            else:
                results[current_users] = {
                    "total_requests": len(metrics),
                    "successful_requests": 0,
                    "error_count": error_count,
                    "error_rate": 100
                }
            
            current_users += step
            await asyncio.sleep(5)  # 步骤间休息
        
        return results
    
    async def model_switch_test(
        self,
        models: List[str],
        prompt: str,
        switches: int,
        stream: bool = False
    ) -> List[PerformanceMetrics]:
        """模型切换测试"""
        print(f"开始模型切换测试: 在 {len(models)} 个模型间切换 {switches} 次")
        
        metrics = []
        current_model_idx = 0
        
        for i in range(switches):
            model = models[current_model_idx]
            metric = await self.send_request(model, prompt, stream, f"switch_{i}")
            metrics.append(metric)
            
            # 切换到下一个模型
            current_model_idx = (current_model_idx + 1) % len(models)
            await asyncio.sleep(0.5)
        
        self.metrics.extend(metrics)
        return metrics
    
    async def multi_model_concurrent_test(
        self,
        models: List[str],
        prompt: str,
        requests_per_model: int,
        stream: bool = False
    ) -> Dict[str, List[PerformanceMetrics]]:
        """多模型并发测试"""
        print(f"开始多模型并发测试: {len(models)} 个模型, 每模型 {requests_per_model} 请求")
        
        async def test_model(model: str):
            model_metrics = []
            for i in range(requests_per_model):
                metric = await self.send_request(
                    model, prompt, stream, f"{model}_{i}"
                )
                model_metrics.append(metric)
                await asyncio.sleep(0.1)
            return model, model_metrics
        
        tasks = [test_model(model) for model in models]
        results = await asyncio.gather(*tasks)
        
        model_results = {}
        for model, metrics in results:
            model_results[model] = metrics
            self.metrics.extend(metrics)
        
        return model_results
    
    async def stream_performance_test(
        self,
        model: str,
        prompt: str,
        requests: int
    ) -> Dict:
        """流式响应性能测试"""
        print(f"开始流式响应测试: {model}, {requests} 请求")
        
        metrics = []
        for i in range(requests):
            metric = await self.send_request(model, prompt, stream=True, request_id=f"stream_{i}")
            metrics.append(metric)
            await asyncio.sleep(0.5)
        
        self.metrics.extend(metrics)
        
        # 计算流式响应指标
        ttft_values = [m.ttft for m in metrics if m.ttft is not None]
        token_rates = [m.token_rate for m in metrics if m.token_rate is not None]
        
        result = {
            "total_requests": len(metrics),
            "successful_requests": len([m for m in metrics if m.status_code == 200])
        }
        
        if ttft_values:
            result["avg_ttft"] = statistics.mean(ttft_values)
            result["p95_ttft"] = self._percentile(ttft_values, 95)
        
        if token_rates:
            result["avg_token_rate"] = statistics.mean(token_rates)
            result["p95_token_rate"] = self._percentile(token_rates, 95)
        
        return result
    
    def generate_report(self) -> Dict:
        """生成性能测试报告"""
        if not self.metrics:
            return {"error": "没有测试数据"}
        
        successful_metrics = [m for m in self.metrics if m.status_code == 200]
        error_metrics = [m for m in self.metrics if m.status_code != 200]
        
        response_times = [m.response_time for m in successful_metrics]
        ttft_values = [m.ttft for m in successful_metrics if m.ttft is not None]
        token_rates = [m.token_rate for m in successful_metrics if m.token_rate is not None]
        
        report = {
            "summary": {
                "total_requests": len(self.metrics),
                "successful_requests": len(successful_metrics),
                "failed_requests": len(error_metrics),
                "success_rate": len(successful_metrics) / len(self.metrics) * 100 if self.metrics else 0
            },
            "response_time": {},
            "ttft": {},
            "token_rate": {}
        }
        
        if response_times:
            report["response_time"] = {
                "avg": statistics.mean(response_times),
                "min": min(response_times),
                "max": max(response_times),
                "p50": statistics.median(response_times),
                "p95": self._percentile(response_times, 95),
                "p99": self._percentile(response_times, 99)
            }
        
        if ttft_values:
            report["ttft"] = {
                "avg": statistics.mean(ttft_values),
                "min": min(ttft_values),
                "max": max(ttft_values),
                "p95": self._percentile(ttft_values, 95)
            }
        
        if token_rates:
            report["token_rate"] = {
                "avg": statistics.mean(token_rates),
                "min": min(token_rates),
                "max": max(token_rates),
                "p95": self._percentile(token_rates, 95)
            }
        
        # 按模型分组统计
        model_stats = {}
        for model in set(m.model for m in self.metrics):
            model_metrics = [m for m in self.metrics if m.model == model]
            model_successful = [m for m in model_metrics if m.status_code == 200]
            if model_successful:
                model_response_times = [m.response_time for m in model_successful]
                model_stats[model] = {
                    "total": len(model_metrics),
                    "successful": len(model_successful),
                    "avg_response_time": statistics.mean(model_response_times),
                    "p95_response_time": self._percentile(model_response_times, 95)
                }
        
        report["by_model"] = model_stats
        
        return report
    
    @staticmethod
    def _percentile(data: List[float], percentile: int) -> float:
        """计算百分位数"""
        sorted_data = sorted(data)
        index = int(len(sorted_data) * percentile / 100)
        return sorted_data[min(index, len(sorted_data) - 1)]


# 使用示例
async def main():
    """测试框架使用示例"""
    base_url = "https://api.openrouter.ai"  # 替换为你的 API 地址
    api_key = "your-api-key"  # 替换为你的 API key
    
    async with PerformanceTestFramework(base_url, api_key) as framework:
        # 1. 并发测试
        print("\n=== 并发测试 ===")
        await framework.concurrent_test(
            model="gpt-3.5-turbo",
            prompt="Hello, how are you?",
            concurrent_users=10,
            requests_per_user=5,
            stream=False
        )
        
        # 2. 流式响应测试
        print("\n=== 流式响应测试 ===")
        stream_result = await framework.stream_performance_test(
            model="gpt-3.5-turbo",
            prompt="Write a short story about AI.",
            requests=10
        )
        print(json.dumps(stream_result, indent=2))
        
        # 3. 模型切换测试
        print("\n=== 模型切换测试 ===")
        await framework.model_switch_test(
            models=["gpt-3.5-turbo", "claude-3-haiku", "gemini-pro"],
            prompt="What is AI?",
            switches=10
        )
        
        # 4. 多模型并发测试
        print("\n=== 多模型并发测试 ===")
        multi_model_result = await framework.multi_model_concurrent_test(
            models=["gpt-3.5-turbo", "claude-3-haiku"],
            prompt="Explain quantum computing.",
            requests_per_model=5
        )
        
        # 5. 生成报告
        print("\n=== 性能测试报告 ===")
        report = framework.generate_report()
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
