# 面向人形机器人的仿真优先室内导览系统：语义地图、状态机与可插拔讲解

**饶黄宇**
中山大学遥感科学与技术学院，珠海，中国

> 预印本（2026-12-26）。代码以 AGPL-3.0 开源，见随附仓库。

**AI 协助披露**：本研究在代码实现、实验脚本编写与稿件起草过程中使用了生成式人工智能工具（大语言模型）协助；研究选题、系统设计、实验协议与全部结论由作者本人确定，文中全部实验数字来自随附仓库的实跑产物并经作者核对。AI 工具不列为作者，作者对稿件全部内容负责。本披露按 Preprints.org 遵循的 COPE 立场声明与 MDPI AI 工具政策口径作出：AI 使用应在方法部分或稿件适宜位置明确记录，纯文本编辑类使用除外。

## 摘要

人形机器人进入学院楼、博物馆等室内公共空间承担导览任务时，需要同时解决「去哪、怎么走、讲什么、被打断怎么办」四类问题。本文提出一套仿真优先的室内导览系统原型：以 JSON 数据驱动的室内语义地图（楼层/房间/展点节点图）承载空间与讲解知识；以带跨层惩罚与窄通道加罚的代价模型刻画人形机器人通行偏好，A* 规划并支持障碍封边后的重规划；以迎宾—选点—导航—讲解—问答—送别状态机组织完整导览流程，异常兜底不中断整场；讲解层采用本地模板保底、LLM 回调可插拔的双通道设计，问答先在语义地图内检索命中再回退生成；语音层以接口契约抽象，文本模式与真机 ASR/TTS 可替换而上层不变。系统纯 Python 标准库实现，无真机即可完整仿真。在 3 层 9 节点示例学院楼地图上，单场 6 展点导览成功完成（总等效距离 132.2 m，重规划 1 次）；200 次随机展点组合批量仿真任务成功率 1.0，平均总等效距离 138.14 m，累计重规划 284 次；全点对规划平均耗时 0.0135 ms。本文同时如实报告局限：当前指标为软件层仿真结果，真机定位误差、人流动态避障与语音识别鲁棒性尚未实测。

**关键词**：人形机器人；室内导览；语义地图；A* 规划；状态机；具身智能

## 1 引言

导览是人形机器人落地室内公共空间的典型场景：访客跟随机器人逐个参观展点，机器人负责带路、讲解并回答问题。与轮式导览机器人相比，人形平台在楼梯、窄通道、与人同高交互等方面有独特优势，也对路径代价建模（跨层成本、通道宽度偏好）与交互流程鲁棒性提出了更高要求。

现有导览系统研究多将导航、讲解、对话分开处理，集成原型往往依赖特定硬件与中间件，复现与二次开发门槛高。本文的目标是给出一个**可运行、可复现、可替换**的最小完整系统：空间知识、规划、流程、讲解、语音五层解耦，每层接口明确，仿真与真机共用同一上层逻辑。贡献包括：（1）面向人形通行偏好的语义地图代价模型（跨层惩罚 + 窄通道加罚）；（2）带障碍重规划与异常兜底的导览状态机；（3）模板保底、LLM 可插拔、地图检索优先的讲解与问答通道；（4）公开的仿真实验协议与实跑指标。

## 2 相关工作

**导览与社交机器人系统。** 自主导览机器人是服务机器人最早落地的形态之一。Burgard 等的 RHINO 在波恩德意志博物馆连续部署六天、接待两千余名访客，其模块化分布式架构集成了定位、建图、避障、规划与多模态交互，并以概率推理应对人群密集的动态环境 [1]。人形平台方面，Shiomi 等将 Robovie 人形机器人与泛在传感器结合，在大阪科学博物馆开展为期两个月的现场试验，机器人依据访客 RFID 标签主动搭话、带路并讲解展品 [2]；Kanda 等进一步把通信机器人部署到购物中心，长期观测其信息提供行为与顾客的实际响应 [3]。Fong 等对社交交互机器人的综述将这类系统按交互模态、认知与任务分类，指出自然的人机交互与任务自主性需同时设计 [4]。这些工作的共同特点是系统与特定硬件、传感器基础设施深度绑定，软件层难以脱离原平台独立复现；本文的定位与之互补：把导览的空间知识、规划、流程与讲解抽成与硬件解耦的软件原型，仿真与真机共用上层逻辑。

