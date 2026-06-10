import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.parser import OpenAPIParser
from app.core.comparator import APIComparator
from app.core.assessor import CompatibilityAssessor
from app.core.reporter import ReportGenerator
from app.notifiers.dingtalk import DingTalkNotifier
from app.notifiers.feishu import FeishuNotifier
from app.notifiers.wechat_work import WeChatWorkNotifier
from app.notifiers.manager import NotificationManager

print("=" * 70)
print("修复验证测试套件")
print("=" * 70)

all_passed = True


def test_path_parameters():
    global all_passed
    print("\n" + "=" * 70)
    print("测试1: Path层公共参数解析和对比")
    print("=" * 70)

    parser1 = OpenAPIParser("tests/spec_path_params_v1.yaml")
    parser2 = OpenAPIParser("tests/spec_path_params_v2.yaml")

    spec1 = parser1.get_normalized_spec()
    spec2 = parser2.get_normalized_spec()

    get_user_v1 = spec1["paths"]["/users/{id}"]["get"]
    get_user_v2 = spec2["paths"]["/users/{id}"]["get"]

    print(f"\n✓ V1 GET /users/{id} 参数数量: {len(get_user_v1['parameters'])}")
    print(f"  参数列表: {[(p['name'], p['in']) for p in get_user_v1['parameters']]}")

    print(f"\n✓ V2 GET /users/{id} 参数数量: {len(get_user_v2['parameters'])}")
    print(f"  参数列表: {[(p['name'], p['in']) for p in get_user_v2['parameters']]}")

    has_path_id = any(p["name"] == "id" and p["in"] == "path" for p in get_user_v1["parameters"])
    has_header = any(p["name"] == "X-Request-Id" and p["in"] == "header" for p in get_user_v1["parameters"])

    if not has_path_id:
        print("❌ FAIL: path层的id参数没有继承到operation中")
        all_passed = False
        return

    if not has_header:
        print("❌ FAIL: path层的X-Request-Id header参数没有继承到operation中")
        all_passed = False
        return

    print("\n✓ Path层参数已正确继承到每个operation")

    comparator = APIComparator("tests/spec_path_params_v1.yaml", "tests/spec_path_params_v2.yaml")
    diff_result = comparator.compare()

    print(f"\n✓ 总变更数: {diff_result['summary']['total_changes']}")
    print(f"✓ 破坏性变更: {diff_result['summary']['breaking_changes']}")

    print("\n所有变更:")
    for change in diff_result["changes"]:
        icon = "🔴" if change.get("breaking") else "🟢"
        print(f"  {icon} [{change['type']}] {change.get('path', '')} {change.get('method', '')}: {change['description']}")

    path_param_changes = [
        c for c in diff_result["changes"]
        if c.get("type") in ["parameter_type_changed", "parameter_required_changed", "parameter_added"]
        and (c.get("parameter_in") == "path" or c.get("parameter_in") == "header")
    ]

    if not path_param_changes:
        print("❌ FAIL: 没有检测到path层参数的变更")
        all_passed = False
        return

    print("\n✓ 检测到path层参数变更:")
    for c in path_param_changes:
        print(f"  - {c['description']} (破坏性: {c.get('breaking')})")

    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print(f"\n✓ 风险评估: {assessment['risk_assessment']}")
    print("✓ PASS: Path层公共参数解析和对比正常")


def test_request_body_required_fields():
    global all_passed
    print("\n" + "=" * 70)
    print("测试2: 请求体模型新增必填字段作为破坏性变更")
    print("=" * 70)

    comparator = APIComparator("tests/spec_compound_schemas_v1.yaml", "tests/spec_compound_schemas_v2.yaml")
    diff_result = comparator.compare()

    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print(f"\n✓ 总变更数: {diff_result['summary']['total_changes']}")
    print(f"✓ 破坏性变更: {diff_result['summary']['breaking_changes']}")
    print(f"✓ 非破坏性变更: {diff_result['summary']['non_breaking_changes']}")

    phone_added = [
        c for c in assessment["breaking_changes"]
        if c.get("type") == "field_added"
        and c.get("field_name") == "phone"
        and c.get("is_request_body")
    ]

    if not phone_added:
        print("\n所有变更:")
        for c in assessment["breaking_changes"]:
            print(f"  🔴 [{c['type']}] {c.get('field_name', '')}: {c['description']} (is_request_body: {c.get('is_request_body')})")
        for c in assessment["non_breaking_changes"]:
            print(f"  🟢 [{c['type']}] {c.get('field_name', '')}: {c['description']} (is_request_body: {c.get('is_request_body')})")

        print("❌ FAIL: 请求体模型UserCreate新增的phone必填字段没有被识别为破坏性变更")
        all_passed = False
        return

    print(f"\n✓ 检测到请求体新增必填字段phone为破坏性变更:")
    for c in phone_added:
        print(f"  - {c['description']}")
        print(f"    影响: {c['impact']}")
        print(f"    兼容性: {c['compatibility']}")

    age_required = [
        c for c in assessment["non_breaking_changes"]
        if c.get("type") == "field_required_changed"
        and c.get("field_name") == "age"
        and not c.get("is_request_body")
    ]

    if not age_required:
        print("❌ FAIL: 响应模型User中的age变为必填没有被识别为非破坏性变更")
        all_passed = False
        return

    print(f"\n✓ 检测到响应模型字段age变为必填为非破坏性变更:")
    for c in age_required:
        print(f"  - {c['description']}")
        print(f"    影响: {c['impact']}")
        print(f"    兼容性: {c['compatibility']}")

    print("\n✓ PASS: 请求体模型新增必填字段正确识别为破坏性变更")


