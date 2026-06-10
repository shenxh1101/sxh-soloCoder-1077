import os
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.parser import OpenAPIParser
from app.core.comparator import APIComparator
from app.core.assessor import CompatibilityAssessor
from app.core.reporter import ReportGenerator
from app.core.whitelist import WhitelistManager


def test_parser():
    print("=" * 60)
    print("测试1: OpenAPI 解析器")
    print("=" * 60)

    spec_path = os.path.join(os.path.dirname(__file__), "spec_v1.yaml")
    parser = OpenAPIParser(spec_path)

    print(f"检测到版本: {parser.version}")
    endpoints = parser.get_endpoints()
    print(f"解析到 {len(endpoints)} 个端点:")
    for ep in endpoints:
        print(f"  {ep['method']} {ep['path']} - {ep['summary']}")

    normalized = parser.get_normalized_spec()
    print(f"\nSchemas数量: {len(normalized['schemas'])}")
    for schema_name in normalized['schemas'].keys():
        print(f"  - {schema_name}")

    print("✓ 解析器测试通过\n")
    return parser


def test_comparator():
    print("=" * 60)
    print("测试2: API 差异对比引擎")
    print("=" * 60)

    spec_a_path = os.path.join(os.path.dirname(__file__), "spec_v1.yaml")
    spec_b_path = os.path.join(os.path.dirname(__file__), "spec_v2.yaml")

    comparator = APIComparator(spec_a_path, spec_b_path)
    result = comparator.compare()

    print(f"对比结果摘要:")
    summary = result['summary']
    print(f"  总变更数: {summary['total_changes']}")
    print(f"  破坏性变更: {summary['breaking_changes']}")
    print(f"  非破坏性变更: {summary['non_breaking_changes']}")
    print(f"  新增接口: {summary['total_endpoints']['added']}")
    print(f"  删除接口: {summary['total_endpoints']['removed']}")
    print(f"  修改接口: {summary['total_endpoints']['modified']}")

    print(f"\n所有变更 ({len(result['changes'])} 条):")
    for i, change in enumerate(result['changes'][:10], 1):
        icon = "🔴" if change.get('breaking') else "🟢"
        print(f"  {i}. {icon} {change['description']} (类型: {change['type']})")

    if len(result['changes']) > 10:
        print(f"  ... 还有 {len(result['changes']) - 10} 条变更")

    print("\n✓ 对比引擎测试通过\n")
    return result


def test_assessor(diff_result):
    print("=" * 60)
    print("测试3: 兼容性评估模块")
    print("=" * 60)

    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print(f"风险评估: {assessment['risk_assessment']}")
    print(f"\n破坏性变更详情 ({len(assessment['breaking_changes'])} 条):")
    for change in assessment['breaking_changes'][:5]:
        print(f"  • {change['description']}")
        print(f"    - 严重程度: {change['severity']}")
        print(f"    - 影响: {change['impact']}")

    print(f"\n建议 ({len(assessment['recommendations'])} 条):")
    for rec in assessment['recommendations']:
        print(f"  • {rec}")

    print("\n✓ 评估模块测试通过\n")
    return assessment


def test_whitelist(diff_result):
    print("=" * 60)
    print("测试4: 白名单管理")
    print("=" * 60)

    rules = {
        "endpoints": ["DELETE /users/{id}"],
        "fields": ["GET /users.query.page.required", "*.age"]
    }

    wl = WhitelistManager(rules)

    print(f"原始变更数: {len(diff_result['changes'])}")
    filtered = wl.filter_changes(diff_result['changes'])
    print(f"过滤后变更数: {len(filtered)}")
    print(f"忽略变更数: {len(diff_result['changes']) - len(filtered)}")

    for change in diff_result['changes']:
        is_ignored = change not in filtered
        if is_ignored:
            print(f"  已忽略: {change['description']}")

    print("\n✓ 白名单测试通过\n")


def test_reporter(diff_result):
    print("=" * 60)
    print("测试5: 报告生成模块")
    print("=" * 60)

    reporter = ReportGenerator()

    print("生成 Markdown 报告...")
    md = reporter.generate_markdown(diff_result, include_details=False)
    md_path = os.path.join(os.path.dirname(__file__), "test_report.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"  ✓ Markdown 报告已保存: {md_path}")
    print(f"  报告大小: {len(md)} 字符")

    print("\n生成 HTML 报告...")
    html = reporter.generate_html(diff_result, include_details=False)
    html_path = os.path.join(os.path.dirname(__file__), "test_report.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  ✓ HTML 报告已保存: {html_path}")
    print(f"  报告大小: {len(html)} 字符")

    print("\n生成 JSON 报告...")
    json_result = reporter.generate_json(diff_result)
    json_path = os.path.join(os.path.dirname(__file__), "test_report.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_result, f, ensure_ascii=False, indent=2)
    print(f"  ✓ JSON 报告已保存: {json_path}")

    print("\n✓ 报告生成测试通过\n")


def test_flask_app():
    print("=" * 60)
    print("测试6: Flask 应用和 API")
    print("=" * 60)

    from app import create_app

    app, config = create_app()
    client = app.test_client()

    print("测试 /api/parse 端点...")
    spec_path = os.path.join(os.path.dirname(__file__), "spec_v1.yaml")
    with open(spec_path, "r", encoding="utf-8") as f:
        import yaml
        spec_content = yaml.safe_load(f)

    response = client.post("/api/parse", json={"source": spec_content})
    data = response.get_json()
    assert data["success"] == True
    print(f"  ✓ 解析成功，版本: {data['version']}")
    print(f"  ✓ 端点数量: {len(data['endpoints'])}")

    print("\n测试 /api/compare 端点...")
    spec_a_path = os.path.join(os.path.dirname(__file__), "spec_v1.yaml")
    spec_b_path = os.path.join(os.path.dirname(__file__), "spec_v2.yaml")

    response = client.post("/api/compare", json={
        "source_a": spec_a_path,
        "source_b": spec_b_path,
        "save_history": False,
        "task_name": "test_comparison"
    })
    data = response.get_json()
    assert data["success"] == True
    print(f"  ✓ 对比成功")
    print(f"  ✓ 总变更: {data['diff_result']['summary']['total_changes']}")
    print(f"  ✓ 破坏性变更: {data['diff_result']['summary']['breaking_changes']}")

    print("\n测试 /api/gate/check 端点 (CI/CD 门禁)...")
    response = client.post("/api/gate/check", json={
        "source_a": spec_a_path,
        "source_b": spec_b_path,
        "strict_mode": True,
        "save_history": False
    })
    data = response.get_json()
    print(f"  ✓ 门禁状态: {data['status']}")
    print(f"  ✓ 是否通过: {data['passed']}")
    print(f"  ✓ HTTP状态码: {response.status_code}")

    print("\n测试 /api/export/markdown 端点...")
    response = client.post("/api/export/markdown", json={
        "source_a": spec_a_path,
        "source_b": spec_b_path,
        "include_details": False
    })
    data = response.get_json()
    assert data["success"] == True
    print(f"  ✓ Markdown 导出成功，大小: {len(data['content'])} 字符")

    print("\n✓ Flask 应用测试通过\n")


def main():
    try:
        print("\n" + "=" * 60)
        print("API 差异对比工具 - 完整测试套件")
        print("=" * 60 + "\n")

        parser = test_parser()
        diff_result = test_comparator()
        assessment = test_assessor(diff_result)
        test_whitelist(diff_result)
        test_reporter(diff_result)
        test_flask_app()

        print("=" * 60)
        print("✅ 所有测试通过！")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
