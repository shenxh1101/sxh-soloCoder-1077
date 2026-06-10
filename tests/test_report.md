# API 差异对比报告

**生成时间**: 2026-06-10 09:37:00

**基准版本**: User API v1.0.0
**对比版本**: User API v2.0.0

## 概览

| 指标 | 数量 |
|------|------|
| 总变更数 | 32 |
| 破坏性变更 | 7 |
| 非破坏性变更 | 25 |
| 新增接口 | 2 |
| 删除接口 | 0 |
| 修改接口 | 4 |
| 新增模型 | 1 |
| 删除模型 | 0 |
| 修改模型 | 3 |

## 影响面摘要

### 按接口统计

| 接口 | 参数破坏性 | 请求破坏性 | 响应破坏性 | 总计 |
|------|-----------|-----------|-----------|------|
| `POST` /users | 0 | 1 | 1 | 2 |
| `GET` /users | 1 | 0 | 1 | 2 |
| `GET` /users/{id} | 0 | 0 | 1 | 1 |
| `PUT` /users/{id} | 0 | 0 | 1 | 1 |

#### `POST` /users

| 字段 | 类型 | 位置 | 参数位置 | 严重程度 | 描述 |
|------|------|------|---------|---------|------|
| `phone` | field_added | request | - | major | 新增必填字段: phone（请求体新增必填字段，可能导致现有请求失败） |
| `age` | field_type_changed | response | - | major | 字段类型变更: integer -> string |

#### `GET` /users

| 字段 | 类型 | 位置 | 参数位置 | 严重程度 | 描述 |
|------|------|------|---------|---------|------|
| `page` | parameter_required_changed | parameter | query | major | 参数page变为必填 |
| `age` | field_type_changed | response | - | major | 字段类型变更: integer -> string |

#### `GET` /users/{id}

| 字段 | 类型 | 位置 | 参数位置 | 严重程度 | 描述 |
|------|------|------|---------|---------|------|
| `age` | field_type_changed | response | - | major | 字段类型变更: integer -> string |

#### `PUT` /users/{id}

| 字段 | 类型 | 位置 | 参数位置 | 严重程度 | 描述 |
|------|------|------|---------|---------|------|
| `age` | field_type_changed | response | - | major | 字段类型变更: integer -> string |

### 按模型统计

| 模型 | 破坏性字段数 |
|------|-------------|
| `User` | 1 |

#### 模型: `User`

| 字段 | 类型 | 严重程度 | 描述 |
|------|------|---------|------|
| `age` | field_type_changed | major | 字段类型变更: integer -> string |

## 风险评估

⚠️ **高风险：检测到 7 个重要破坏性变更，可能影响多个客户端，建议分阶段发布或提供迁移指南。**

## 建议

- 新增必填参数或字段时，建议设置默认值或在新版本中逐步推进。
- 字段类型变更时，建议同时兼容旧类型，或提供版本化的API。
- 建议在CI/CD流程中增加API兼容性检查门禁。
- 破坏性变更建议升级主版本号（遵循语义化版本规范）。

## 🔴 破坏性变更

### 🟠 字段类型变更: integer -> string

**位置**: `GET` /users/{id}
**类型**: field_type_changed
**影响**: 字段类型变更可能导致解析错误

### 🟠 字段类型变更: integer -> string

**位置**: `PUT` /users/{id}
**类型**: field_type_changed
**影响**: 字段类型变更可能导致解析错误

### 🟠 新增必填字段: phone（请求体新增必填字段，可能导致现有请求失败）

**位置**: `POST` /users
**类型**: field_added
**影响**: 请求体新增必填字段会导致缺少该字段的现有请求失败

### 🟠 字段类型变更: integer -> string

**位置**: `POST` /users
**类型**: field_type_changed
**影响**: 字段类型变更可能导致解析错误

### 🟠 参数page变为必填

**位置**: `GET` /users
**类型**: parameter_required_changed
**影响**: 新增必填参数会导致现有调用失败

### 🟠 字段类型变更: integer -> string

**位置**: `GET` /users
**类型**: field_type_changed
**影响**: 字段类型变更可能导致解析错误

### 🟠 字段类型变更: integer -> string

**位置**: 模型: `User`
**类型**: field_type_changed
**影响**: 字段类型变更可能导致解析错误


## 🟢 非破坏性变更

### 🟡 新增接口: GET /users/{id}/roles

**位置**: `GET` /users/{id}/roles
**类型**: endpoint_added
**影响**: 新增接口不影响现有客户端

### 🟡 新增接口: DELETE /users/{id}

**位置**: `DELETE` /users/{id}
**类型**: endpoint_added
**影响**: 新增接口不影响现有客户端

### 🟡 新增必填字段: status

**位置**: `GET` /users/{id}
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增可选字段: phone

**位置**: `GET` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: updatedAt

**位置**: `GET` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: status

**位置**: `PUT` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: phone

**位置**: `PUT` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增必填字段: status

**位置**: `PUT` /users/{id}
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增可选字段: phone

**位置**: `PUT` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: updatedAt

**位置**: `PUT` /users/{id}
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增必填字段: status

**位置**: `POST` /users
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增可选字段: phone

**位置**: `POST` /users
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: updatedAt

**位置**: `POST` /users
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选query参数: status

**位置**: `GET` /users
**类型**: parameter_added
**影响**: 新增可选参数不影响现有客户端

### 🟡 新增响应状态码: 400

**位置**: `GET` /users
**类型**: response_status_added
**影响**: 新增状态码不影响现有客户端

### 🟡 新增必填字段: status

**位置**: `GET` /users
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增可选字段: phone

**位置**: `GET` /users
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: updatedAt

**位置**: `GET` /users
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增数据模型: Role

**位置**: 模型: `Role`
**类型**: schema_added
**影响**: 新增模型不影响现有客户端

### 🟡 新增必填字段: phone

**位置**: 模型: `UserCreate`
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增必填字段: status

**位置**: 模型: `User`
**类型**: field_added
**影响**: 响应模型新增必填字段不影响现有客户端（客户端会忽略多余字段）

### 🟡 新增可选字段: phone

**位置**: 模型: `User`
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: updatedAt

**位置**: 模型: `User`
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: status

**位置**: 模型: `UserUpdate`
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端

### 🟡 新增可选字段: phone

**位置**: 模型: `UserUpdate`
**类型**: field_added
**影响**: 新增可选字段不影响现有客户端


## 新增接口

- `GET` /users/{id}/roles
- `DELETE` /users/{id}