**室内语义地图与场景图。** 语义地图在几何占据信息之上叠加房间、物体与功能标签，支撑「去机器人实验室」这类语义级指令。Kostavelis 与 Gasteratos 的综述按可扩展性、推理模型、时间一致性与拓扑地图使用对语义建图方法分类，并指出其核心价值在于空间抽象与人机沟通 [5]。Pronobis 与 Jensfelt 以概率图模型融合物体观测、房间形状外观与人类输入，在大型办公环境中推断房间类别并预测未探索空间的语义属性 [6]。近年三维场景图进一步把环境表示为多层图：Hydra 实时增量构建网格—物体—地点—房间分层场景图并支持回环优化 [7]；ConceptGraphs 借助二维基础模型构建开放词汇三维场景图，节点带语言标签、边表空间关系，可直接供语言驱动的规划查询 [8]。本文的语义地图刻意取最轻形态——人工维护的展点级节点图：节点携带楼层、坐标、类别、标签与讲解稿，边携带通道宽度。它不表达连续自由空间，也不做感知建图；换取的是可读、可版本管理、零感知依赖，适合导览这类展点集合已知、讲解内容需人工把关的任务。真机部署时，该节点图可作为 Hydra/ConceptGraphs 类场景图之上的任务层接口。

**路径规划与重规划。** A* 以已付代价加启发估计排序展开节点，启发不高估时保证最优 [9]。环境变化下的快速重规划有 D* Lite 等增量搜索方法，复用先前搜索结果而非从零重算 [10]；局部避障则有动态窗口法，在速度空间内采样可达且可安全停车的指令 [11]。本文的着力点不在搜索算法本身：地图规模为展点级（个位数到数十节点），全量 A* 重规划耗时在微秒量级（见第 4 节），增量方法无必要；关键是代价模型如何编码人形平台的通行偏好（跨层惩罚、窄通道加罚），以及障碍出现时的失败语义——跳过展点而非整场失败。局部避障与人流交互不在本文范围，讨论中给出与动态窗口法、社会力模型 [13] 的衔接方式。

**流程组织与状态机。** 机器人任务的流程组织有两条经典路线：Brooks 的包容式架构以分层行为与抑制机制获得鲁棒的反应式控制 [12]；显式状态机则以状态与转移的完备枚举换取可预测性与可审计性。导览是强流程任务（迎宾—带路—讲解—问答—送别），访客预期明确，本文采用显式状态机，并把异常（路线不通、未知展点、讲解通道失败）设计为一等转移而非崩溃路径；反应式避障等低层行为留给真机运动层，与状态机分工对应包容式架构的分层思想。

**LLM 讲解、问答与具身规划。** 大语言模型为讲解生成与开放问答提供了新通道，但生成文本存在与源信息矛盾或无据添加的幻觉风险，Ji 等的综述系统梳理了其定义、度量与缓解方法 [17]。检索增强生成（RAG）以外部知识库约束生成、提升事实性 [14]。在机器人侧，SayCan 以技能可供性（affordance）打分约束 LLM 的高层规划，使语言计划落在物理可执行的技能集合内 [15]；Inner Monologue 进一步把执行反馈以自然语言回注提示，形成闭环重规划 [16]。本文的讲解层采用同构的分层约束：展点讲解以人工稿为事实底本（相当于检索源），LLM 仅作受约束润色，问答先在语义地图内检索命中、未命中才允许生成或兜底——即把「能说什么」约束在地图知识内，把「怎么说」交给生成模型。语音输入侧，Whisper 类弱监督 ASR 已证明大规模多语言转写的鲁棒性 [18]，本文语音层只定义接口契约，具体 ASR/TTS 可替换接入。

## 3 方法

### 3.1 语义地图与代价模型

地图为无向节点图，JSON 描述。节点字段：id、名称、楼层、平面坐标、类别（入口/展点/实验室/房间）、标签、讲解稿。边字段：两端节点、通道宽度。边代价定义为

