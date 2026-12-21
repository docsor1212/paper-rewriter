# v6.0 major 候选清单（v5.57.0 收官定稿，2026-12-16）

> 版本规则：minor 到 9 进 major（十进制规则）；v5.x 已至 5.57，下一轮冲刺即 6.0。
> 本清单=6.0 开工定纲输入；顺序建议=①→②→③（每项一版，全套闸照跑）。

## ① hxt_core 拆分二期：I/O 层独立
- 现状：hxt_core 1138 行，剩 I/O（read_text/transcode/pdf 家族/docx 家族/write_output）
  + patterns 薄包装 + style_profile/batch_state/cli_entry 等运行时件
- 方案：io_layer.py（read_text/read_text_ex/_transcode_sane/pdf_*）+ docx_layer.py
  （_extract_docx/write_docx/_docx_rewrite_preserving/_scan_doc_paragraphs/_docx_text_from_xml）
- 纪律：playbook §三.2 断言迁移清单同轮；mark 文本禁含版本号（§七#24）
- 等价闸：goldset+电池+calibrate+golden 全绿

## ② 词表加载层缓存升级
- patterns_loader 现为进程内单缓存；升级=弱引用缓存+版本键（lib_version 参与
  缓存键），learn_guards 热更新场景免 clear 全量
- 与 calibrate --stats 的 counts 对账闸联动验证

## ③ MCP 工具面扩展
- 现四工具（detect/transform/verify/compare）→ 增 check_stats/check_terms/
  plan 三工具 + resources 暴露（calibration.md/feature_status 作为 MCP resources）
- 协议跟进：MCP 2025-11 spec 增量（若客户端生态已铺开）

## 观察项（不承诺）
- scan 词汇通道合并正则实验：finditer 非重叠消费与逐词双计口径不等价
  （goldset 6 项漂移实锤，v5.57 已回退）——若做，需带「重叠恢复」后处理，
  等价闸不绿不上
- 性能：zh 1MB≈1.7s / EN 1MB≈3.8s（线性）已够用；除非真实用户反馈大文档
  场景，不再做微优化
