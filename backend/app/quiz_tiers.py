"""Curated two-tier quizzes for every seeded knowledge node (level 1 + 变式).

Written by hand for accuracy; each tier has 3 options and one correct answer index.
"""

from __future__ import annotations

TIERS: dict[str, list[dict]] = {
    "ai-token": [
        {"question": "大模型处理文字时的基本单位是？", "options": ["Token（词元）", "整段文章", "像素", "字节"], "answer": 0, "explanation": "模型先把文本切成 token 再计算，token 不等于字，也不等于词。"},
        {"question": "中文里一个 token 通常最接近什么？", "options": ["一整个句子", "一个字或一小段常见词", "一个标点", "一张图"], "answer": 1, "explanation": "常见字词可能合并成一个 token，切分由分词器决定。"},
    ],
    "ai-next-token": [
        {"question": "大模型最基础的训练目标是？", "options": ["预测下一个 token", "判断对错", "翻译成英文", "检索网页"], "answer": 0, "explanation": "自回归语言模型在每一步预测下一个 token 的概率分布。"},
        {"question": "为什么「预测下一个词」能产生看似理解的能力？", "options": ["模型记住了所有网页", "为了压低损失必须学到大量语言与事实结构", "它有人类大脑", "它只是随机拼接"], "answer": 1, "explanation": "要把下一个词预测准，必须隐式建模语法、指代与常识。"},
    ],
    "ai-transformer": [
        {"question": "Transformer 的核心机制是？", "options": ["循环调用同一层", "注意力机制", "卷积池化", "决策树"], "answer": 1, "explanation": "自注意力让每个位置直接参考其他位置，避免逐词循环。"},
        {"question": "自注意力里的 Q、K、V 分别表示？", "options": ["查询、键、值", "问题、知识、视频", "快、中、慢", "输入、输出、权重"], "answer": 0, "explanation": "用查询与键算相关度，再对值加权求和。"},
    ],
    "ai-gradient-descent": [
        {"question": "梯度下降中「步长」太大会导致？", "options": ["收敛更快一定更好", "越过最优点、来回震荡", "完全没有影响", "参数不再更新"], "answer": 1, "explanation": "步长过大会在最优点两侧来回跳，甚至发散。"},
        {"question": "梯度的方向指向？", "options": ["损失下降最快的方向", "损失上升最快的方向", "随机方向", "参数为零的方向"], "answer": 0, "explanation": "梯度是最陡上升方向，所以更新时取负梯度。"},
    ],
    "ai-backprop": [
        {"question": "反向传播主要计算什么？", "options": ["每个参数对损失的梯度", "最终的输出文本", "词表大小", "网络层数"], "answer": 0, "explanation": "用链式法则从输出往输入逐层求导。"},
        {"question": "为什么反向传播比逐参数数值求导高效？", "options": ["它一次前向+一次反向就得到全部梯度", "它不需要前向", "它只算最后一层", "它随机猜"], "answer": 0, "explanation": "复用中间结果，避免为每个参数单独跑一遍前向。"},
    ],
    "ai-hallucination": [
        {"question": "幻觉的一个关键原因是？", "options": ["模型没有内部事实核查器，只会生成最可能的续写", "模型故意骗人", "训练数据太少字", "网络太慢"], "answer": 0, "explanation": "目标函数是「像」而非「真」，缺失知识时会编出流畅答案。"},
        {"question": "降低幻觉最实际的做法是？", "options": ["提高温度", "接检索/引用来源并让模型承认不确定", "把模型变小", "减少上下文"], "answer": 1, "explanation": "给证据、要求引用、允许说不知道，比单纯调参数有效。"},
    ],
    "ai-rag": [
        {"question": "RAG 的基本流程是？", "options": ["检索相关资料后生成答案", "先生成再检索", "只微调模型", "只用关键词匹配"], "answer": 0, "explanation": "先取外部证据，再让模型基于证据作答。"},
        {"question": "RAG 里最容易决定效果的一步是？", "options": ["模型大小", "检索到的内容是否相关", "界面颜色", "生成长度"], "answer": 1, "explanation": "检索错了，后面生成再强也只能基于错误证据。"},
    ],
    "ai-embedding": [
        {"question": "Embedding 把文字变成什么？", "options": ["数字向量", "图片", "音频", "哈希值"], "answer": 0, "explanation": "向量用于计算语义相似度。"},
        {"question": "语义相近的两句话，它们的 embedding 通常？", "options": ["方向更接近", "完全相同", "长度为 0", "互相抵消"], "answer": 0, "explanation": "相似度常用余弦，方向接近表示语义接近。"},
    ],
    "psy-attention": [
        {"question": "刷短视频停不下来，更准确的解释是？", "options": ["意志力完全不存在", "即时反馈+无限下拉降低了停止的触发点", "视频太短", "手机太快"], "answer": 1, "explanation": "设计上减少了「自然的停止点」，不是单纯意志力问题。"},
        {"question": "提高专注更有效的做法是？", "options": ["同时开多个窗口", "给任务设定明确的小结束点", "一直刷到累", "关闭提醒但打开手机"], "answer": 1, "explanation": "明确的结束点降低继续刷的默认惯性。"},
    ],
    "psy-spacing": [
        {"question": "间隔复习更有效的一个原因是？", "options": ["每次都要重新提取，强化记忆痕迹", "间隔让内容变短", "大脑休息时自动背诵", "遗忘会删除内容"], "answer": 0, "explanation": "适度遗忘后的提取更费力，也更牢固。"},
        {"question": "把所有复习挤在考前一夜通常？", "options": ["长期记忆更好", "短期表现可能还行、长期保留差", "完全没用", "提升理解"], "answer": 1, "explanation": "集中复习容易产生熟悉感，但保留时间短。"},
    ],
    "psy-reward": [
        {"question": "奖励回路最容易被什么触发？", "options": ["不确定但可能出现的奖励", "固定且确定的奖励", "完全没有奖励", "长时间无反馈"], "answer": 0, "explanation": "不确定性带来的期待感更强。"},
        {"question": "为什么「点赞」容易让人反复打开？", "options": ["它是确定收益", "它是不确定的小奖励", "它消耗电量", "它会删除内容"], "answer": 1, "explanation": "不确定的正反馈最耐刷。"},
    ],
    "psy-memory": [
        {"question": "记忆的主要特点是？", "options": ["像录像带原样保存", "每次回忆都会重建，可能被改写", "只保存事实", "不会遗忘"], "answer": 1, "explanation": "回忆是重建过程，受当下线索影响。"},
        {"question": "为什么同一件事两个人记得不一样？", "options": ["有人撒谎", "编码与重建时关注点不同", "记忆不会变化", "只有一个人经历过"], "answer": 1, "explanation": "注意力和后续叙述都会改写记忆。"},
    ],
    "psy-forgetting": [
        {"question": "遗忘曲线说明遗忘速度？", "options": ["一开始最快，之后变慢", "一直匀速", "越往后越快", "从不遗忘"], "answer": 0, "explanation": "刚学完遗忘最快，及时复习能压平曲线。"},
        {"question": "对抗遗忘最有效的时机是？", "options": ["等完全忘光再学", "在快要忘记时复习", "只在考试前", "反复重读"], "answer": 1, "explanation": "临界点复习的提取难度适中，收益最高。"},
    ],
    "psy-testing": [
        {"question": "「检索练习」指？", "options": ["反复重读", "主动回忆并作答", "抄写笔记", "看视频"], "answer": 1, "explanation": "提取本身会增强记忆，比重读有效。"},
        {"question": "为什么测验比重读更有效？", "options": ["测验更短", "提取过程强化了检索路径", "测验更简单", "重读会删除记忆"], "answer": 1, "explanation": "主动提取让以后更容易想起来。"},
    ],
    "psy-motivation": [
        {"question": "内在动机通常指？", "options": ["为了奖励", "因为事情本身有意思", "为了惩罚", "为了比较"], "answer": 1, "explanation": "内在动机来自活动本身。"},
        {"question": "把大目标拆小的主要作用是？", "options": ["降低启动门槛、更快获得反馈", "让目标消失", "增加难度", "减少意义"], "answer": 0, "explanation": "小步反馈能维持行动。"},
    ],
    "psy-willpower": [
        {"question": "「意志力有限」这一说法目前应如何理解？", "options": ["完全正确的定律", "更像一种可被环境和习惯影响的资源感", "与睡眠无关", "只影响运动"], "answer": 1, "explanation": "研究对「有限资源」模型有争议，习惯与环境更关键。"},
        {"question": "减少「坚持不住」的最实际做法是？", "options": ["靠意志硬扛", "降低行动摩擦、固定时间和触发点", "每天换计划", "等心情好"], "answer": 1, "explanation": "让正确的事更容易开始，比硬扛稳定。"},
    ],
    "math-negative": [
        {"question": "(-2)×(-3)=6 的直观解释是？", "options": ["两个「反向」叠加变回正向", "负数相乘仍是负数", "结果是 0", "无法解释"], "answer": 0, "explanation": "在数轴上反向再反向，方向回到正向。"},
        {"question": "减去一个负数等于？", "options": ["加上它的相反数", "仍然相减", "结果一定是负数", "没有定义"], "answer": 0, "explanation": "a - (-b) = a + b。"},
    ],
    "math-number-line": [
        {"question": "数轴上右边的数？", "options": ["更大", "更小", "相等", "无法比较"], "answer": 0, "explanation": "数轴按大小从左到右排列。"},
        {"question": "两个数之间的距离怎么算？", "options": ["两者之差取绝对值", "两者相加", "两者相乘", "取较大者"], "answer": 0, "explanation": "距离是差的绝对值，与方向无关。"},
    ],
    "math-probability": [
        {"question": "生日悖论反直觉的关键是？", "options": ["比较的是「任意两人同生日」的组合数", "一年只有 365 天", "人一定同生日", "概率不能计算"], "answer": 0, "explanation": "组合数随人数平方增长，撞上的机会比直觉高。"},
        {"question": "互斥事件同时发生的概率是？", "options": ["两者相加", "0", "两者相乘", "1"], "answer": 1, "explanation": "互斥意味着不能同时发生。"},
    ],
    "math-combinatorics": [
        {"question": "从 5 个人里选 2 人组队，有多少种？", "options": ["10", "20", "5", "25"], "answer": 0, "explanation": "C(5,2)=10，顺序不重要。"},
        {"question": "排列与组合的区别是？", "options": ["排列考虑顺序，组合不考虑", "两者相同", "组合考虑顺序", "排列不计重复"], "answer": 0, "explanation": "顺序是否算不同结果是关键区别。"},
    ],
    "math-limit": [
        {"question": "极限描述的是？", "options": ["越来越接近某个值的趋势", "最终一定达到该值", "最大值", "平均值"], "answer": 0, "explanation": "极限关注趋近过程，不要求取到。"},
        {"question": "「无限接近」在数学上意味着？", "options": ["任意小误差都能被满足", "永远差一点", "等于目标值", "没有意义"], "answer": 0, "explanation": "用 ε-δ 语言把「无限接近」精确化。"},
    ],
    "math-derivative": [
        {"question": "导数描述的是？", "options": ["瞬时变化率", "总面积", "平均值", "最大值"], "answer": 0, "explanation": "导数刻画某点附近的变化快慢。"},
        {"question": "导数等于 0 通常意味着？", "options": ["可能是极值点", "一定是最大值", "函数无定义", "函数为常数"], "answer": 0, "explanation": "驻点可能是极大、极小或拐点。"},
    ],
    "math-infinity": [
        {"question": "0.999…=1 在标准实数中成立，关键依据是？", "options": ["两者之差小于任何正数，只能是 0", "四舍五入", "定义不同", "无限不循环"], "answer": 0, "explanation": "差值若大于 0 就会找到更小的正数矛盾。"},
        {"question": "「无限」在极限里通常指？", "options": ["一个可以任意大的过程", "一个具体的最大数", "0", "不存在"], "answer": 0, "explanation": "无限是趋势，不是某个数。"},
    ],
    "phy-light": [
        {"question": "我们能看到物体，主要因为？", "options": ["物体发出或反射的光进入眼睛", "眼睛发出光", "物体有颜色标签", "空气发光"], "answer": 0, "explanation": "进入眼睛的光携带物体的信息。"},
        {"question": "白光通过棱镜分开，说明？", "options": ["白光由不同颜色组成", "棱镜制造了颜色", "白光只有一种颜色", "颜色与波长无关"], "answer": 0, "explanation": "不同波长折射率不同。"},
    ],
    "phy-rayleigh": [
        {"question": "天空偏蓝的主要原因是？", "options": ["短波更易被散射", "天空反射海洋", "空气本身是蓝色", "太阳偏蓝"], "answer": 0, "explanation": "瑞利散射强度随波长变短而增强。"},
        {"question": "日落时偏红，是因为？", "options": ["光穿过更厚大气，蓝光被散射掉", "太阳变冷", "海洋反射", "云变红"], "answer": 0, "explanation": "路径更长，短波损失更多。"},
    ],
    "phy-entropy": [
        {"question": "热力学第二定律说的「熵增」是针对？", "options": ["孤立系统", "任何系统", "只有生命", "只有气体"], "answer": 0, "explanation": "孤立系统的总熵不减少。"},
        {"question": "「熵」可以理解为？", "options": ["微观排列方式的多少", "温度", "能量总量", "压力"], "answer": 0, "explanation": "熵与可达微观状态数相关。"},
    ],
    "phy-thermo": [
        {"question": "第二类永动机不可能，因为？", "options": ["违反熵增", "材料不够好", "摩擦太大", "没有润滑"], "answer": 0, "explanation": "不可能把热全部变成功而不产生其他影响。"},
        {"question": "冰箱能制冷，但？", "options": ["必须消耗功并把热排到外界", "不需要能量", "违反能量守恒", "让熵减少"], "answer": 0, "explanation": "局部降温以更大的总熵增为代价。"},
    ],
    "phy-relativity": [
        {"question": "GPS 必须修正相对论效应，因为？", "options": ["卫星速度与引力势都影响时钟", "信号太弱", "天气变化", "卫星会坏"], "answer": 0, "explanation": "狭义与广义效应都需计入，否则定位会漂移。"},
        {"question": "光速不变意味着？", "options": ["不同惯性系测同一束光速相同", "光会变慢", "光有质量", "光速可叠加"], "answer": 0, "explanation": "这是狭义相对论的基本假设。"},
    ],
    "phy-spacetime": [
        {"question": "「时空」把什么合并在一起？", "options": ["空间与时间", "质量与能量", "电与磁", "速度与加速度"], "answer": 0, "explanation": "相对论用四维时空描述事件。"},
        {"question": "引力在广义相对论里是？", "options": ["时空弯曲的表现", "一种拉力", "磁力", "空气压力"], "answer": 0, "explanation": "质量能量弯曲时空，物体沿测地线运动。"},
    ],
    "phy-quantum": [
        {"question": "量子态描述的是？", "options": ["测量结果的概率分布", "确定的轨迹", "温度", "电荷量"], "answer": 0, "explanation": "量子态给出各测量结果的概率幅。"},
        {"question": "测量一个量子态通常会？", "options": ["改变它", "完全不变", "复制它", "删除它"], "answer": 0, "explanation": "测量会投影到某个本征态。"},
    ],
    "phy-entanglement": [
        {"question": "量子纠缠为什么不能超光速传信息？", "options": ["单独测量结果随机，需经典信道对比", "纠缠很弱", "距离太远", "没有实验验证"], "answer": 0, "explanation": "各自结果看似随机，关联只有对比后才显现。"},
        {"question": "纠缠说明？", "options": ["两个粒子的联合状态不能拆成独立状态", "粒子有隐藏开关", "信息可以超光速", "粒子会合并"], "answer": 0, "explanation": "联合态不可分离，但不可用于超光速通信。"},
    ],
    "bio-reflex": [
        {"question": "关于打哈欠的原因，哪种说法更准确？", "options": ["多种假说并存，尚无定论", "一定是缺氧", "一定是困", "一定是传染"], "answer": 0, "explanation": "脑温、社交传染等假说都有证据但未定论。"},
        {"question": "反射动作的特点是？", "options": ["不经过大脑皮层也能完成", "必须思考后完成", "只发生在睡眠", "只由激素控制"], "answer": 0, "explanation": "脊髓等低位中枢即可完成反射弧。"},
    ],
    "bio-nervous": [
        {"question": "神经元之间传递信号主要靠？", "options": ["突触与神经递质", "血管", "肌肉", "激素直接跳"], "answer": 0, "explanation": "电信号到突触转为化学信号。"},
        {"question": "中枢神经系统包括？", "options": ["脑和脊髓", "心脏和肺", "肌肉和骨", "皮肤"], "answer": 0, "explanation": "中枢处理信息，周围神经负责传入传出。"},
    ],
    "bio-dna": [
        {"question": "基因表达的正确顺序是？", "options": ["DNA→RNA→蛋白质", "蛋白质→RNA→DNA", "RNA→DNA→蛋白质", "DNA→蛋白质→RNA"], "answer": 0, "explanation": "转录再翻译，中心法则的基本路径。"},
        {"question": "DNA 双螺旋的碱基配对是？", "options": ["A-T、C-G", "A-C、T-G", "A-G、T-C", "任意配对"], "answer": 0, "explanation": "互补配对保证复制准确。"},
    ],
    "bio-protein": [
        {"question": "蛋白质合成在细胞的哪里完成？", "options": ["核糖体", "细胞核", "线粒体", "细胞膜"], "answer": 0, "explanation": "核糖体按 mRNA 密码子组装氨基酸。"},
        {"question": "tRNA 的作用是？", "options": ["搬运对应氨基酸", "存储 DNA", "切割细胞", "传递激素"], "answer": 0, "explanation": "反密码子与密码子配对，带来氨基酸。"},
    ],
    "bio-immune": [
        {"question": "疫苗主要训练什么？", "options": ["免疫系统的识别与记忆", "直接杀死病毒", "提高体温", "替代抗体"], "answer": 0, "explanation": "用无害抗原建立记忆细胞。"},
        {"question": "免疫记忆的好处是？", "options": ["再次遇到同一病原更快更强反应", "永不生病", "消灭所有细菌", "替代疫苗"], "answer": 0, "explanation": "记忆细胞让二次应答更快。"},
    ],
    "bio-memory-cell": [
        {"question": "记忆细胞属于哪类细胞？", "options": ["淋巴细胞", "红细胞", "神经元", "肌肉细胞"], "answer": 0, "explanation": "B/T 记忆细胞长期留存。"},
        {"question": "记忆细胞让二次感染？", "options": ["更快产生抗体", "更慢", "完全无反应", "变成癌症"], "answer": 0, "explanation": "无需重新从头识别。"},
    ],
    "bio-evolution": [
        {"question": "进化的单位是？", "options": ["种群", "个体", "器官", "细胞"], "answer": 0, "explanation": "等位基因频率在种群中变化。"},
        {"question": "「更适应」指的是？", "options": ["在当前环境留下更多后代", "更强壮", "更聪明", "寿命更长"], "answer": 0, "explanation": "适应度是繁殖成功率，不是绝对强度。"},
    ],
    "bio-selection": [
        {"question": "自然选择的方向由什么决定？", "options": ["环境与繁殖成功率", "个体愿望", "随机突变", "物种意志"], "answer": 0, "explanation": "突变随机，选择由环境筛选。"},
        {"question": "突变在进化中的角色是？", "options": ["提供随机变异", "决定方向", "保证变强", "从不发生"], "answer": 0, "explanation": "突变是原材料，选择才是方向。"},
    ],
    "os-process": [
        {"question": "进程和线程最主要的区别是？", "options": ["进程有独立地址空间，线程共享", "线程更慢", "进程不能并发", "线程没有栈"], "answer": 0, "explanation": "隔离性不同，崩溃影响范围也不同。"},
        {"question": "为什么进程切换通常比线程慢？", "options": ["要切换地址空间等上下文", "进程更大", "线程不保存状态", "进程不用 CPU"], "answer": 0, "explanation": "地址空间与页表切换成本更高。"},
    ],
    "os-thread": [
        {"question": "同一进程的多个线程共享？", "options": ["堆与全局数据", "各自的栈", "各自的寄存器", "各自的程序计数器"], "answer": 0, "explanation": "栈和寄存器是线程私有的。"},
        {"question": "多线程最需要小心的典型问题是？", "options": ["共享数据竞态", "内存不够", "屏幕太小", "键盘冲突"], "answer": 0, "explanation": "并发读写共享状态需要同步。"},
    ],
    "os-memory": [
        {"question": "虚拟内存给每个进程的主要好处是？", "options": ["独立地址空间与更大的可用空间感", "更快的 CPU", "更小的硬盘", "不需要物理内存"], "answer": 0, "explanation": "隔离与按需换页。"},
        {"question": "缺页（page fault）发生时？", "options": ["从磁盘取页到内存", "进程被删除", "CPU 降频", "网卡重启"], "answer": 0, "explanation": "所需页不在内存，需调入。"},
    ],
    "os-scheduling": [
        {"question": "时间片轮转的主要目标是？", "options": ["公平与响应性", "最大吞吐", "最少内存", "省电"], "answer": 0, "explanation": "每个任务轮流获得短时间片。"},
        {"question": "单核 CPU 上「同时运行」多个程序，本质是？", "options": ["快速切换", "真并行", "多核模拟", "量子叠加"], "answer": 0, "explanation": "分时复用，人感知为同时。"},
    ],
    "net-layering": [
        {"question": "网络分层的核心好处是？", "options": ["各层独立演进、接口清晰", "减少网线", "提高屏幕分辨率", "省电"], "answer": 0, "explanation": "分层让应用不关心底层细节。"},
        {"question": "IP 层主要负责？", "options": ["寻址与转发", "加密", "渲染", "文件压缩"], "answer": 0, "explanation": "IP 提供尽力而为的分组投递。"},
    ],
    "net-tcp": [
        {"question": "TCP 靠什么保证可靠？", "options": ["确认、重传与序号", "加密", "广播", "缓存"], "answer": 0, "explanation": "丢失可检测并重发。"},
        {"question": "三次握手的目的是？", "options": ["确认双方收发能力并同步序号", "加密数据", "压缩数据", "分配 IP"], "answer": 0, "explanation": "避免旧连接干扰并建立状态。"},
    ],
    "net-packet": [
        {"question": "数据包为什么会「后发先至」？", "options": ["不同路径与时延不同", "包会跳跃", "网络是直线", "IP 会重排时间"], "answer": 0, "explanation": "分组独立路由，到达顺序不保证。"},
        {"question": "IP 协议本身保证顺序吗？", "options": ["不保证", "保证", "只在局域网保证", "只在夜间保证"], "answer": 0, "explanation": "排序由上层如 TCP 处理。"},
    ],
    "db-index": [
        {"question": "索引让查询更快，但主要代价是什么？", "options": ["写入变慢、占额外空间", "读取变慢", "不能查询", "数据会丢失"], "answer": 0, "explanation": "每次写入要维护索引结构。"},
        {"question": "索引最适合哪种查询？", "options": ["按某列精确/范围查找", "全表随机抽样", "整表导出", "修改表结构"], "answer": 0, "explanation": "索引按列组织，匹配条件查找。"},
    ],
    "db-btree": [
        {"question": "B+ 树为什么适合磁盘索引？", "options": ["扇出大、树矮，减少磁盘寻道", "节点只存一个键", "不需要排序", "只存内存"], "answer": 0, "explanation": "一个节点放很多键，树高小。"},
        {"question": "B+ 树的叶子节点通常？", "options": ["用链表相连，方便范围扫描", "存全部数据且不连", "只有根", "随机分布"], "answer": 0, "explanation": "叶子链表让范围查询顺序读。"},
    ],
}
