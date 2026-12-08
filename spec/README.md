# OTT 协议规范（spec/）

本目录是 OTT 协议的**规范性**部分：与实现无关，任何语言、任何客户端都应以此为准。
仓库根目录的 `ott_adapter/` 是 Python 参考适配器（非规范），`tests/` 中的
canonical fixtures 与本目录的 schema 一起构成一致性依据。

| 文档 | 内容 |
|:---|:---|
| [OTT_SPEC.md](OTT_SPEC.md) | OTT Core v1：Service / Static / Admin Profile |
| [repo-manifest-spec.md](repo-manifest-spec.md) | OTT Repo v1：去中心化源分发（订阅、信任、签名、L0–L3 源类型） |
| [adapter-package.md](adapter-package.md) | 适配器包 v1 格式与签名规范 |
| [signing-key-management.md](signing-key-management.md) | 签名密钥管理与 TOFU 流程 |
| [LEGACY_SPEC.md](LEGACY_SPEC.md) | legacy `registry_index.json` / content 文件兼容格式 |
| [COMPATIBILITY.md](COMPATIBILITY.md) | 兼容矩阵与 canonical fixture pack |
| [SPEC.md](SPEC.md) | 规范入口指针 |
| [schemas/](schemas/) | 全部 JSON Schema（权威校验定义，11 个） |

版本说明：当前公开协议为 OTT Core `1.0` 与 OTT Repo `1.1`；schema 变更必须
先改本目录，再同步实现与测试——实现不得反向定义协议。