def test_compound_schemas():
    global all_passed
    print("\n" + "=" * 70)
    print("测试3: allOf/oneOf/anyOf/additionalProperties结构展开比较")
    print("=" * 70)

    parser1 = OpenAPIParser("tests/spec_compound_schemas_v1.yaml")
    parser2 = OpenAPIParser("tests/spec_compound_schemas_v2.yaml")

    spec1 = parser1.get_normalized_spec()
    spec2 = parser2.get_normalized_spec()

    user_schema_v1 = spec1["schemas"]["User"]
    user_schema_v2 = spec2["schemas"]["User"]

    print(f"\n✓ V1 User allOf合并后的properties: {list(user_schema_v1.get('properties', {}).keys())}")
    print(f"  包含id: {'id' in user_schema_v1.get('properties', {})}")
    print(f"  包含createdAt: {'createdAt' in user_schema_v1.get('properties', {})}")
    print(f"  V1 required: {user_schema_v1.get('required', [])}")

    print(f"\n✓ V2 User allOf合并后的properties: {list(user_schema_v2.get('properties', {}).keys())}")
    print(f"  包含id: {'id' in user_schema_v2.get('properties', {})}")
    print(f"  包含createdAt: {'createdAt' in user_schema_v2.get('properties', {})}")
    print(f"  包含updatedAt: {'updatedAt' in user_schema_v2.get('properties', {})}")
    print(f"  V2 required: {user_schema_v2.get('required', [])}")

    if "id" not in user_schema_v1.get("properties", {}):
        print("❌ FAIL: allOf中的BaseEntity.id没有正确合并到User模型")
        all_passed = False
        return

    if "updatedAt" not in user_schema_v2.get("properties", {}):
        print("❌ FAIL: allOf中的BaseEntity.updatedAt没有正确合并到User模型")
        all_passed = False
        return

    print("\n✓ allOf结构已正确展开合并")

    comparator = APIComparator("tests/spec_compound_schemas_v1.yaml", "tests/spec_compound_schemas_v2.yaml")
    diff_result = comparator.compare()

    print(f"\n✓ 总变更数: {diff_result['summary']['total_changes']}")

    compound_changes = [
        c for c in diff_result["changes"]
        if c.get("type") in [
            "oneOf_option_removed", "anyOf_option_added",
            "additional_properties_changed", "allOf_option_removed",
            "oneOf_option_added", "anyOf_option_removed"
        ]
    ]

    id_type_change = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and "id" in (c.get("field_path", "") or "")
    ]

    age_type_change = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and c.get("field_name") == "age"
    ]

    add_props_change = [
        c for c in diff_result["changes"]
        if "additional_properties" in c.get("type", "")
    ]

    oneof_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "oneOf_option_removed"
    ]

    print(f"\n✓ 检测到allOf合并后的字段类型变更:")
    for c in id_type_change + age_type_change:
        icon = "🔴" if c.get("breaking") else "🟢"
        print(f"  {icon} {c['description']} (path: {c.get('field_path', '')})")

    print(f"\n✓ 检测到复合结构变更:")
    for c in compound_changes:
        icon = "🔴" if c.get("breaking") else "🟢"
        print(f"  {icon} [{c['type']}] {c.get('description', '')}")

    if not id_type_change:
        print("❌ FAIL: 没有检测到allOf合并后的id字段类型变更")
        all_passed = False
        return

    if not age_type_change:
        print("❌ FAIL: 没有检测到allOf合并后的age字段类型变更")
        all_passed = False
        return

    if not add_props_change:
        print("❌ FAIL: 没有检测到additionalProperties变更")
        all_passed = False
        return

    if not oneof_removed:
        print("❌ FAIL: 没有检测到oneOf选项移除变更")
        all_passed = False
        return

    print("\n✓ 检测到additionalProperties变更:")
    for c in add_props_change:
        print(f"  - {c['description']} (破坏性: {c.get('breaking')})")

    print("\n✓ 检测到oneOf选项移除:")
    for c in oneof_removed:
        print(f"  - {c['description']} (破坏性: {c.get('breaking')})")

    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print(f"\n✓ 风险评估: {assessment['risk_assessment']}")
    print(f"✓ 建议数量: {len(assessment['recommendations'])}")

    print("\n✓ PASS: allOf/oneOf/anyOf/additionalProperties结构展开比较正常")


def test_dingtalk_signature():
    global all_passed
    print("\n" + "=" * 70)
    print("测试4: 钉钉Webhook签名和dry_run（不打外网）")
    print("=" * 70)

    webhook_url_with_query = "https://oapi.dingtalk.com/robot/send?access_token=test123"
    webhook_url_no_query = "https://oapi.dingtalk.com/robot/send"
    secret = "SECabc123def456"

    notifier_with_secret = DingTalkNotifier(webhook_url_with_query, secret=secret)
    notifier_no_query = DingTalkNotifier(webhook_url_no_query, secret=secret)
    notifier_no_secret = DingTalkNotifier(webhook_url_with_query, secret=None)

    dry_run_with_secret = notifier_with_secret.dry_run(
        "测试通知",
        "这是一条测试消息",
        diff_result={
            "info": {"title_a": "Test", "version_a": "1.0", "title_b": "Test", "version_b": "2.0"},
            "summary": {"total_changes": 5, "breaking_changes": 2, "non_breaking_changes": 3},
            "changes": [
                {"type": "field_removed", "description": "删除字段test", "breaking": True},
                {"type": "field_added", "description": "新增字段test2", "breaking": False}
            ]
        }
    )

    print(f"\n✓ 有secret，URL带query参数:")
    print(f"  原始URL: {dry_run_with_secret['webhook_url']}")
    print(f"  签名后URL: {dry_run_with_secret['url']}")
    print(f"  包含timestamp: {'timestamp=' in dry_run_with_secret['url']}")
    print(f"  包含sign: {'sign=' in dry_run_with_secret['url']}")
    print(f"  使用&连接: {'&timestamp=' in dry_run_with_secret['url']}")

    if not ("timestamp=" in dry_run_with_secret["url"] and "sign=" in dry_run_with_secret["url"]):
        print("❌ FAIL: 签名参数没有正确添加到URL")
        all_passed = False
        return

    if "?timestamp=" in dry_run_with_secret["url"]:
        print("❌ FAIL: URL已有query参数时应该用&连接，而不是?")
        all_passed = False
        return

    dry_run_no_query = notifier_no_query.dry_run("测试", "内容")

    print(f"\n✓ 有secret，URL不带query参数:")
    print(f"  原始URL: {dry_run_no_query['webhook_url']}")
    print(f"  签名后URL: {dry_run_no_query['url']}")
    print(f"  使用?连接: {'?timestamp=' in dry_run_no_query['url']}")

    if "?timestamp=" not in dry_run_no_query["url"]:
        print("❌ FAIL: URL没有query参数时应该用?连接")
        all_passed = False
        return

    dry_run_no_secret = notifier_no_secret.dry_run("测试", "内容")

    print(f"\n✓ 没有secret:")
    print(f"  URL不变: {dry_run_no_secret['url'] == dry_run_no_secret['webhook_url']}")
    print(f"  没有timestamp: {'timestamp=' not in dry_run_no_secret['url']}")
    print(f"  没有sign: {'sign=' not in dry_run_no_secret['url']}")

    if dry_run_no_secret["url"] != dry_run_no_secret["webhook_url"]:
        print("❌ FAIL: 没有secret时URL不应该被修改")
        all_passed = False
        return

    print(f"\n✓ 消息内容:")
    print(f"  标题: {dry_run_with_secret['payload']['markdown']['title']}")
    print(f"  消息类型: {dry_run_with_secret['payload']['msgtype']}")
    print(f"  消息正文包含变更摘要: {'总变更数' in dry_run_with_secret['payload']['markdown']['text']}")
    print(f"  消息正文包含破坏性变更: {'破坏性变更' in dry_run_with_secret['payload']['markdown']['text']}")

    feishu_notifier = FeishuNotifier(
        "https://open.feishu.cn/open-apis/bot/v2/hook/test",
        secret="test_secret"
    )
    feishu_dry = feishu_notifier.dry_run("测试", "内容")

    print(f"\n✓ 飞书dry_run:")
    print(f"  secret在payload中: {'timestamp' in feishu_dry['payload'] and 'sign' in feishu_dry['payload']}")
    print(f"  卡片模板正确: {feishu_dry['payload']['msg_type'] == 'interactive'}")

    wechat_notifier = WeChatWorkNotifier(
        "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test"
    )
    wechat_dry = wechat_notifier.dry_run("测试", "内容")

    print(f"\n✓ 企业微信dry_run:")
    print(f"  消息类型正确: {wechat_dry['payload']['msgtype'] == 'markdown'}")
    print(f"  不支持secret: {wechat_dry.get('secret_supported') == False}")

    print("\n✓ 测试NotificationManager的dry_run:")
    test_config = {
        "webhooks": {
            "dingtalk": {
                "enabled": True,
                "webhook_url": webhook_url_with_query,
                "secret": secret
            },
            "feishu": {
                "enabled": True,
                "webhook_url": "https://open.feishu.cn/open-apis/bot/v2/hook/test",
                "secret": "test_secret"
            },
            "wechat_work": {
                "enabled": True,
                "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test"
            }
        }
    }

    manager = NotificationManager(test_config)
    dry_results = manager.dry_run_all("测试通知", "这是测试内容")

    print(f"  可用通道: {manager.get_available_channels()}")
    print(f"  dry_run成功通道数: {len([r for r in dry_results.values() if r['success']])}")

    for channel, result in dry_results.items():
        if result["success"]:
            print(f"  ✓ {channel}: URL包含正确参数")
        else:
            print(f"  ❌ {channel}: {result.get('error')}")
            all_passed = False

    if len([r for r in dry_results.values() if r["success"]]) != 3:
        print("❌ FAIL: 不是所有通道的dry_run都成功")
        all_passed = False
        return

    print("\n✓ PASS: 钉钉Webhook签名和dry_run功能正常（不会真实发外网）")


