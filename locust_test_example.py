"""
使用 Locust 进行性能测试的示例
安装: pip install locust
运行: locust -f locust_test_example.py --host=https://api.example.com
"""

from locust import HttpUser, task, between
from locust.contrib.fasthttp import FastHttpUser
import json
import time


class OpenRouterUser(HttpUser):
    """OpenRouter 性能测试用户类"""
    
    wait_time = between(1, 3)  # 用户请求间隔 1-3 秒
    
    def on_start(self):
        """用户启动时执行"""
        self.api_key = "your-api-key"  # 从环境变量或配置读取
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        self.models = [
            "gpt-3.5-turbo",
            "gpt-4",
            "claude-3-haiku",
            "claude-3-sonnet",
            "gemini-pro"
        ]
    
    @task(3)
    def test_chat_completion(self):
        """测试聊天完成接口（权重 3）"""
        payload = {
            "model": self.models[0],
            "messages": [
                {"role": "user", "content": "Hello, how are you?"}
            ],
            "stream": False
        }
        
        with self.client.post(
            "/v1/chat/completions",
            json=payload,
            headers=self.headers,
            catch_response=True,
            name="chat_completion"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Status code: {response.status_code}")
    
    @task(2)
    def test_stream_completion(self):
        """测试流式响应（权重 2）"""
        payload = {
            "model": self.models[0],
            "messages": [
                {"role": "user", "content": "Write a short poem about AI."}
            ],
            "stream": True
        }
        
        start_time = time.time()
        first_token_time = None
        
        with self.client.post(
            "/v1/chat/completions",
            json=payload,
            headers=self.headers,
            stream=True,
            catch_response=True,
            name="stream_completion"
        ) as response:
            if response.status_code == 200:
                for line in response.iter_lines():
                    if line:
                        line_text = line.decode('utf-8')
                        if line_text.startswith('data: '):
                            if first_token_time is None:
                                first_token_time = time.time()
                                ttft = (first_token_time - start_time) * 1000
                                # 记录 TTFT 指标
                                self.environment.events.request.fire(
                                    request_type="TTFT",
                                    name="time_to_first_token",
                                    response_time=ttft,
                                    response_length=0
                                )
                            if line_text.strip() == 'data: [DONE]':
                                break
                response.success()
            else:
                response.failure(f"Status code: {response.status_code}")
    
    @task(1)
    def test_model_switch(self):
        """测试模型切换（权重 1）"""
        import random
        model = random.choice(self.models)
        
        payload = {
            "model": model,
            "messages": [
                {"role": "user", "content": "What is machine learning?"}
            ],
            "stream": False
        }
        
        with self.client.post(
            "/v1/chat/completions",
            json=payload,
            headers=self.headers,
            catch_response=True,
            name=f"model_switch_{model}"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Status code: {response.status_code}")
    
    @task(1)
    def test_long_prompt(self):
        """测试长文本处理（权重 1）"""
        long_prompt = "Explain the following concept in detail: " + "AI " * 100
        
        payload = {
            "model": self.models[0],
            "messages": [
                {"role": "user", "content": long_prompt}
            ],
            "stream": False
        }
        
        with self.client.post(
            "/v1/chat/completions",
            json=payload,
            headers=self.headers,
            catch_response=True,
            name="long_prompt"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Status code: {response.status_code}")


class OpenRouterFastUser(FastHttpUser):
    """使用 FastHttpUser 进行更高性能的测试"""
    
    wait_time = between(0.1, 0.5)  # 更短的等待时间
    
    def on_start(self):
        self.api_key = "your-api-key"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    @task
    def test_high_throughput(self):
        """高吞吐量测试"""
        payload = {
            "model": "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False
        }
        
        self.client.post(
            "/v1/chat/completions",
            json=payload,
            headers=self.headers,
            name="high_throughput"
        )
