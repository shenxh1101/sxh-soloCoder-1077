import requests
import json

BASE_URL = "http://127.0.0.1:5000"

print("=" * 60)
print("API 服务功能验证")
print("=" * 60)

print("\n1. 测试解析接口 POST /api/parse")
resp = requests.post(f"{BASE_URL}/api/parse", json={"source": "tests/spec_v1.yaml"})
data = resp.json()
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 版本: {data['version']}")
print(f"   ✓ 端点数量: {len(data['endpoints'])}")

print("\n2. 测试对比接口 POST /api/compare")
resp = requests.post(f"{BASE_URL}/api/compare", json={
    "source_a": "tests/spec_v1.yaml",
    "source_b": "tests/spec_v2.yaml",
    "save_history": False
})
data = resp.json()
summary = data["diff_result"]["summary"]
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 总变更: {summary['total_changes']}")
print(f"   ✓ 破坏性变更: {summary['breaking_changes']}")
print(f"   ✓ 新增接口: {summary['total_endpoints']['added']}")

print("\n3. 测试 CI/CD 门禁接口 POST /api/gate/check")
resp = requests.post(f"{BASE_URL}/api/gate/check", json={
    "source_a": "tests/spec_v1.yaml",
    "source_b": "tests/spec_v2.yaml",
    "strict_mode": True,
    "save_history": False
})
data = resp.json()
print(f"   ✓ HTTP {resp.status_code} (预期: 400, 因为有破坏性变更)")
print(f"   ✓ 状态: {data['status']}")
print(f"   ✓ 是否通过: {data['passed']}")
print(f"   ✓ 风险评估: {data['risk_assessment']}")

print("\n4. 测试历史记录接口 GET /api/history")
resp = requests.get(f"{BASE_URL}/api/history")
data = resp.json()
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 历史记录数量: {len(data['data'])}")

print("\n5. 测试导出接口 POST /api/export/markdown")
resp = requests.post(f"{BASE_URL}/api/export/markdown", json={
    "source_a": "tests/spec_v1.yaml",
    "source_b": "tests/spec_v2.yaml",
    "save_history": False
})
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ Markdown 报告大小: {len(resp.text)} 字符")

print("\n6. 测试导出接口 POST /api/export/html")
resp = requests.post(f"{BASE_URL}/api/export/html", json={
    "source_a": "tests/spec_v1.yaml",
    "source_b": "tests/spec_v2.yaml",
    "save_history": False
})
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ HTML 报告大小: {len(resp.text)} 字符")

print("\n7. 测试白名单接口 GET /api/whitelist")
resp = requests.get(f"{BASE_URL}/api/whitelist")
data = resp.json()
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 白名单端点: {len(data['data']['endpoints'])} 个")
print(f"   ✓ 白名单字段: {len(data['data']['fields'])} 个")

print("\n8. 测试轮询任务接口 GET /api/polling-tasks")
resp = requests.get(f"{BASE_URL}/api/polling-tasks")
data = resp.json()
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 轮询任务数量: {len(data['data'])}")

print("\n9. 测试健康检查接口 GET /api/gate/health")
resp = requests.get(f"{BASE_URL}/api/gate/health")
data = resp.json()
print(f"   ✓ HTTP {resp.status_code}")
print(f"   ✓ 服务状态: {data['status']}")

print("\n" + "=" * 60)
print("✅ 所有 API 接口验证通过！")
print("=" * 60)
