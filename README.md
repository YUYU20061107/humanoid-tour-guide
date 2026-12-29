# 人形机器人室内导览系统（Humanoid Tour Guide）

仿真优先、纯 Python 标准库的人形机器人室内导览原型：室内语义地图 + A* 路径规划与避障重规划 + 导览状态机 + 模板/LLM 可插拔讲解 + 语音接口抽象。无真机即可跑完整导览流程，真机接入时替换语音与运动执行层即可，上层状态机不变。

## 方法

- **语义地图**（`src/tour_guide/map_graph.py`）：楼层/房间/展点构成节点图，JSON 数据驱动（`data/building_map.json`，示例为 3 层 9 节点学院楼）。边代价 = 平面距离 + 跨层惩罚（每层 8 m 等效距离，计入楼梯/电梯等待与风险）；窄于 1.4 m 的通道代价 ×1.5，体现人形机器人通行偏好。支持动态封边（障碍）与解封。
- **路径规划**（`src/tour_guide/planner.py`）：A* 搜索，启发函数为平面欧氏距离（不含跨层惩罚，保证可采纳性）；`replan_avoiding` 在障碍边临时封锁后重规划，绕行失败返回明确失败标志而非抛异常。
- **导览状态机**（`src/tour_guide/guide.py`）：迎宾 → 选点 → 导航 → 讲解 → 问答 → 送别，另有异常态。导航途中以可配置概率仿真通道受阻并触发重规划；路线不通时跳过该展点并播报，不中断整场导览；未知展点等异常被兜底记录、安全结束。
- **讲解生成**（`src/tour_guide/narration.py`）：本地模板引擎保证离线可用；可注入 LLM 回调 `(prompt: str) -> str` 润色讲解与问答，LLM 未注入或调用失败时自动回退模板。问答先在语义地图内按关键词（中文 2–4 字滑窗）检索展点命中作答，未命中给兜底话术。
- **语音抽象**（`src/tour_guide/speech.py`）：`SpeechIO` 接口契约（`say`/`listen`）；`TextSpeech` 为文本模式（仿真/测试）；`StubASRTTS` 为真机占位，未接入时明确报错而非假装可用。

## 架构

```
data/building_map.json      语义地图数据（节点/边/讲解稿）
src/tour_guide/
  map_graph.py              SemanticMap / Node：代价模型、动态封边、关键词检索
  planner.py                plan_path（A*）/ replan_avoiding（避障重规划）
  guide.py                  TourGuide 状态机、TourLog（事件/轨迹/代价/重规划计数）
  narration.py              NarrationEngine：模板讲解 + 可插拔 LLM + 地图检索问答
  speech.py                 SpeechIO 契约 / TextSpeech / StubASRTTS
demo.py                     一键仿真导览 + 批量成功率实验，输出 results/
tests/test_tour_guide.py    单元测试 14 项
results/                    metrics.json / demo_log.json / demo_run.txt（实跑产物）
```

## 实验（实跑结果，见 `results/metrics.json`）

- 单场仿真导览（6 展点 + 3 问答，障碍概率 0.5，种子 42）：成功完成，总等效距离 132.2 m，轨迹 13 节点，重规划 1 次。
- 批量实验（200 次随机展点组合 2–5 点，障碍概率 0.4）：任务成功率 1.0，平均总等效距离 138.14 m，累计重规划 284 次。
- 规划耗时（9 节点全点对 72 组）：平均 0.0135 ms，最大 0.0523 ms。

注：以上为仿真语义地图上的软件层指标，不含真机定位、运动控制与人流避障的实测数据。

## 真实平面图验证（SlugTrails，`results/real_data.json`）

以公开数据集 SlugTrails 1.1（CC BY 4.0，3 栋校园建筑 6 层 CAD 平面图）的 maps 子集（约 0.46 MB，`data/real/slugtrails_maps/`，归属见 `data/real/ATTRIBUTION.md`）构建真实节点图：流通多边形栅格化布走廊路点、视线连边，门洞聚类作展点代理（源数据无房间名），电梯/楼梯聚类作垂直交通节点。六层单层 95–242 节点，五层单连通分量，PS 2 层 2 分量。BE 楼三层合并图 557 节点、1,402 边、212 个门洞展点全可达；200 次随机导览无障碍与障碍概率 0.4 下任务成功率、展点到访率均为 1.0（平均总等效距离 382.21 / 372.62 m，后者累计重规划 382 次）；499 组展点对规划平均 1.83 ms、最大 30.91 ms。派生图 `data/real_building_map.json`，脚本 `experiments/real_data.py`（缺数据时自动下载 maps 子集）。边界：展点为门洞代理、运动为图上仿真，非真机实测。

## 失败模式压力实验（`results/failure_modes.json`）

成功采用严格语义：全部展点实际到访且返回入口才记成功；跳点/返程失败只记流程完成（`completed`），不再冒充任务成功。在 BE 真实图（557 节点、1,402 边）上每条件 200 次同种子配对导览：单边受阻出发前发现与走到边前才发现（p=0.4）严格成功率均为 1.0，后者平均代价 370.9 m 高于前者 368.9 m（已付路程不退）；整场持续随机封边 100 条（占边数 7.1%）仍 1.0、封 200 条（14.3%）降至 0.990——走廊图对随机封闭高度冗余。真正的脆弱点是结构割：8 条跨层电梯边全封（电梯停运、楼梯未做跨层配对）严格成功率跌至 0.005、展点到访率 0.205、每场平均跳过 2.65 点；首个展点被孤立时严格成功率 0、到访率 0.701。两情形下流程完成率仍为 1.0，即状态机不崩溃但任务实质失败——这正是旧成功语义掩盖的部分。脚本 `experiments/failure_modes.py`。

## 运行方式

```bash
python3 demo.py                                  # 仿真导览 + 批量实验，刷新 results/
python3 experiments/real_data.py                 # 真实平面图验证，刷新 results/real_data.json
python3 experiments/failure_modes.py            # 失败模式压力实验，刷新 results/failure_modes.json
python3 make_figures.py                         # 由 results/ 实跑数据生成 figures/failure_modes.png
python3 build_manuscript.py                      # 由 manuscript.md 再生 manuscript.docx/pdf（需 python-docx + LibreOffice）
python3 -m pytest tests/test_tour_guide.py -q    # 单元测试（14 项）
```

无第三方依赖，Python 3.10+ 即可。

## Preprint / 预印本

**A Simulation-First Indoor Tour-Guide System for Humanoid Robots: Semantic Map, State Machine, and Pluggable Narration** — Huangyu Rao, Preprints.org, posted 2026-12-29.

- DOI: [10.20944/preprints202612.3250.v1](https://doi.org/10.20944/preprints202612.3250.v1)
- Public page: https://www.preprints.org/manuscript/202612.3250

`manuscript.md` 为配套预印本稿件（单作者，含 18 条参考文献、实验结果表与 AI 协助披露），数字与上节一致，均来自 `results/metrics.json` 实跑产物。

## 许可

AGPL-3.0，见 `LICENSE`。引用方式见 `CITATION.cff`。

<!-- README 完 -->
