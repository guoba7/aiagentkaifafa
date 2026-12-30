"""运行时包：存放防护原语，以及实验临时数据的唯一落盘位置。

- ``runtime.system``：``fs_guard``（路径边界）、``caps_guard``（最小权限能力）与
  ``sandbox_runner``（只生成 profile/命令、不加载系统级隔离）；
- ``runtime.application``：``input_guard``（shell 注入检测与命令白名单）；
- ``runtime.network``：``ssrf_guard``（SSRF 校验）、``proxy_guard``（仅校验不转发的
  拦截代理）与 ``dns_policy``（防 DNS rebinding 的地址固定策略）；
- ``runtime.data``：``secret_guard``（敏感文件/内容识别）、``masker``（脱敏为
  ``[REDACTED]``）与 ``crypto_helper``（口令哈希示例，非生产 KMS）；
- ``runtime.identity``：``auth_guard``（会话令牌与权限校验）、``session_guard``
  （有效期/过期判定）与 ``acl_guard``（所有者/租户隔离）；
- ``runtime.monitoring``：``audit_logger``（结构化审计事件）与
  ``anomaly_detector``（滑动窗口高频失败检测）；
- ``runtime.supply_chain``：``dep_audit``（requirements 离线漏洞规则审计）与
  ``signature_check``（制品摘要校验示例，非完整签名验证）。

实验进程产生的临时目录必须创建在本目录内，并在实验结束时清理。
"""
