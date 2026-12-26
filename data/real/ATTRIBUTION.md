# 真实地图数据归属

`slugtrails_maps/` 为 SlugTrails 1.1 数据集（Head-inthe-Cloud/SlugTrails，
Hugging Face）的 maps 子集：3 栋校园建筑 6 层 CAD 平面图的流通空间多边形
与门/电梯/楼梯线段，约 0.46 MB。

- 许可：CC BY 4.0（https://creativecommons.org/licenses/by/4.0/）
- 来源：https://huggingface.co/datasets/Head-inthe-Cloud/SlugTrails
- 引用：Cheng, Y., & Manduchi, R. (2026). SlugTrails: An Egocentric
  Benchmark for Floor Plan Localization in Large Buildings. arXiv:2609.19876
- 派生文件：`../real_building_map.json`（BE 楼三层节点图，由
  `experiments/real_data.py` 构建），同按 CC BY 4.0 归属原作者。
