"""Curriculum ladders: a long-range spine from basics to the frontier.

These are deliberately high-level stages, not fabricated lesson content. Content for a
stage is generated lazily (and paid for) only when the learner reaches it.
"""

from __future__ import annotations

from typing import Literal

Stage = dict

LADDERS: dict[str, list[Stage]] = {
    "数学": [
        {"name": "小学算术", "goal": "四则运算、分数与小数、单位换算"},
        {"name": "小学数学", "goal": "比例、面积体积、简单统计与图形"},
        {"name": "初中代数", "goal": "负数、方程与不等式、函数初步"},
        {"name": "初中几何", "goal": "相似与全等、圆、基本证明"},
        {"name": "高中函数", "goal": "二次函数、指数对数、三角函数"},
        {"name": "高中概率统计", "goal": "排列组合、概率分布、统计推断初步"},
        {"name": "微积分", "goal": "极限、导数、积分与基本应用"},
        {"name": "线性代数", "goal": "向量空间、矩阵、特征值"},
        {"name": "数论与抽象代数", "goal": "同余、群环域、结构思想"},
        {"name": "实分析与拓扑", "goal": "极限的严格定义、连续性、紧致性"},
        {"name": "现代数学前沿", "goal": "几何、表示论、随机分析等方向导览"},
    ],
    "计算机科学": [
        {"name": "编程入门", "goal": "变量、分支、循环、函数"},
        {"name": "数据结构", "goal": "数组、链表、栈队列、树与哈希"},
        {"name": "算法", "goal": "排序、搜索、递归、复杂度"},
        {"name": "计算机组成", "goal": "二进制、CPU、内存层级"},
        {"name": "操作系统", "goal": "进程线程、调度、虚拟内存"},
        {"name": "计算机网络", "goal": "分层、TCP/IP、HTTP"},
        {"name": "数据库", "goal": "索引、事务、查询优化"},
        {"name": "分布式系统", "goal": "一致性、复制、容错"},
        {"name": "编译与语言", "goal": "语法分析、类型系统、运行时"},
    ],
    "人工智能": [
        {"name": "数学基础", "goal": "线性代数、概率、微积分直觉"},
        {"name": "机器学习", "goal": "监督学习、损失与泛化"},
        {"name": "神经网络", "goal": "反向传播、优化、正则化"},
        {"name": "Transformer", "goal": "注意力、位置编码、缩放规律"},
        {"name": "大模型训练", "goal": "预训练、微调、对齐"},
        {"name": "检索与工具", "goal": "Embedding、RAG、Agent 工具调用"},
        {"name": "多模态与前沿", "goal": "视觉语言模型、推理、评测"},
    ],
    "物理学": [
        {"name": "经典力学", "goal": "运动、力、能量与动量"},
        {"name": "热学", "goal": "温度、熵、热力学定律"},
        {"name": "电磁学", "goal": "电场磁场、麦克斯韦方程直觉"},
        {"name": "波动与光学", "goal": "干涉、衍射、散射"},
        {"name": "相对论", "goal": "光速不变、时空、引力"},
        {"name": "量子物理", "goal": "量子态、测量、纠缠"},
        {"name": "凝聚态与前沿", "goal": "相变、材料、量子信息"},
    ],
    "生物学": [
        {"name": "细胞与分子", "goal": "细胞结构、DNA、蛋白质"},
        {"name": "遗传与进化", "goal": "遗传规律、突变、自然选择"},
        {"name": "生理系统", "goal": "神经、免疫、内分泌"},
        {"name": "生态学", "goal": "种群、群落、能量流"},
        {"name": "现代生物技术", "goal": "基因编辑、测序、合成生物"},
    ],
    "心理学": [
        {"name": "感知与注意", "goal": "感觉、注意瓶颈、知觉组织"},
        {"name": "记忆", "goal": "编码、提取、遗忘曲线"},
        {"name": "学习与动机", "goal": "强化、习惯、内在动机"},
        {"name": "情绪与决策", "goal": "情绪调节、偏差、启发式"},
        {"name": "社会与临床", "goal": "群体影响、常见心理障碍导览"},
    ],
}


def match_key(topic: str) -> str | None:
    text = (topic or "").lower()
    for key in LADDERS:
        if key in topic:
            return key
    aliases = {
        "math": "数学", "mathematics": "数学",
        "cs": "计算机科学", "computer": "计算机科学", "编程": "计算机科学",
        "ai": "人工智能", "机器学习": "人工智能",
        "physics": "物理学", "物理": "物理学",
        "biology": "生物学", "生物": "生物学",
        "psychology": "心理学", "心理": "心理学",
    }
    for alias, key in aliases.items():
        if alias in text:
            return key
    return None


def match(topic: str) -> list[Stage] | None:
    key = match_key(topic)
    return LADDERS.get(key) if key else None


def _unused(topic: str) -> list[Stage] | None:
    text = (topic or "").lower()
    for key, stages in LADDERS.items():
        if key in topic:
            return stages
    aliases = {
        "math": "数学", "mathematics": "数学",
        "cs": "计算机科学", "computer": "计算机科学", "编程": "计算机科学",
        "ai": "人工智能", "机器学习": "人工智能",
        "physics": "物理学", "物理": "物理学",
        "biology": "生物学", "生物": "生物学",
        "psychology": "心理学", "心理": "心理学",
    }
    for alias, key in aliases.items():
        if alias in text:
            return LADDERS[key]
    return None