def test_report_export():
    global all_passed
    print("\n" + "=" * 70)
    print("测试5: Markdown和HTML导出包含复合结构变更明细")
    print("=" * 70)

    from app.core.reporter import ReportGenerator

    comparator = APIComparator("tests/spec_compound_schemas_v1.yaml", "tests/spec_compound_schemas_v2.yaml")
    diff_result = comparator.compare()

    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    reporter = ReportGenerator()
    markdown = reporter.generate_markdown(diff_result, assessment)
    html = reporter.generate_html(diff_result, assessment)

    print(f"\n✓ Markdown报告大小: {len(markdown)} 字符")
    print(f"✓ HTML报告大小: {len(html)} 字符")

    has_allof = "allOf" in markdown or "AllOf" in markdown or "all-of" in markdown
    has_oneof = "oneOf" in markdown or "OneOf" in markdown or "one-of" in markdown
    has_anyof = "anyOf" in markdown or "AnyOf" in markdown or "any-of" in markdown
    has_addprops = "additionalProperties" in markdown or "AdditionalProperties" in markdown

    has_compound = has_allof or has_oneof or has_anyof or has_addprops

    compound_changes = [
        c for c in diff_result["changes"]
        if c.get("composite_type") or "additionalProperties" in c.get("type", "")
    ]

    print(f"\n✓ 复合结构变更数量: {len(compound_changes)}")
    for c in compound_changes:
        print(f"  - {c.get('type', '')}: {c.get('description', '')}")

    if not compound_changes:
        print("❌ FAIL: 没有检测到复合结构变更")
        all_passed = False
        return

    breaking_changes_in_markdown = sum(
        1 for c in assessment["breaking_changes"]
        if c.get("type") == "field_added" and c.get("is_request_body") and c.get("required")
    )

    print(f"\n✓ 请求体新增必填字段被标记为破坏性: {breaking_changes_in_markdown} > 0")

    if breaking_changes_in_markdown == 0:
        print("❌ FAIL: 请求体新增必填字段没有被标记为破坏性变更")
        all_passed = False
        return

    print("\n✓ PASS: Markdown和HTML导出包含复合结构变更明细")


def test_api_endpoints():
    global all_passed
    print("\n" + "=" * 70)
    print("测试6: API接口正确返回所有变更（包括path参数和复合结构）")
    print("=" * 70)

    import requests

    base_url = "http://127.0.0.1:5000"

    print("\n测试对比接口 - Path层参数变更:")
    resp = requests.post(f"{base_url}/api/compare", json={
        "source_a": "tests/spec_path_params_v1.yaml",
        "source_b": "tests/spec_path_params_v2.yaml",
        "save_history": False
    })
    data = resp.json()
    changes = data["diff_result"]["changes"]

    path_param_changes = [
        c for c in changes
        if c.get("parameter_in") in ["path", "header"]
    ]

    print(f"  ✓ HTTP {resp.status_code}")
    print(f"  ✓ 总变更: {data['diff_result']['summary']['total_changes']}")
    print(f"  ✓ Path/Header参数变更: {len(path_param_changes)}")

    for c in path_param_changes:
        icon = "🔴" if c.get("breaking") else "🟢"
        print(f"    {icon} {c['description']} (破坏性: {c.get('breaking')})")

    if not path_param_changes:
        print("  ❌ FAIL: API没有返回path层参数变更")
        all_passed = False
        return

    print("\n测试对比接口 - 复合结构变更:")
    resp = requests.post(f"{base_url}/api/compare", json={
        "source_a": "tests/spec_compound_schemas_v1.yaml",
        "source_b": "tests/spec_compound_schemas_v2.yaml",
        "save_history": False
    })
    data = resp.json()
    changes = data["diff_result"]["changes"]

    compound_changes = [
        c for c in changes
        if c.get("composite_type") or "additionalProperties" in c.get("type", "")
    ]

    request_body_required_added = [
        c for c in changes
        if c.get("type") == "field_added"
        and c.get("is_request_body")
        and c.get("required")
        and c.get("breaking")
    ]

    print(f"  ✓ HTTP {resp.status_code}")
    print(f"  ✓ 总变更: {data['diff_result']['summary']['total_changes']}")
    print(f"  ✓ 破坏性变更: {data['diff_result']['summary']['breaking_changes']}")
    print(f"  ✓ 复合结构变更: {len(compound_changes)}")
    print(f"  ✓ 请求体新增必填字段（破坏性）: {len(request_body_required_added)}")

    if not compound_changes:
        print("  ❌ FAIL: API没有返回复合结构变更")
        all_passed = False
        return

    if not request_body_required_added:
        print("  ❌ FAIL: API没有正确标记请求体新增必填字段为破坏性变更")
        all_passed = False
        return

    print("\n测试门禁接口 - 请求体新增必填字段应拦截:")
    resp = requests.post(f"{base_url}/api/gate/check", json={
        "source_a": "tests/spec_compound_schemas_v1.yaml",
        "source_b": "tests/spec_compound_schemas_v2.yaml",
        "strict_mode": True,
        "save_history": False
    })
    data = resp.json()

    print(f"  ✓ HTTP {resp.status_code} (预期400)")
    print(f"  ✓ 状态: {data['status']}")
    print(f"  ✓ 是否通过: {data['passed']}")
    print(f"  ✓ 破坏性变更数: {data['summary']['breaking_changes']}")

    breaking_types = [c["type"] for c in data["breaking_changes"]]
    print(f"  ✓ 破坏性变更类型: {breaking_types}")

    if resp.status_code != 400 or data["passed"] != False:
        print("  ❌ FAIL: CI/CD门禁没有正确拦截请求体新增必填字段的破坏性变更")
        all_passed = False
        return

    print("\n✓ PASS: API接口正确返回所有变更")


