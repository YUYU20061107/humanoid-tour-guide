# 成果包汇总报告（2026-12-26）

状态：**只备料，未发布**。未投稿、未推 GitHub、未对外发送，等鱼鱼审完点头。

## 已完成

- 代码（纯 Python 标准库）：语义地图（跨层惩罚+窄通道加罚代价模型）、A* 规划与封边重规划、导览状态机（迎宾→选点→导航→讲解→问答→送别+异常兜底）、模板/LLM 可插拔讲解与地图检索问答、语音接口抽象（文本模式+真机占位）。
- 数据：示例学院楼语义地图 3 层 9 节点 12 边（`data/building_map.json`）。
- 实跑指标（`results/metrics.json`）：单场 6 展点导览成功，总等效距离 132.2 m、轨迹 13 节点、重规划 1 次；200 次批量仿真成功率 1.0、平均 138.14 m、累计重规划 284 次；72 组全点对规划平均 0.0135 ms、最大 0.0523 ms。
- 单元测试 10/10 通过。
- 文档五份：`README.md`（方法/架构/实验/运行方式）、`LICENSE`（AGPL-3.0 声明头+官方链接，见下方待办）、`CITATION.cff`、`manuscript.md`（预印本初稿，数字只引 metrics.json，署名饶黄宇单作者，AI 披露占位）、本报告。

## 待鱼鱼审/定

1. `LICENSE` 目前为标准 AGPL-3.0 声明头 + 官方全文链接（https://www.gnu.org/licenses/agpl-3.0.txt）；**发布前须补入 AGPL-3.0 全文**再推仓库。
2. `manuscript.md` 参考文献待补齐核对、AI 协助披露按目标平台政策填写。
3. 发布动作（预印本投稿、GitHub 推送）等鱼鱼逐项批准。

## agy 工单状态（如实记录）

agy 工单（相关工作与设计评审，`agy-order.md`）已投递笔记本 phoenix-dispatch inbox，**未启动**，无回稿；manuscript 相关工作一节目前为自写综述，未并入 agy 内容。

## Codex 一键工单（等鱼鱼点火）

启动键在鱼鱼手里，以下文本可直接粘贴给 Codex：

```text
任务：评审并加固人形机器人室内导览系统原型（纯 Python 标准库）。
输入路径：~/workspace/humanoid-tour-guide/（src/tour_guide/ 五个模块、demo.py、tests/test_tour_guide.py、data/building_map.json、results/metrics.json、manuscript.md）。
工作内容：
1. 代码评审：查状态机异常路径、规划器边界（同点、不可达、全封边）、讲解回退逻辑，列问题清单按严重度排序。
2. 补测试：为评审发现的边界各加至少一项单元测试，不改现有结论与指标口径。
3. 真机接入设计：给出运动执行层接口（导航目标下发、到达/受阻回执、急停）与现有状态机的对接方案，写成 docs/real-robot-interface.md。
验收标准：
- 全部单元测试通过（含新增），demo.py 实跑成功且 metrics 关键数字不劣化（成功率 1.0 不变）。
- 问题清单每项带文件:行号与复现方式；修复与新增测试一一对应。
- 不引入第三方依赖；不改 LICENSE 与署名；不对外发送任何内容。
产出：修改后的代码与测试、评审清单、docs/real-robot-interface.md，一并回传摘要。
```

<!-- report 完 -->