c(a,b) = ‖p_a − p_b‖ + 8·|floor_a − floor_b|，若 width < 1.4 m 则 c ×= 1.5。

跨层惩罚 8 m 等效距离计入楼梯/电梯的等待与风险；窄通道加罚表达双足平台对宽通道的偏好。两参数均为可调超参，示例地图取上述默认值。地图支持动态封边/解封，模拟通道受阻。

### 3.2 A* 规划与重规划

规划器为标准 A*，启发函数取平面欧氏距离——不含跨层惩罚与窄通道加罚，保证可采纳性（不高估真实代价）。障碍处理：封锁受阻边后在剩余图上重规划；无路可达时返回明确失败标志，由状态机决定跳过该展点。规划结果包含路径、等效距离代价、展开节点数与耗时，便于实验记录。

### 3.3 导览状态机

状态集：迎宾、选点、导航、讲解、问答、送别、异常。流程：迎宾后按给定展点序列逐点导航—讲解，其间可插入问答，最后返回入口送别。导航段以可配置概率仿真通道受阻并触发重规划（实验用）；真实部署时该信号由感知层提供。鲁棒性设计有三点：路线不通跳过展点并播报、继续后续行程；未知展点等输入异常被捕获记录、安全结束；全程事件、轨迹、总代价与重规划次数结构化记入日志，供复盘与指标统计。

### 3.4 讲解与问答

讲解引擎双通道：本地模板以节点讲解稿为底本生成播报文本，保证离线与确定性；注入 LLM 回调时以讲解稿为事实约束生成润色文本，回调异常或返回空时自动回退模板，不中断导览。问答先在语义地图内按关键词检索（中文 2–4 字滑窗匹配节点名与标签），命中则以该节点讲解稿作答并给出楼层；未命中时尝试 LLM；再未命中给兜底话术引导换问法。

### 3.5 语音抽象

语音层定义 `say(text)` / `listen()` 接口契约。文本模式实现将播报记入日志、输入来自预置队列，支撑仿真与单元测试；真机占位实现未接入时明确报错，避免假装可用。接入具体 ASR/TTS SDK 时只替换该层实现。

## 4 实验

实验在示例学院楼语义地图上进行：3 层、9 节点、12 边，展点含成果展墙与遥感、摄影测量、GIS 与空间智能、机器人与具身智能等实验室。全部数字来自随附仓库 `results/metrics.json` 实跑产物。

**单场导览。** 6 展点（成果展墙→遥感数据处理实验室→摄影测量实验室→GIS 与空间智能实验室→机器人与具身智能实验室→三楼观景平台）+ 3 个问答，障碍概率 0.5，随机种子 42。结果：成功完成，总等效距离 132.2 m，轨迹 13 节点，途中重规划 1 次；问答中两问命中地图知识作答，一问（食堂营业时间，地图外知识）走兜底话术。

**批量成功率。** 200 次试验，每次随机抽取 2–5 个展点组合，障碍概率 0.4。任务成功率 1.0（200/200），平均总等效距离 138.14 m，累计重规划 284 次。表明在该地图连通性下，封边重规划与跳点兜底足以吸收仿真障碍。

**规划耗时。** 9 节点全点对 72 组规划，平均 0.0135 ms，最大 0.0523 ms，软件层规划开销可忽略，实时重规划无压力。

**单元测试。** 随附 10 项单元测试覆盖地图代价、规划正确性、重规划、状态机流程、讲解回退与问答检索，全部通过。

表 1 汇总上述实验。全部数字取自随附仓库 `results/metrics.json`，未做任何外推。

**表 1 仿真实验结果汇总**

| 实验 | 设置 | 结果 |
|---|---|---|
| 单场导览 | 6 展点 + 3 问答，障碍概率 0.5，种子 42 | 成功完成；总等效距离 132.2 m；轨迹 13 节点；重规划 1 次 |
| 批量成功率 | 200 次，随机 2–5 展点组合，障碍概率 0.4 | 任务成功率 1.0（200/200）；平均总等效距离 138.14 m；累计重规划 284 次 |
| 规划耗时 | 9 节点全点对 72 组 A* 规划 | 平均 0.0135 ms；最大 0.0523 ms |
| 单元测试 | 地图代价/规划/重规划/状态机/讲解回退/问答检索 | 10/10 通过 |