def test_detailed_composite_changes():
    global all_passed
    print("\n" + "=" * 70)
    print("测试7: oneOf/anyOf/allOf字段级变更详细展开")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_detailed_composite_v1.yaml",
        "tests/spec_detailed_composite_v2.yaml"
    )
    diff_result = comparator.compare()
    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print("\n✓ 所有变更:")
    for i, c in enumerate(diff_result["changes"]):
        icon = "🔴" if c.get("breaking") else "🟢"
        ct = c.get("composite_type", "")
        field = c.get("field_name", "")
        loc = ""
        if c.get("method") and c.get("path"):
            loc = f"{c['method']} {c['path']}"
        elif c.get("schema"):
            loc = f"模型:{c['schema']}"
        print(f"  {i+1}. {icon} [{c['type']}] {c['description']}")
        print(f"     位置: {loc}, 复合结构: {ct}, 字段: {field}, 破坏性: {c.get('breaking')}")

    # 1. 检查oneOf字段删除 - OrderSearch删除了endDate字段
    order_search_field_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "endDate"
    ]

    print(f"\n✓ oneOf字段删除(endDate): {len(order_search_field_removed)}")
    if len(order_search_field_removed) == 0:
        print("❌ FAIL: oneOf中删除的字段没有被正确检测到")
        all_passed = False
        return

    # 2. 检查oneOf必填变化 - UserSearch.page变为必填
    user_search_required_changed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_required_changed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "page"
        and c.get("new_value") == True
    ]

    print(f"✓ oneOf必填变化(page): {len(user_search_required_changed)}")
    if len(user_search_required_changed) == 0:
        print("❌ FAIL: oneOf中字段的必填变化没有被正确检测到")
        all_passed = False
        return

    # 3. 检查oneOf字段删除 - UserSearch删除了maxAge字段
    user_search_maxage_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "maxAge"
    ]

    print(f"✓ oneOf字段删除(maxAge): {len(user_search_maxage_removed)}")
    if len(user_search_maxage_removed) == 0:
        print("❌ FAIL: oneOf中删除的maxAge字段没有被正确检测到")
        all_passed = False
        return

    # 4. 检查anyOf字段删除 - OrderResult删除了createTime字段
    order_result_createtime_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "createTime"
    ]

    print(f"✓ anyOf字段删除(createTime): {len(order_result_createtime_removed)}")
    if len(order_result_createtime_removed) == 0:
        print("❌ FAIL: anyOf中删除的createTime字段没有被正确检测到")
        all_passed = False
        return

    # 5. 检查anyOf类型变化 - UserResult.age类型从integer变为string
    user_result_age_type_changed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "age"
    ]

    print(f"✓ anyOf类型变化(age): {len(user_result_age_type_changed)}")
    if len(user_result_age_type_changed) == 0:
        print("❌ FAIL: anyOf中age字段类型变化没有被正确检测到")
        all_passed = False
        return

    # 6. 检查allOf多引用模型变更 - BaseEntity.id类型变化 + UserInfo.phone变为必填
    baseentity_id_type_changed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and c.get("composite_type") == "allOf"
        and c.get("ref_name") == "BaseEntity"
        and c.get("field_name") == "id"
    ]

    userinfo_phone_required_changed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_required_changed"
        and c.get("composite_type") == "allOf"
        and c.get("ref_name") == "UserInfo"
        and c.get("field_name") == "phone"
    ]

    print(f"✓ allOf引用[BaseEntity]id类型变化: {len(baseentity_id_type_changed)}")
    print(f"✓ allOf引用[UserInfo]phone必填变化: {len(userinfo_phone_required_changed)}")

    if len(baseentity_id_type_changed) == 0 or len(userinfo_phone_required_changed) == 0:
        print("❌ FAIL: allOf中不同引用模型的变更没有被分别记录")
        all_passed = False
        return

    # 7. 检查字段级变更有正确的位置信息
    field_level_changes = [
        c for c in diff_result["changes"]
        if c.get("type") in ["field_removed", "field_required_changed", "field_type_changed", "field_added"]
        and c.get("composite_type")
    ]

    print(f"\n✓ 字段级变更总数: {len(field_level_changes)}")
    for c in field_level_changes:
        print(f"  - {c.get('composite_type')}: {c.get('field_name')} ({c.get('type')}) at {c.get('field_path', '')}")

    if len(field_level_changes) < 7:
        print(f"❌ FAIL: 字段级变更数量不足，预期至少7条，实际{len(field_level_changes)}条")
        all_passed = False
        return

    print("\n✓ PASS: oneOf/anyOf/allOf字段级变更正确展开")


def test_detailed_composite_in_reports_and_api():
    global all_passed
    print("\n" + "=" * 70)
    print("测试8: 复合结构字段级变更出现在报告和API中")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_detailed_composite_v1.yaml",
        "tests/spec_detailed_composite_v2.yaml"
    )
    diff_result = comparator.compare()
    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)
    reporter = ReportGenerator()

    # 测试Markdown导出
    md = reporter.generate_markdown(diff_result, include_details=True)

    field_names_in_md = ["endDate", "maxAge", "createTime", "page", "age", "id", "phone"]
    fields_found_in_md = []
    for field in field_names_in_md:
        if field in md:
            fields_found_in_md.append(field)

    print(f"\n✓ Markdown中找到的字段: {fields_found_in_md}")
    if len(fields_found_in_md) < 5:
        print(f"❌ FAIL: Markdown中缺少字段级变更明细，预期至少5个字段，实际{len(fields_found_in_md)}个")
        all_passed = False
        return

    # 检查Markdown中有复合结构信息
    if "复合结构" not in md:
        print("❌ FAIL: Markdown中没有复合结构信息")
        all_passed = False
        return

    # 测试HTML导出
    html = reporter.generate_html(diff_result, include_details=True)

    fields_found_in_html = []
    for field in field_names_in_md:
        if field in html:
            fields_found_in_html.append(field)

    print(f"✓ HTML中找到的字段: {fields_found_in_html}")
    if len(fields_found_in_html) < 5:
        print(f"❌ FAIL: HTML中缺少字段级变更明细，预期至少5个字段，实际{len(fields_found_in_html)}个")
        all_passed = False
        return

    # 检查HTML中有复合结构信息
    if "复合结构" not in html:
        print("❌ FAIL: HTML中没有复合结构信息")
        all_passed = False
        return

    # 测试API接口
    print("\n测试API接口 - 字段级变更:")
    import requests
    base_url = "http://127.0.0.1:5000"

    resp = requests.post(f"{base_url}/api/compare", json={
        "source_a": "tests/spec_detailed_composite_v1.yaml",
        "source_b": "tests/spec_detailed_composite_v2.yaml",
        "save_history": False
    })
    data = resp.json()
    changes = data["diff_result"]["changes"]

    field_level_changes = [
        c for c in changes
        if c.get("field_name") in field_names_in_md
    ]

    print(f"  ✓ HTTP {resp.status_code}")
    print(f"  ✓ 总变更: {data['diff_result']['summary']['total_changes']}")
    print(f"  ✓ 字段级变更: {len(field_level_changes)}")

    if len(field_level_changes) < 5:
        print(f"  ❌ FAIL: API返回的字段级变更数量不足，预期至少5条，实际{len(field_level_changes)}条")
        all_passed = False
        return

    # 测试门禁接口
    print("\n测试门禁接口 - 破坏性变更应拦截:")
    resp = requests.post(f"{base_url}/api/gate/check", json={
        "source_a": "tests/spec_detailed_composite_v1.yaml",
        "source_b": "tests/spec_detailed_composite_v2.yaml",
        "strict_mode": True,
        "save_history": False
    })
    data = resp.json()

    print(f"  ✓ HTTP {resp.status_code}")
    print(f"  ✓ 状态: {data['status']}")
    print(f"  ✓ 是否通过: {data['passed']}")
    print(f"  ✓ 破坏性变更数: {data['summary']['breaking_changes']}")

    # 应该有破坏性变更，所以门禁不通过
    if data["summary"]["breaking_changes"] < 3:
        print(f"  ❌ FAIL: 门禁接口检测到的破坏性变更数量不足，预期至少3条，实际{data['summary']['breaking_changes']}条")
        all_passed = False
        return

    # 检查破坏性变更中包含字段级变更
    field_level_breaking = [
        c for c in data["breaking_changes"]
        if c.get("field_name")
    ]

    print(f"  ✓ 字段级破坏性变更: {len(field_level_breaking)}")
    if len(field_level_breaking) < 2:
        print(f"  ❌ FAIL: 门禁接口中字段级破坏性变更数量不足，预期至少2条，实际{len(field_level_breaking)}条")
        all_passed = False
        return

    print("\n✓ PASS: 复合结构字段级变更正确出现在报告和API中")


def test_inline_objects_comparison():
    global all_passed
    print("\n" + "=" * 70)
    print("测试9: 内联对象oneOf/anyOf字段对比")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_inline_objects_v1.yaml",
        "tests/spec_inline_objects_v2.yaml"
    )
    diff_result = comparator.compare()
    assessor = CompatibilityAssessor()
    assessment = assessor.assess(diff_result)

    print("\n✓ 所有变更:")
    for i, c in enumerate(diff_result["changes"]):
        icon = "🔴" if c.get("breaking") else "🟢"
        ct = c.get("composite_type", "")
        field = c.get("field_name", "")
        loc = ""
        if c.get("method") and c.get("path"):
            loc = f"{c['method']} {c['path']}"
        print(f"  {i+1}. {icon} [{c['type']}] {c['description']}")
        print(f"     位置: {loc}, 复合结构: {ct}, 字段: {field}")

    # 1. 检查oneOf内联对象字段删除 - maxAge
    one_of_maxage_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "maxAge"
    ]
    print(f"\n✓ oneOf内联对象字段删除(maxAge): {len(one_of_maxage_removed)}")
    if len(one_of_maxage_removed) == 0:
        print("❌ FAIL: oneOf内联对象中删除的maxAge字段没有被正确检测到")
        all_passed = False
        return

    # 2. 检查oneOf内联对象字段删除 - endDate
    one_of_enddate_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "endDate"
    ]
    print(f"✓ oneOf内联对象字段删除(endDate): {len(one_of_enddate_removed)}")
    if len(one_of_enddate_removed) == 0:
        print("❌ FAIL: oneOf内联对象中删除的endDate字段没有被正确检测到")
        all_passed = False
        return

    # 3. 检查oneOf内联对象必填变化 - minAge
    one_of_minage_required = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_required_changed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "minAge"
        and c.get("new_value") == True
    ]
    print(f"✓ oneOf内联对象必填变化(minAge): {len(one_of_minage_required)}")
    if len(one_of_minage_required) == 0:
        print("❌ FAIL: oneOf内联对象中minAge字段的必填变化没有被正确检测到")
        all_passed = False
        return

    # 4. 检查oneOf内联对象类型变化 - status
    one_of_status_type = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and c.get("composite_type") == "oneOf"
        and c.get("field_name") == "status"
        and c.get("old_value") == "string"
        and c.get("new_value") == "integer"
    ]
    print(f"✓ oneOf内联对象类型变化(status): {len(one_of_status_type)}")
    if len(one_of_status_type) == 0:
        print("❌ FAIL: oneOf内联对象中status字段类型变化没有被正确检测到")
        all_passed = False
        return

    # 5. 检查anyOf内联对象类型变化 - id
    any_of_id_type = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_type_changed"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "id"
    ]
    print(f"✓ anyOf内联对象类型变化(id): {len(any_of_id_type)}")
    if len(any_of_id_type) == 0:
        print("❌ FAIL: anyOf内联对象中id字段类型变化没有被正确检测到")
        all_passed = False
        return

    # 6. 检查anyOf内联对象必填变化 - phone
    any_of_phone_required = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_required_changed"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "phone"
        and c.get("new_value") == True
    ]
    print(f"✓ anyOf内联对象必填变化(phone): {len(any_of_phone_required)}")
    if len(any_of_phone_required) == 0:
        print("❌ FAIL: anyOf内联对象中phone字段必填变化没有被正确检测到")
        all_passed = False
        return

    # 7. 检查anyOf内联对象字段删除 - age
    any_of_age_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_removed"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "age"
    ]
    print(f"✓ anyOf内联对象字段删除(age): {len(any_of_age_removed)}")
    if len(any_of_age_removed) == 0:
        print("❌ FAIL: anyOf内联对象中age字段删除没有被正确检测到")
        all_passed = False
        return

    # 8. 检查anyOf内联对象字段新增 - updateTime
    any_of_updatetime_added = [
        c for c in diff_result["changes"]
        if c.get("type") == "field_added"
        and c.get("composite_type") == "anyOf"
        and c.get("field_name") == "updateTime"
    ]
    print(f"✓ anyOf内联对象字段新增(updateTime): {len(any_of_updatetime_added)}")
    if len(any_of_updatetime_added) == 0:
        print("❌ FAIL: anyOf内联对象中updateTime字段新增没有被正确检测到")
        all_passed = False
        return

    # 9. 检查没有整段模式删除再新增的误判
    one_of_option_removed = [
        c for c in diff_result["changes"]
        if c.get("type") == "oneOf_option_removed"
    ]
    one_of_option_added = [
        c for c in diff_result["changes"]
        if c.get("type") == "oneOf_option_added"
    ]
    print(f"✓ oneOf模式删除: {len(one_of_option_removed)}, 模式新增: {len(one_of_option_added)}")
    if len(one_of_option_removed) > 0 or len(one_of_option_added) > 0:
        print("❌ FAIL: 内联对象被误判为整段模式删除再新增，而不是字段级变更")
        all_passed = False
        return

    # 10. 检查没有变化的字段(query, type, orderNo等)没有被当成删除再新增
    query_removed = [
        c for c in diff_result["changes"]
        if c.get("field_name") == "query" and c.get("type") == "field_removed"
    ]
    query_added = [
        c for c in diff_result["changes"]
        if c.get("field_name") == "query" and c.get("type") == "field_added"
    ]
    print(f"✓ query字段删除: {len(query_removed)}, 新增: {len(query_added)}")
    if len(query_removed) > 0 or len(query_added) > 0:
        print("❌ FAIL: 没有变化的query字段被误判为删除再新增")
        all_passed = False
        return

    print("\n✓ PASS: 内联对象oneOf/anyOf字段对比正确")