## 5 讨论与局限

**与真机系统的差异。** 本文指标为仿真语义地图上的软件层结果，与真机部署之间隔着四层未实测因素。其一，定位：仿真中机器人位置即节点本身，真机需 SLAM/视觉定位把连续位姿映射到节点图，定位漂移会使「到达展点」的判定与讲解时机错位。其二，运动：等效距离是代价模型的输出而非行走距离，双足步态的实际速度、转弯半径、楼梯/电梯通行时间均未计入，跨层惩罚 8 m 与窄通道加罚 1.5 倍是先验超参而非标定值。其三，感知：障碍在仿真中是随机封边信号，真机中通道受阻需由深度感知判定，误检会触发无谓重规划、漏检则直面碰撞风险。其四，交互：问答在仿真中是文本队列，真机语音在嘈杂展厅的识别错误会污染检索关键词。因此本文结论的适用范围是「流程与规划逻辑的完整性」，不延伸为真机导览效果的承诺。

**失败模式。** 系统设计了三级失败语义并在仿真中验证：边受阻→重规划绕行（批量实验累计触发 284 次而任务成功率保持 1.0）；展点不可达→跳过并播报、继续后续行程；输入异常（未知展点等）→捕获记录、安全结束。尚未覆盖的失败模式包括：地图与真实环境不一致（展点搬迁、通道改建）导致的系统性错位，需地图版本管理与现场核对流程；访客中途离队或机器人被人群围堵时的等待/寻人策略；LLM 润色文本的事实一致性未经评测，当前仅靠「人工稿为底本+异常回退模板」约束，润色引入的细节漂移（如把「约」改成确定数字）不在检测范围内；多团并发时展点拥堵与路线冲突未建模。

**安全边界。** 本原型不含任何运动控制与碰撞避免实现，不可直接驱动真机行走。真机接入的最低安全配置应包括：独立于上层状态机的急停与限速；局部避障层（如动态窗口法 [11] 或等价反应式方法）对状态机下发的目标点拥有否决权；人流密集区的社会导航约束——保持社交距离、避免迎面逼近，可参考社会力模型 [13] 的行人动力学刻画；楼梯与电梯通行的人工确认或专用技能验证；讲解与问答内容的人工审核边界，LLM 生成文本不得包含未经审核的开放域断言。状态机的日志（事件、轨迹、重规划计数）为事后复盘提供了审计基础，但不替代上述实时安全机制。

**局限小结。** 第一，示例地图为 3 层 9 节点，规模与连通性远小于真实学院楼，成功率 1.0 应理解为该地图连通性下兜底逻辑的验证，而非对大地图的保证。第二，障碍模型为独立随机封边，未建模人流的连续动态与相关性（如活动散场时多条通道同时拥堵）。第三，问答检索为关键词滑窗，语义泛化有限；LLM 通道未做事实一致性评测。第四，语音层为接口抽象，ASR/TTS 质量待真机接入评估。第五，单机器人单访客团假设。后续工作按真机接入清单逐项替换仿真层并复测，优先顺序为定位映射、局部避障、语音链路。

## 6 结论

本文给出了一套仿真优先、五层解耦的人形机器人室内导览系统原型，并以可复现的仿真实验验证了其流程完整性与障碍鲁棒性。系统纯标准库、接口明确，适合作为导览类具身智能应用的软件底座与教学/二次开发起点。代码以 AGPL-3.0 开源。

## 参考文献

[1] Burgard, W., Cremers, A. B., Fox, D., Hähnel, D., Lakemeyer, G., Schulz, D., Steiner, W., & Thrun, S. (1999). Experiences with an interactive museum tour-guide robot. *Artificial Intelligence*, 114(1–2), 3–55.

[2] Shiomi, M., Kanda, T., Ishiguro, H., & Hagita, N. (2007). Interactive humanoid robots for a science museum. *IEEE Intelligent Systems*, 22(2), 25–32. https://doi.org/10.1109/MIS.2007.37

[3] Kanda, T., Shiomi, M., Miyashita, Z., Ishiguro, H., & Hagita, N. (2010). A communication robot in a shopping mall. *IEEE Transactions on Robotics*, 26(5), 897–913. https://doi.org/10.1109/TRO.2010.2062550

[4] Fong, T., Nourbakhsh, I., & Dautenhahn, K. (2003). A survey of socially interactive robots. *Robotics and Autonomous Systems*, 42(3–4), 143–166. https://doi.org/10.1016/S0921-8890(02)00372-X

[5] Kostavelis, I., & Gasteratos, A. (2015). Semantic mapping for mobile robotics tasks: A survey. *Robotics and Autonomous Systems*, 66, 86–103. https://doi.org/10.1016/j.robot.2014.12.006

[6] Pronobis, A., & Jensfelt, P. (2012). Large-scale semantic mapping and reasoning with heterogeneous modalities. *Proceedings of the 2012 IEEE International Conference on Robotics and Automation (ICRA)*, 3515–3522. https://doi.org/10.1109/ICRA.2012.6224637

[7] Hughes, N., Chang, Y., & Carlone, L. (2022). Hydra: A real-time spatial perception system for 3D scene graph construction and optimization. *Proceedings of Robotics: Science and Systems XVIII*. https://doi.org/10.15607/RSS.2022.XVIII.050

[8] Gu, Q., Kuwajerwala, A., Morin, S., Jatavallabhula, K. M., Sen, B., Agarwal, A., Rivera, C., Paul, W., Ellis, K., Chellappa, R., Gan, C., de Melo, C. M., Tenenbaum, J. B., Torralba, A., Shkurti, F., & Paull, L. (2024). ConceptGraphs: Open-vocabulary 3D scene graphs for perception and planning. *2024 IEEE International Conference on Robotics and Automation (ICRA)*, 5021–5028. https://doi.org/10.1109/ICRA57147.2024.10610243

[9] Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107. https://doi.org/10.1109/TSSC.1968.300136

[10] Koenig, S., & Likhachev, M. (2002). D* Lite. *Proceedings of the 18th AAAI Conference on Artificial Intelligence*, 476–483.

[11] Fox, D., Burgard, W., & Thrun, S. (1997). The dynamic window approach to collision avoidance. *IEEE Robotics & Automation Magazine*, 4(1), 23–33. https://doi.org/10.1109/100.580977

[12] Brooks, R. A. (1986). A robust layered control system for a mobile robot. *IEEE Journal of Robotics and Automation*, 2(1), 14–23. https://doi.org/10.1109/JRA.1986.1087032

[13] Helbing, D., & Molnár, P. (1995). Social force model for pedestrian dynamics. *Physical Review E*, 51(5), 4282–4286. https://doi.org/10.1103/PhysRevE.51.4282

[14] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems 33 (NeurIPS 2020)*. arXiv:2005.11401.

[15] Ahn, M., Brohan, A., Brown, N., Chebotar, Y., Cortes, O., David, B., Finn, C., Fu, C., Gopalakrishnan, K., Hausman, K., et al. (2022). Do as I can, not as I say: Grounding language in robotic affordances. *Conference on Robot Learning (CoRL 2022)*. arXiv:2204.01691.

[16] Huang, W., Xia, F., Xiao, T., Chan, H., Liang, J., Florence, P., Zeng, A., Tompson, J., Mordatch, I., Chebotar, Y., Sermanet, P., Jackson, T., Brown, N., Luu, L., Levine, S., Hausman, K., & Ichter, B. (2022). Inner Monologue: Embodied reasoning through planning with language models. *Conference on Robot Learning (CoRL 2022)*, 1769–1782. arXiv:2207.05608.

[17] Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y. J., Madotto, A., & Fung, P. (2023). Survey of hallucination in natural language generation. *ACM Computing Surveys*, 55(12), Article 248. https://doi.org/10.1145/3571730

[18] Radford, A., Kim, J. W., Xu, T., Brockman, G., McLeavey, C., & Sutskever, I. (2023). Robust speech recognition via large-scale weak supervision. *Proceedings of the 40th International Conference on Machine Learning*, PMLR 202, 28492–28518.

<!-- manuscript 完 -->