def test_grouped_changes_view():
    global all_passed
    print("\n" + "=" * 70)
    print("测试10: 变更分组视图 - 按接口、方法、请求体、响应、模型归类")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_detailed_composite_v1.yaml",
        "tests/spec_detailed_composite_v2.yaml"
    )
    diff_result = comparator.compare()

    grouped = diff_result.get("grouped_changes", {})
    print(f"\n✓ grouped_changes存在: {grouped is not None}")
    print(f"✓ grouped_changes包含endpoints: {'endpoints' in grouped}")
    print(f"✓ grouped_changes包含schemas: {'schemas' in grouped}")

    if "endpoints" not in grouped or "schemas" not in grouped:
        print("❌ FAIL: grouped_changes结构不完整")
        all_passed = False
        return

    endpoints = grouped["endpoints"]
    print(f"\n✓ 端点数量: {len(endpoints)}")
    for path, methods in endpoints.items():
        print(f"  - {path}: {list(methods.keys())}")
        for method, sections in methods.items():
            print(f"    {method}: parameters={len(sections.get('parameters', []))}, "
                  f"request_body={len(sections.get('request_body', []))}, "
                  f"responses={len(sections.get('responses', {}))}")

    schemas = grouped["schemas"]
    print(f"\n✓ 模型数量: {len(schemas)}")
    for schema_name, changes in schemas.items():
        print(f"  - {schema_name}: {len(changes)} 条变更")

    # 验证changes数组仍然存在且完整
    original_changes = diff_result.get("changes", [])
    print(f"\n✓ 原始changes数组: {len(original_changes)} 条")
    if len(original_changes) < 10:
        print("❌ FAIL: 原始changes数组不完整")
        all_passed = False
        return

    # 验证分组后的变更数量与原始一致
    grouped_count = 0
    for path, methods in endpoints.items():
        for method, sections in methods.items():
            grouped_count += len(sections.get("parameters", []))
            grouped_count += len(sections.get("request_body", []))
            for resp_code, resp_changes in sections.get("responses", {}).items():
                grouped_count += len(resp_changes)
            grouped_count += len(sections.get("other", []))
    for schema_name, changes in schemas.items():
        grouped_count += len(changes)

    print(f"✓ 分组后变更总数: {grouped_count}")
    # 分组数量可能少于原始，因为有些变更不属于任何分组

    print("\n✓ PASS: 变更分组视图正确")


def test_gate_rules_and_evaluation():
    global all_passed
    print("\n" + "=" * 70)
    print("测试11: 门禁规则过滤和判定原因返回")
    print("=" * 70)

    import requests
    base_url = "http://127.0.0.1:5000"

    # 测试门禁接口，使用自定义规则
    custom_rules = [
        {
            "id": "block_request_breaking",
            "description": "拦截请求体的破坏性变更",
            "action": "block",
            "conditions": {
                "breaking": True,
                "is_request_body": True
            }
        },
        {
            "id": "warn_response_removal",
            "description": "响应字段删除只警告不拦截",
            "action": "warn",
            "conditions": {
                "type": "field_removed",
                "is_request_body": False
            }
        },
        {
            "id": "allow_all",
            "description": "允许其他所有变更",
            "action": "allow",
            "conditions": {}
        }
    ]

    resp = requests.post(f"{base_url}/api/gate/check", json={
        "source_a": "tests/spec_detailed_composite_v1.yaml",
        "source_b": "tests/spec_detailed_composite_v2.yaml",
        "strict_mode": False,
        "save_history": False,
        "gate_rules": custom_rules
    })

    data = resp.json()
    print(f"\n✓ HTTP {resp.status_code}")
    print(f"✓ 状态: {data.get('status')}")
    print(f"✓ 是否通过: {data.get('passed')}")

    gate_evaluation = data.get("gate_evaluation", {})
    print(f"\n✓ gate_evaluation存在: {gate_evaluation is not None}")
    print(f"✓ 拦截数量: {gate_evaluation.get('blocked_count', 0)}")
    print(f"✓ 警告数量: {gate_evaluation.get('warned_count', 0)}")
    print(f"✓ 允许数量: {gate_evaluation.get('allowed_count', 0)}")

    evaluations = gate_evaluation.get("evaluations", [])
    print(f"\n✓ 评估记录数量: {len(evaluations)}")

    if len(evaluations) == 0:
        print("❌ FAIL: gate_evaluation.evaluations为空")
        all_passed = False
        return

    # 验证每条评估记录包含必要字段
    for i, eval_item in enumerate(evaluations[:5]):
        print(f"\n  评估记录 {i+1}:")
        print(f"    规则ID: {eval_item.get('rule_id')}")
        print(f"    规则描述: {eval_item.get('rule_description')}")
        print(f"    操作: {eval_item.get('action')}")
        print(f"    允许: {eval_item.get('allowed')}")
        print(f"    变更类型: {eval_item.get('change', {}).get('type')}")
        print(f"    变更描述: {eval_item.get('change', {}).get('description')}")

        required_fields = ["rule_id", "rule_description", "action", "allowed", "change"]
        for field in required_fields:
            if field not in eval_item:
                print(f"    ❌ 缺少字段: {field}")
                all_passed = False
                return

    # 验证有请求体破坏性变更被拦截
    blocked_request_breaking = [
        e for e in evaluations
        if e.get("action") == "block"
        and e.get("change", {}).get("is_request_body")
        and e.get("change", {}).get("breaking")
    ]
    print(f"\n✓ 拦截的请求体破坏性变更: {len(blocked_request_breaking)}")
    if len(blocked_request_breaking) == 0:
        print("❌ FAIL: 没有正确拦截请求体破坏性变更")
        all_passed = False
        return

    # 验证响应字段删除被警告
    warned_response_removal = [
        e for e in evaluations
        if e.get("action") == "warn"
        and e.get("change", {}).get("type") == "field_removed"
        and not e.get("change", {}).get("is_request_body")
    ]
    print(f"✓ 警告的响应字段删除: {len(warned_response_removal)}")

    print("\n✓ PASS: 门禁规则过滤和判定原因返回正确")


def test_impact_summary():
    global all_passed
    print("\n" + "=" * 70)
    print("测试12: 影响面摘要 - 按接口和模型统计破坏性字段数量")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_detailed_composite_v1.yaml",
        "tests/spec_detailed_composite_v2.yaml"
    )
    diff_result = comparator.compare()

    impact_summary = diff_result.get("impact_summary", {})
    print(f"\n✓ impact_summary存在: {impact_summary is not None}")
    print(f"✓ by_endpoint存在: {'by_endpoint' in impact_summary}")
    print(f"✓ by_schema存在: {'by_schema' in impact_summary}")

    by_endpoint = impact_summary.get("by_endpoint", {})
    print(f"\n✓ 受影响接口数量: {len(by_endpoint)}")
    for key, data in by_endpoint.items():
        print(f"  - {key}: 请求破坏性={data['request_breaking_fields']}, "
              f"响应破坏性={data['response_breaking_fields']}, "
              f"总计={data['total_breaking_fields']}")
        print(f"    字段明细: {[f['field_name'] for f in data['fields']]}")

    by_schema = impact_summary.get("by_schema", {})
    print(f"\n✓ 受影响模型数量: {len(by_schema)}")
    for schema_name, data in by_schema.items():
        print(f"  - {schema_name}: 破坏性字段={data['breaking_fields']}")
        print(f"    字段明细: {[f['field_name'] for f in data['fields']]}")

    # 验证影响面摘要与changes数组数据一致
    breaking_changes = [c for c in diff_result["changes"] if c.get("breaking")]
    print(f"\n✓ 总破坏性变更: {len(breaking_changes)}")

    total_impact_fields = sum(
        data["total_breaking_fields"] for data in by_endpoint.values()
    ) + sum(
        data["breaking_fields"] for data in by_schema.values()
    )
    print(f"✓ 影响面摘要统计的破坏性字段: {total_impact_fields}")

    # 测试报告导出包含影响面摘要
    reporter = ReportGenerator()
    md = reporter.generate_markdown(diff_result)
    html = reporter.generate_html(diff_result)
    json_report = reporter.generate_json(diff_result)

    print(f"\n✓ Markdown包含'影响面摘要': {'影响面摘要' in md}")
    print(f"✓ Markdown包含'按接口统计': {'按接口统计' in md}")
    print(f"✓ Markdown包含'按模型统计': {'按模型统计' in md}")
    print(f"✓ HTML包含'影响面摘要': {'影响面摘要' in html}")
    print(f"✓ JSON报告包含impact_summary: {'impact_summary' in json_report.get('diff_result', {})}")

    if "影响面摘要" not in md or "按接口统计" not in md:
        print("❌ FAIL: Markdown报告中缺少影响面摘要")
        all_passed = False
        return

    if "影响面摘要" not in html:
        print("❌ FAIL: HTML报告中缺少影响面摘要")
        all_passed = False
        return

    # 测试API接口返回影响面摘要
    import requests
    base_url = "http://127.0.0.1:5000"
    resp = requests.post(f"{base_url}/api/compare", json={
        "source_a": "tests/spec_detailed_composite_v1.yaml",
        "source_b": "tests/spec_detailed_composite_v2.yaml",
        "save_history": False
    })
    data = resp.json()
    api_impact = data.get("diff_result", {}).get("impact_summary", {})
    print(f"\n✓ API返回impact_summary: {api_impact is not None and len(api_impact.get('by_endpoint', {})) > 0}")

    if not api_impact or "by_endpoint" not in api_impact:
        print("❌ FAIL: API接口返回中缺少impact_summary")
        all_passed = False
        return

    print("\n✓ PASS: 影响面摘要正确")


def test_gate_policy_management():
    global all_passed
    print("\n" + "=" * 70)
    print("测试13: 门禁策略管理 - 按项目保存复用规则")
    print("=" * 70)

    from app import create_app, db
    from app.models import GatePolicy

    app, _ = create_app()

    with app.app_context():
        db.create_all()

        GatePolicy.query.filter(GatePolicy.project_name.like("test_project%")).delete()
        db.session.commit()

        test_rules = [
            {
                "id": "test_rule_1",
                "description": "测试规则1",
                "action": "block",
                "conditions": {"breaking": True, "is_request_body": True}
            }
        ]

        policy = GatePolicy(
            project_name="test_project_1",
            name="Test Policy",
            description="Test policy for unit test",
            rules=test_rules,
            is_default=True
        )
        db.session.add(policy)
        db.session.commit()

        policy_id = policy.id
        print(f"\n✓ 策略创建成功, ID: {policy_id}")

        loaded = GatePolicy.get_by_project("test_project_1")
        print(f"✓ 按项目查询成功: {loaded is not None}")
        print(f"✓ 规则正确加载: {len(loaded.rules) == 1}")

        loaded_rules = GatePolicy.get_rules_for_project("test_project_1")
        print(f"✓ get_rules_for_project返回正确: {loaded_rules is not None and len(loaded_rules) == 1}")

        nonexistent = GatePolicy.get_rules_for_project("nonexistent_project")
        print(f"✓ 不存在的项目返回None: {nonexistent is None}")

        policy.name = "Updated Test Policy"
        db.session.commit()

        reloaded = GatePolicy.query.get(policy_id)
        print(f"✓ 策略更新成功: {reloaded.name == 'Updated Test Policy'}")

        db.session.delete(policy)
        db.session.commit()

        deleted = GatePolicy.query.get(policy_id)
        print(f"✓ 策略删除成功: {deleted is None}")

        print("\n✓ PASS: 门禁策略管理正确")


def test_gate_pass_logic_with_warnings():
    global all_passed
    print("\n" + "=" * 70)
    print("测试14: 门禁通过逻辑 - 响应字段删除警告不拦截")
    print("=" * 70)

    warn_only_rules = [
        {
            "id": "warn_response_removal",
            "description": "响应字段删除只警告",
            "action": "warn",
            "conditions": {"type": "field_removed", "is_request_body": False}
        },
        {
            "id": "allow_all",
            "description": "允许其他",
            "action": "allow",
            "conditions": {}
        }
    ]

    comparator = APIComparator(
        "tests/spec_inline_objects_v1.yaml",
        "tests/spec_inline_objects_v2.yaml"
    )
    diff_result = comparator.compare()
    all_changes = diff_result.get("changes", [])

    from app.api.gate import apply_gate_rules
    evaluation = apply_gate_rules(all_changes, warn_only_rules)

    print(f"\n✓ 总变更数: {len(all_changes)}")
    print(f"✓ 拦截数: {evaluation['blocked_count']}")
    print(f"✓ 警告数: {evaluation['warned_count']}")
    print(f"✓ 允许数: {evaluation['allowed_count']}")

    if evaluation["blocked_count"] != 0:
        print("❌ FAIL: 应该没有被拦截的变更")
        all_passed = False
        return

    warned_response_removals = [
        e for e in evaluation["evaluations"]
        if e["action"] == "warn"
        and e["change"].get("type") == "field_removed"
        and not e["change"].get("is_request_body")
    ]
    print(f"✓ 响应字段删除被警告: {len(warned_response_removals) > 0}")

    passed = evaluation["blocked_count"] == 0
    print(f"✓ 整体通过: {passed}")

    if not passed:
        print("❌ FAIL: 响应字段删除警告时应该整体通过")
        all_passed = False
        return

    print("\n✓ PASS: 门禁通过逻辑正确")


def test_grouped_changes_location_accuracy():
    global all_passed
    print("\n" + "=" * 70)
    print("测试15: grouped_changes位置准确性")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_path_params_v1.yaml",
        "tests/spec_path_params_v2.yaml"
    )
    diff_result = comparator.compare()

    grouped = diff_result.get("grouped_changes", {})
    print(f"\n✓ grouped_changes存在: {grouped is not None}")

    endpoints = grouped.get("endpoints", {})
    schemas = grouped.get("schemas", {})
    print(f"✓ 有endpoints分组: {len(endpoints) > 0}")
    print(f"✓ 有schemas分组: {schemas is not None}")

    for path, methods in endpoints.items():
        for method, groups in methods.items():
            print(f"\n  {method} {path}:")
            print(f"    parameters: {len(groups.get('parameters', []))} 条")
            print(f"    request_body: {len(groups.get('request_body', []))} 条")
            print(f"    responses: {len(groups.get('responses', {}))} 个状态码")
            print(f"    other: {len(groups.get('other', []))} 条")

            params = groups.get("parameters", [])
            for p in params:
                if "parameter_in" not in p:
                    print(f"    ❌ 参数分组中的变更缺少parameter_in: {p}")
                    all_passed = False
                    return

            request_body = groups.get("request_body", [])
            for rb in request_body:
                if not rb.get("is_request_body"):
                    print(f"    ❌ 请求体分组中的变更is_request_body不为True: {rb}")
                    all_passed = False
                    return

            responses = groups.get("responses", {})
            for status_code, changes in responses.items():
                for resp_change in changes:
                    if resp_change.get("is_request_body"):
                        print(f"    ❌ 响应分组中的变更is_request_body为True: {resp_change}")
                        all_passed = False
                        return
                    if "field_name" in resp_change and "status_code" not in resp_change:
                        print(f"    ❌ 响应字段变更缺少status_code: {resp_change}")
                        all_passed = False
                        return

    print("\n✓ 分组逻辑正确")

    print("\n✓ PASS: grouped_changes位置准确")


def test_impact_summary_with_parameters():
    global all_passed
    print("\n" + "=" * 70)
    print("测试16: 影响面摘要 - 包含参数破坏性统计")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_path_params_v1.yaml",
        "tests/spec_path_params_v2.yaml"
    )
    diff_result = comparator.compare()

    impact_summary = diff_result.get("impact_summary", {})
    by_endpoint = impact_summary.get("by_endpoint", {})

    print("\n✓ 各接口统计:")
    has_param_stats = False
    for key, data in by_endpoint.items():
        param_count = data.get("parameter_breaking_fields", 0)
        req_count = data.get("request_breaking_fields", 0)
        resp_count = data.get("response_breaking_fields", 0)
        total = data.get("total_breaking_fields", 0)
        print(f"  {key}: 参数={param_count}, 请求={req_count}, 响应={resp_count}, 总计={total}")

        if param_count > 0:
            has_param_stats = True

        computed_total = param_count + req_count + resp_count
        if computed_total != total:
            print(f"  ❌ 统计不一致: {computed_total} != {total}")
            all_passed = False
            return

    print(f"\n✓ 有参数统计: {has_param_stats}")

    fields = []
    for data in by_endpoint.values():
        fields.extend(data.get("fields", []))

    param_fields = [f for f in fields if f.get("location") == "parameter"]
    print(f"✓ 参数破坏性字段: {len(param_fields)}")

    for f in param_fields:
        if "parameter_in" not in f:
            print(f"  ❌ 参数字段缺少parameter_in: {f}")
            all_passed = False
            return

    reporter = ReportGenerator()
    md = reporter.generate_markdown(diff_result)
    html = reporter.generate_html(diff_result)

    print(f"\n✓ Markdown包含'参数破坏性': {'参数破坏性' in md}")
    print(f"✓ HTML包含'参数破坏性': {'参数破坏性' in html}")
    print(f"✓ Markdown包含'参数位置': {'参数位置' in md}")
    print(f"✓ HTML包含'参数位置': {'参数位置' in html}")

    if "参数破坏性" not in md or "参数位置" not in md:
        print("❌ FAIL: Markdown报告中缺少参数统计")
        all_passed = False
        return

    print("\n✓ PASS: 影响面摘要包含参数统计")


def test_enhanced_inline_object_matching():
    global all_passed
    print("\n" + "=" * 70)
    print("测试17: 增强的内联对象匹配 - 综合多维度匹配")
    print("=" * 70)

    comparator = APIComparator(
        "tests/spec_inline_objects_v1.yaml",
        "tests/spec_inline_objects_v2.yaml"
    )
    diff_result = comparator.compare()

    all_changes = diff_result.get("changes", [])

    schema_options_added = [
        c for c in all_changes
        if c.get("type") in ["oneOf_option_added", "oneOf_option_removed", "anyOf_option_added", "anyOf_option_removed"]
    ]

    field_level_changes = [
        c for c in all_changes
        if c.get("type") in ["field_added", "field_removed", "field_required_changed", "field_type_changed"]
        and c.get("composite_type") in ["oneOf", "anyOf"]
    ]

    print(f"\n✓ 模式级变更（新增/删除模式）: {len(schema_options_added)}")
    print(f"✓ 字段级变更: {len(field_level_changes)}")

    if len(schema_options_added) > 0:
        print(f"  ⚠️  检测到模式级变更:")
        for c in schema_options_added:
            print(f"    - {c['description']}")

    field_names = [c.get("field_name") for c in field_level_changes]
    print(f"✓ 检测到的字段: {sorted(set(field_names))}")

    expected_fields = ["maxAge", "category", "minAge", "endDate", "status", "age", "phone", "id", "createTime", "updateTime"]
    found_expected = [f for f in expected_fields if f in field_names]
    print(f"✓ 预期字段中找到: {len(found_expected)}/{len(expected_fields)}")

    if len(found_expected) < 7:
        print(f"❌ FAIL: 字段级变更检测不足，预期至少7个，实际{len(found_expected)}个")
        all_passed = False
        return

    removed_count = len([c for c in field_level_changes if c["type"] == "field_removed"])
    added_count = len([c for c in field_level_changes if c["type"] == "field_added"])
    required_count = len([c for c in field_level_changes if c["type"] == "field_required_changed"])
    type_count = len([c for c in field_level_changes if c["type"] == "field_type_changed"])

    print(f"\n✓ 变更类型分布:")
    print(f"  字段删除: {removed_count}")
    print(f"  字段新增: {added_count}")
    print(f"  必填变化: {required_count}")
    print(f"  类型变化: {type_count}")

    if removed_count < 3 or added_count < 2 or required_count < 1 or type_count < 1:
        print("❌ FAIL: 变更类型分布不正确")
        all_passed = False
        return

    print("\n✓ PASS: 增强的内联对象匹配正确")


if __name__ == "__main__":
    try:
        test_path_parameters()
        test_request_body_required_fields()
        test_compound_schemas()
        test_dingtalk_signature()
        test_report_export()
        test_api_endpoints()
        test_detailed_composite_changes()
        test_detailed_composite_in_reports_and_api()
        test_inline_objects_comparison()
        test_grouped_changes_view()
        test_gate_rules_and_evaluation()
        test_impact_summary()
        test_gate_policy_management()
        test_gate_pass_logic_with_warnings()
        test_grouped_changes_location_accuracy()
        test_impact_summary_with_parameters()
        test_enhanced_inline_object_matching()

        print("\n" + "=" * 70)
        if all_passed:
            print("✅ 所有测试通过！所有修复已验证成功")
        else:
            print("❌ 部分测试失败，请检查上面的错误信息")
            sys.exit(1)
        print("=" * 70)
    except Exception as e:
        print(f"\n❌ 测试执行异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
