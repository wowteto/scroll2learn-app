"""24 curated posts across six domains, each with real reference links."""

from __future__ import annotations

from app.seed_data import DOMAINS

POSTS: list[dict] = [
    # ---------------- 计算机科学 ----------------
    {
        "type": "HOOK",
        "title": "家人们谁懂啊，CPU 居然会自己决定谁先运行！",
        "summary": "一个核心、十几个程序，为什么看起来能同时跑？秘密是调度和时间片。",
        "body": """你打开音乐、浏览器和游戏，CPU 可能只有几个核心，它却在同一秒里照顾所有人。秘密叫「调度」。🎬

CPU 把时间切成很小的片，比如几毫秒。谁拿到时间片谁就运行，时间一到就排队。因为切换太快，你的眼睛以为是同时。

进程像一家独立店铺：有自己的地址空间和资源。线程像店里的店员：共享同一间店铺，协作更快，但也更容易互相踩到。🧵

所以「进程崩了」通常比「一个线程崩了」更安全；而线程之间沟通更便宜。代价是——共享的东西要加锁，不然会打架。""",
        "topic": "计算机科学",
        "difficulty": 1,
        "learn_goal": "能用自己的话说清进程、线程的区别，以及时间片轮转让电脑「看起来」同时做事。",
        "core_points": ["时间片轮转", "进程 = 资源隔离的单位", "线程 = 共享内存的执行单元", "共享数据需要同步"],
        "prerequisites": ["无，先看这篇就够"],
        "discussion_question": "如果 CPU 只有一个核心，为什么听歌和刷网页不卡？",
        "nodes": ["os-process", "os-thread", "os-scheduling"],
        "sources": [
            ("Linux Scheduler", "https://docs.kernel.org/scheduler/index.html", "Linux Kernel Documentation"),
            ("Computer Systems: A Programmer's Perspective", "https://csapp.cs.cmu.edu/", "CMU"),
        ],
        "author": "teacher",
        "quality": 0.93,
        "likes_ai": 342,
        "comments_ai": 18,
    },
    {
        "type": "EXPLAIN",
        "title": "原来互联网根本不是你想象中的那个东西",
        "summary": "消息不是一条线传过去，而是被拆成小包各自找路。",
        "body": """你以为发消息是「一条线传过去」？其实是把内容拆成小包，像寄明信片一样各自找路。📮

每个包带着目标地址和顺序号。它们可能走不同路径，甚至后发先至。接收端再按顺序拼回去。

这就是为什么网络会「丢包」但消息不一定丢：TCP 会确认、重传；UDP 不保证，所以直播和游戏更爱它。

分层的好处是每层只干一件事：应用层说「我要这段文字」，传输层管可靠性，网络层管地址，链路层管这一段路怎么走。""",
        "topic": "计算机科学",
        "difficulty": 2,
        "learn_goal": "理解分组交换、分层与 TCP/UDP 的取舍。",
        "core_points": ["数据包与顺序号", "分组交换可走不同路径", "TCP 用确认与重传换可靠", "UDP 用不保证换低延迟"],
        "prerequisites": ["无"],
        "discussion_question": "为什么视频会议通常宁愿丢一点画面，也不愿等重传？",
        "nodes": ["net-packet", "net-layering", "net-tcp"],
        "sources": [
            ("HTTP Overview", "https://developer.mozilla.org/zh-CN/docs/Web/HTTP/Overview", "MDN"),
            ("How does the Internet work?", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Web_mechanics/How_does_the_Internet_work", "MDN"),
        ],
        "author": "expert",
        "quality": 0.91,
        "likes_ai": 287,
        "comments_ai": 22,
    },
    {
        "type": "HOOK",
        "title": "为什么你的电脑开了十几个软件却不会直接崩溃？",
        "summary": "每个程序都以为内存是它的，操作系统在背后翻译地址。",
        "body": """每个程序都以为自己拥有一整块内存，地址从 0 开始。其实是操作系统发的「假钥匙」。🔑

虚拟内存把每个进程的地址翻译成真实物理内存。没在用的页可以先放到硬盘（交换区），需要时再换回来。

好处一：进程互相看不见对方的内存，安全。好处二：内存不够时可以腾挪。代价：频繁换页会卡，叫「抖动」。

所以电脑不是不崩，而是操作系统在后台疯狂做调度和搬运。""",
        "topic": "计算机科学",
        "difficulty": 2,
        "learn_goal": "解释虚拟内存如何提供隔离与弹性，并说出它的代价。",
        "core_points": ["每个进程有独立地址空间", "地址翻译", "换页到磁盘", "抖动"],
        "prerequisites": ["进程的基本概念"],
        "discussion_question": "内存明明够用，为什么开太多浏览器标签还是会卡？",
        "nodes": ["os-memory", "os-process"],
        "sources": [
            ("Virtual Memory (CSAPP chapter)", "https://csapp.cs.cmu.edu/", "CMU"),
            ("Memory Management", "https://docs.kernel.org/mm/index.html", "Linux Kernel Documentation"),
        ],
        "author": "teacher",
        "quality": 0.9,
        "likes_ai": 231,
        "comments_ai": 14,
    },
    {
        "type": "ADVANCED",
        "title": "数据库索引为什么能让查询快 100 倍？",
        "summary": "索引像书的目录，B+ 树让查找从「翻完」变成「走几步」。",
        "body": """一本 1000 页的书，没有目录你只能一页页翻。索引就是目录。📚

数据库常用 B+ 树：数据按顺序放在叶子节点，往上每层只存「路标」。查一个 id，从根走到叶子，几步就定位。

代价是写入变慢、占空间。因为每次插入都要维护树的结构。所以不是索引越多越好。

一条经验：经常用来过滤/排序的列才建索引；区分度低的列（比如性别）单独建索引往往不划算。""",
        "topic": "计算机科学",
        "difficulty": 3,
        "learn_goal": "能判断什么时候该建索引，并解释 B+ 树为什么适合范围查询。",
        "core_points": ["索引 = 额外的查找结构", "B+ 树叶子有序", "写入与空间成本", "区分度影响收益"],
        "prerequisites": ["基本的表与查询概念"],
        "discussion_question": "给「是否已删除」这种只有两个值的列建索引，什么时候反而有用？",
        "nodes": ["db-index", "db-btree"],
        "sources": [
            ("Indexes", "https://www.postgresql.org/docs/current/indexes.html", "PostgreSQL Documentation"),
        ],
        "author": "practitioner",
        "quality": 0.92,
        "likes_ai": 198,
        "comments_ai": 16,
    },

    # ---------------- 数学 ----------------
    {
        "type": "HOOK",
        "title": "为什么数学里面的负数这么神奇？",
        "summary": "负数不是「不存在的数」，它给数轴加了方向。",
        "body": """你欠了 10 块，又欠 5 块，一共欠 15。这就是 -10 + (-5) = -15。💸

负数不是「不存在的数」，它是给数轴加了左边。有了方向，减法就变成「加一个相反数」。

更妙的是乘法：(-2)×(-3)=6。为什么？因为「每天少 2 块，往前推 3 天，钱反而多 6 块」——两个「反方向」叠起来就是正方向。🔁

负数让温度、海拔、账户余额都能用同一套规则表达。""",
        "topic": "数学",
        "difficulty": 1,
        "learn_goal": "用数轴和方向解释负数的加减乘，而不是死记符号规则。",
        "core_points": ["负数是带方向的数", "减去一个数 = 加上相反数", "负负得正的方向解释"],
        "prerequisites": ["整数与数轴"],
        "discussion_question": "如果温度从 -3℃ 升高 5℃，为什么是 2℃ 而不是 -8℃？",
        "nodes": ["math-negative", "math-number-line"],
        "sources": [
            ("Negative Numbers", "https://www.khanacademy.org/math/cc-sixth-grade-math/cc-6th-negative-number-topic", "Khan Academy"),
        ],
        "author": "beginner",
        "quality": 0.88,
        "likes_ai": 412,
        "comments_ai": 24,
    },
    {
        "type": "HOOK",
        "title": "生日悖论：23 个人里有两人生日相同，概率居然超过 50%",
        "summary": "直觉数错了对象：不是「和我同天」，而是「任意两人」。",
        "body": """直觉说：一年 365 天，23 个人撞生日应该很小吧？实际约 50.7%。🎂

关键不是「有人和我同一天」，而是「任意两个人」的组合。23 个人有 253 对。每一对撞的概率小，但 253 次机会叠起来就大了。

算反面更简单：所有人都不相同的概率 = 365/365 × 364/365 × … × 343/365 ≈ 0.493。

所以概率题先问：我在数「哪一类事件」？直觉经常数错了对象。""",
        "topic": "数学",
        "difficulty": 2,
        "learn_goal": "用补集与组合计数解释生日悖论，并迁移到其他「至少一对」问题。",
        "core_points": ["补集计算", "任意两人组合数", "独立事件的乘法"],
        "prerequisites": ["基本概率", "组合计数"],
        "discussion_question": "为什么「至少一个」的问题通常反过来算更快？",
        "nodes": ["math-probability", "math-combinatorics"],
        "sources": [
            ("Birthday Paradox", "https://brilliant.org/wiki/birthday-paradox/", "Brilliant"),
            ("Probability", "https://www.khanacademy.org/math/probability", "Khan Academy"),
        ],
        "author": "expert",
        "quality": 0.92,
        "likes_ai": 365,
        "comments_ai": 19,
    },
    {
        "type": "EXPLAIN",
        "title": "导数不是公式，是「变化有多快」",
        "summary": "车速表显示的不是总路程，而是此刻的变化率。",
        "body": """车速表显示 60 km/h。它不是在说「你走了 60 公里」，而是在说「此刻你的位置变化速度」。🚗

导数就是这个瞬间速度。平均速度是「一段时间的总变化 / 时间」；让这段时间缩到无限小，就得到瞬时变化率。

极限是这个过程的地基：我们不说「除以 0」，而说「越来越接近 0 时，比值趋近谁」。

微积分把「变化」变成可以计算的东西，所以物理、经济、AI 训练都在用它。""",
        "topic": "数学",
        "difficulty": 3,
        "learn_goal": "从平均变化率过渡到导数，并理解极限在其中的作用。",
        "core_points": ["平均变化率", "极限", "瞬时变化率", "导数的应用"],
        "prerequisites": ["函数与图像", "极限初步"],
        "discussion_question": "如果速度表坏了，你知道总路程和时间，还能算出瞬时速度吗？",
        "nodes": ["math-limit", "math-derivative"],
        "sources": [
            ("Calculus 1", "https://www.khanacademy.org/math/calculus-1", "Khan Academy"),
            ("Calculus", "https://www.3blue1brown.com/topics/calculus", "3Blue1Brown"),
        ],
        "author": "teacher",
        "quality": 0.91,
        "likes_ai": 276,
        "comments_ai": 15,
    },
    {
        "type": "DEBATE",
        "title": "0.999… 到底等不等于 1？这不是 bug",
        "summary": "标准实数里它们相等；真正值得讨论的是无限小数的定义。",
        "body": """网上每隔一段时间就吵一次：0.999… 和 1 之间是不是还差一点点？🤔

在标准实数里，它们相等。三种看法：
1) 1/3 = 0.333…，两边乘 3 得 1 = 0.999…。
2) 设 x=0.999…，10x=9.999…，相减 9x=9，所以 x=1。
3) 实数没有「相邻」的两个数；如果差一个正数，就能找到更近的数，矛盾。

真正值得讨论的是：无限小数到底怎么定义？这依赖极限，而不是「一直写 9 写不完」的直觉。""",
        "topic": "数学",
        "difficulty": 3,
        "learn_goal": "区分「直觉上的无限」与「数学定义的极限」，并能复述一个证明。",
        "core_points": ["无限小数是极限", "实数稠密性", "代数证明与定义证明"],
        "prerequisites": ["极限", "分数与小数"],
        "discussion_question": "如果换一种「非标准」数系，0.999… 还会等于 1 吗？",
        "nodes": ["math-infinity", "math-limit"],
        "sources": [
            ("Infinity", "https://plato.stanford.edu/entries/infinity/", "Stanford Encyclopedia of Philosophy"),
        ],
        "author": "skeptic",
        "quality": 0.9,
        "likes_ai": 389,
        "comments_ai": 31,
    },

    # ---------------- 人工智能 ----------------
    {
        "type": "HOOK",
        "title": "AI 到底是真的理解，还是只是在预测下一个词？",
        "summary": "表面是预测下一个 token，但为了预测准，它必须压缩大量结构。",
        "body": """大模型做的事，表面看就是「根据前面的词，预测下一个词」。🎲

但为了预测得准，它必须在内部压进语法、事实、推理套路。就像你背单词不是为了背，而是为了说出下一句。

「理解」很难定义。它能在新情境里迁移，我们会说有点理解；它只会复述训练语料，我们会说没理解。

所以更稳的问法是：它在哪些任务上表现像理解？在哪些任务上露馅？而不是二选一。""",
        "topic": "人工智能",
        "difficulty": 2,
        "learn_goal": "理解「下一词预测」与「理解」之间的关系，避免二选一。",
        "core_points": ["Token 与下一词预测", "为预测而压缩结构", "理解的操作化定义", "能力与局限要分任务看"],
        "prerequisites": ["无，但知道什么是概率有帮助"],
        "discussion_question": "如果模型从没见过的题也能做对，这算理解还是模式匹配？",
        "nodes": ["ai-next-token", "ai-transformer", "ai-token"],
        "sources": [
            ("Attention Is All You Need", "https://arxiv.org/abs/1706.03762", "arXiv"),
            ("Anthropic Research", "https://www.anthropic.com/research", "Anthropic"),
        ],
        "author": "expert",
        "quality": 0.94,
        "likes_ai": 521,
        "comments_ai": 42,
    },
    {
        "type": "EXPLAIN",
        "title": "神经网络怎么「学」？其实是在下山",
        "summary": "损失函数是一座山，梯度告诉你往哪走，反向传播负责算方向。",
        "body": """把损失函数想成一座山：站得越高，错得越离谱。训练就是找下山的路。⛰️

梯度告诉你「往哪个方向走最陡」。沿着相反方向走一小步，就是梯度下降。步长太大可能跨过山谷，太小又走得慢。

反向传播负责高效算出每个参数的梯度：从输出往回推，链式法则一层层传。

所以「学习」不是把答案存进去，而是把几百万个数字调到一个让损失更小的位置。""",
        "topic": "人工智能",
        "difficulty": 3,
        "learn_goal": "用「下山」比喻解释梯度下降，并说明反向传播在算什么。",
        "core_points": ["损失函数", "梯度下降与学习率", "反向传播", "训练不是存答案"],
        "prerequisites": ["导数/变化率"],
        "discussion_question": "为什么学习率不能一直调大，让训练更快？",
        "nodes": ["ai-gradient-descent", "ai-backprop"],
        "sources": [
            ("Neural Networks", "https://www.3blue1brown.com/topics/neural-networks", "3Blue1Brown"),
            ("Deep Learning Book", "https://www.deeplearningbook.org/", "MIT Press"),
        ],
        "author": "teacher",
        "quality": 0.93,
        "likes_ai": 444,
        "comments_ai": 27,
    },
    {
        "type": "DEBATE",
        "title": "大模型的幻觉，是 bug 还是必然？",
        "summary": "它被训练成「说得像」，不是「保证真」。",
        "body": """模型被训练成「把下一个词说得像样」，不是「说真话」。这两件事大部分时候重合，但不总重合。🎭

当它不知道答案时，最像样的下一个词可能是一个自信的错误。这就是幻觉。

有几种缓解：检索增强（先查资料再说）、工具调用、让模型承认不确定、用外部评估。

但要求「零幻觉」不现实；更现实的是：关键场景必须可核查、可追责、有人兜底。""",
        "topic": "人工智能",
        "difficulty": 3,
        "learn_goal": "理解幻觉的机制来源，并区分「减少」与「消灭」。",
        "core_points": ["概率式生成", "不确定性下的自信错误", "检索/工具/评估", "关键场景要可核查"],
        "prerequisites": ["下一词预测"],
        "discussion_question": "如果让模型永远回答「我不知道」，它会更可靠还是更没用？",
        "nodes": ["ai-hallucination", "ai-next-token"],
        "sources": [
            ("Anthropic Research", "https://www.anthropic.com/research", "Anthropic"),
            ("Retrieval-Augmented Generation", "https://arxiv.org/abs/2005.11401", "arXiv"),
        ],
        "author": "skeptic",
        "quality": 0.92,
        "likes_ai": 468,
        "comments_ai": 35,
    },
    {
        "type": "ADVANCED",
        "title": "RAG 为什么能救大模型的幻觉？",
        "summary": "先检索自己的资料，再让模型基于资料回答；上限取决于资料库。",
        "body": """RAG = 检索 + 生成。先把你自己的资料切成块，变成向量存起来；提问时先搜最相关的几块，再让模型基于它们回答。🔎

向量检索靠「语义接近」：问「怎么退款」也能找到写着「售后流程」的段落，而不只是关键词匹配。

但它不是万能药：检索错了，模型会一本正经地基于错资料回答。所以来源、切块、召回率都要评估。

一句工程经验：RAG 的上限，往往取决于你的资料库质量，而不是模型多大。""",
        "topic": "人工智能",
        "difficulty": 4,
        "learn_goal": "能画出 RAG 的检索→生成流程，并说出两个失败点。",
        "core_points": ["切块与向量化", "语义检索", "检索错误会传染", "资料质量决定上限"],
        "prerequisites": ["向量/相似度的基本概念"],
        "discussion_question": "如果资料库本身过时了，RAG 会变得更可靠还是更危险？",
        "nodes": ["ai-rag", "ai-embedding"],
        "sources": [
            ("Retrieval-Augmented Generation", "https://arxiv.org/abs/2005.11401", "arXiv"),
            ("pgvector", "https://github.com/pgvector/pgvector", "GitHub"),
        ],
        "author": "practitioner",
        "quality": 0.94,
        "likes_ai": 312,
        "comments_ai": 20,
    },

    # ---------------- 物理学 ----------------
    {
        "type": "HOOK",
        "title": "为什么天空是蓝的？不是反射海洋的颜色",
        "summary": "蓝光更容易被空气分子散射，红光更容易直穿。",
        "body": """阳光包含各种颜色。穿过大气时，短波长的蓝光更容易被空气分子散射，长波长的红光更容易直穿。🌤️

这叫瑞利散射，强度大致和波长的四次方成反比——蓝光波长更短，被散射得更厉害。

你抬头看到的是「从四面八方散射进你眼睛的蓝光」，不是海洋反射。日落时路径变长，蓝光被散得差不多，剩下红橙。""",
        "topic": "物理学",
        "difficulty": 1,
        "learn_goal": "用瑞利散射解释天空颜色与日落变红。",
        "core_points": ["白光包含多色", "短波散射更强", "四次方反比", "日落光程更长"],
        "prerequisites": ["光是一种波"],
        "discussion_question": "为什么火星上的天空偏红/棕，而不是蓝色？",
        "nodes": ["phy-rayleigh", "phy-light"],
        "sources": [
            ("Why Is the Sky Blue?", "https://en.wikipedia.org/wiki/Rayleigh_scattering", "Wikipedia"),
        ],
        "author": "teacher",
        "quality": 0.93,
        "likes_ai": 602,
        "comments_ai": 21,
    },
    {
        "type": "EXPLAIN",
        "title": "熵为什么只增不减？",
        "summary": "不是有一条力推着它，而是「乱」对应的微观状态多得多。",
        "body": """把一副打乱的牌摇回刚开封的顺序，几乎不可能；反过来很容易。🎴

熵可以粗略理解为「微观状态有多少种」。越混乱，对应的排列方式越多，系统自然更容易落在那些状态上。

热力学第二定律说：孤立系统的总熵不减少。注意是「总」，局部可以变整齐——冰箱就是这样，代价是外面更乱。

所以时间箭头不是一条物理公式硬塞给我们的，而是概率和统计的结果。""",
        "topic": "物理学",
        "difficulty": 3,
        "learn_goal": "用微观状态数解释熵增，并说明为什么局部可以变有序。",
        "core_points": ["熵与微观状态数", "孤立系统总熵不减", "局部有序的代价", "时间箭头的统计解释"],
        "prerequisites": ["能量与热的基本概念"],
        "discussion_question": "生命一直在变有序，这违反热力学第二定律吗？",
        "nodes": ["phy-entropy", "phy-thermo"],
        "sources": [
            ("Entropy", "https://en.wikipedia.org/wiki/Entropy", "Wikipedia"),
            ("Second law of thermodynamics", "https://en.wikipedia.org/wiki/Second_law_of_thermodynamics", "Wikipedia"),
        ],
        "author": "expert",
        "quality": 0.93,
        "likes_ai": 358,
        "comments_ai": 26,
    },
    {
        "type": "HOOK",
        "title": "时间变慢是真的，GPS 每天都在用",
        "summary": "速度与引力都会改变时钟走速，这不是比喻。",
        "body": """速度越快，时间过得越慢；引力越强，时间也越慢。这不是比喻，是测量结果。⏱️

狭义相对论里，光速对所有观察者都一样，为了保住这条，时间和空间必须一起调整。卫星上的钟和地面钟就会有差异。

GPS 如果不修正相对论效应，定位每天会偏出好几公里。

所以「现在几点」不是绝对的，它取决于你在哪、跑多快。""",
        "topic": "物理学",
        "difficulty": 3,
        "learn_goal": "知道相对论效应是工程事实，并能说出 GPS 为什么必须修正。",
        "core_points": ["光速不变", "时间与空间一起调整", "卫星钟差", "GPS 的工程修正"],
        "prerequisites": ["速度与加速度"],
        "discussion_question": "如果光速不是常数，相对论还需要吗？",
        "nodes": ["phy-relativity", "phy-spacetime"],
        "sources": [
            ("Relativity", "https://en.wikipedia.org/wiki/Theory_of_relativity", "Wikipedia"),
            ("GPS.gov", "https://www.gps.gov/", "U.S. Government"),
        ],
        "author": "teacher",
        "quality": 0.91,
        "likes_ai": 433,
        "comments_ai": 18,
    },
    {
        "type": "ADVANCED",
        "title": "量子纠缠不能让你超光速打电话",
        "summary": "测量结果看起来随机，只有对比两边记录才能发现相关性。",
        "body": """两个粒子纠缠，测一个会立刻确定另一个的状态——但「立刻」不能用来传信息。📡

因为你测出什么，是随机的；对方只看自己的粒子，看到的也像随机结果。要对比两边的记录，才能发现相关性，而对比必须走普通通信。

纠缠真正有用的是量子计算、量子密钥分发，不是「瞬间传话」。

所以「鬼魅般的超距作用」吓人，但不违反因果。""",
        "topic": "物理学",
        "difficulty": 4,
        "learn_goal": "理解纠缠的相关性与可通信性的区别。",
        "core_points": ["纠缠是联合状态", "单边测量结果随机", "对比需要经典通信", "不能超光速传信息"],
        "prerequisites": ["概率与量子态的基本概念"],
        "discussion_question": "如果两边同时测量，为什么仍不能用来同步时钟？",
        "nodes": ["phy-quantum", "phy-entanglement"],
        "sources": [
            ("Quantum Entanglement", "https://plato.stanford.edu/entries/qt-entangle/", "Stanford Encyclopedia of Philosophy"),
        ],
        "author": "skeptic",
        "quality": 0.9,
        "likes_ai": 267,
        "comments_ai": 29,
    },

    # ---------------- 生物学 ----------------
    {
        "type": "HOOK",
        "title": "为什么你会打哈欠？答案可能不是「困了」",
        "summary": "打哈欠有反射机制，但「为什么」仍有多种假说。",
        "body": """打哈欠会传染，连看别人打哈欠都想打。😪

常见解释有：大脑缺氧、体温调节、社交同步。但科学界没有单一结论，不同研究支持不同机制。

能确定的是：哈欠涉及面部肌肉和自主神经反射，不是简单的「懒」。

所以遇到「为什么」的问题，先分清：哪些是确定机制，哪些还是假说。""",
        "topic": "生物学",
        "difficulty": 1,
        "learn_goal": "区分打哈欠的确定机制与未定假说，建立「不确定性标注」习惯。",
        "core_points": ["哈欠是神经反射", "多种功能假说", "科学结论有证据等级"],
        "prerequisites": ["无"],
        "discussion_question": "为什么看到别人打哈欠，你也想打？",
        "nodes": ["bio-reflex", "bio-nervous"],
        "sources": [
            ("Why Do We Yawn?", "https://www.healthline.com/health/why-do-we-yawn", "Healthline"),
        ],
        "author": "beginner",
        "quality": 0.85,
        "likes_ai": 356,
        "comments_ai": 20,
    },
    {
        "type": "EXPLAIN",
        "title": "DNA 到蛋白质：生命最像「程序」的地方",
        "summary": "转录、翻译、折叠；基因不是「一个基因一个性状」。",
        "body": """DNA 存的是碱基序列，像一份用 4 个字母写成的说明书。🧬

转录：DNA → mRNA；翻译：mRNA 每 3 个碱基对应一个氨基酸，核糖体把氨基酸串成蛋白质。

所以「基因决定性状」不准确。基因决定的是蛋白质的序列或调控，环境、修饰、其他基因都会影响最后结果。

中心法则描述信息流的方向，但不是「一个基因一个性状」那么简单。""",
        "topic": "生物学",
        "difficulty": 2,
        "learn_goal": "复述 DNA→mRNA→蛋白质的流程，并纠正「一个基因一个性状」。",
        "core_points": ["转录", "密码子与翻译", "蛋白质折叠", "性状受多因素影响"],
        "prerequisites": ["细胞与分子基础"],
        "discussion_question": "为什么同一个 DNA，在不同细胞里会长成不同的样子？",
        "nodes": ["bio-dna", "bio-protein"],
        "sources": [
            ("Translation: DNA to mRNA to Protein", "https://www.nature.com/scitable/topicpage/translation-dna-to-mrna-to-protein-393/", "Nature Scitable"),
        ],
        "author": "expert",
        "quality": 0.92,
        "likes_ai": 298,
        "comments_ai": 17,
    },
    {
        "type": "EXPLAIN",
        "title": "免疫系统怎么「记住」病毒？",
        "summary": "第一次慢，第二次快；疫苗训练的是记忆，不是直接杀毒。",
        "body": """第一次遇到病毒，免疫系统要花时间认人、造武器。第二次，记忆细胞直接拿出方案。🛡️

疫苗的原理就是提前给免疫系统看「通缉令」，但不让你真生病。它训练的是免疫记忆，不是直接杀毒。

免疫记忆会随时间减弱，病毒也会变异，所以有些疫苗要更新。

这也解释了为什么「感染一次就终身免疫」不总成立。""",
        "topic": "生物学",
        "difficulty": 2,
        "learn_goal": "解释初次应答与记忆应答的差异，以及疫苗为什么需要更新。",
        "core_points": ["初次免疫应答较慢", "记忆细胞", "疫苗训练免疫记忆", "变异与免疫逃逸"],
        "prerequisites": ["病原体与免疫的基本概念"],
        "discussion_question": "为什么抗体检测阳性，不一定等于你不会再感染？",
        "nodes": ["bio-immune", "bio-memory-cell"],
        "sources": [
            ("Immunology", "https://www.nature.com/scitable/topicpage/immunology/", "Nature Scitable"),
            ("Vaccines and Immunization", "https://www.who.int/news-room/questions-and-answers/item/vaccines-and-immunization-what-is-vaccination", "WHO"),
        ],
        "author": "teacher",
        "quality": 0.92,
        "likes_ai": 344,
        "comments_ai": 23,
    },
    {
        "type": "DEBATE",
        "title": "进化不是「变强」，而是「更适应当下」",
        "summary": "没有高级方向，只有当下环境里的繁殖成功率。",
        "body": """「进化」这个词容易误导：它不是朝着更高级、更强走。🧭

自然选择只看一件事：在当前环境里，哪些变异让个体留下更多可育后代。环境一变，昨天的优势可能变成负担。

抗生素耐药不是细菌「努力变强」，而是耐药个体在药物压力下活下来并繁殖。

所以进化没有目标，也没有终点；它是对环境的适配，而且常常伴随取舍。""",
        "topic": "生物学",
        "difficulty": 2,
        "learn_goal": "纠正「进化=进步」的误解，用繁殖成功率解释适应。",
        "core_points": ["自然选择看繁殖成功率", "环境决定优势方向", "耐药性是选择结果", "进化没有目标"],
        "prerequisites": ["遗传变异的基本概念"],
        "discussion_question": "如果环境一千年不变，进化会停止吗？",
        "nodes": ["bio-evolution", "bio-selection"],
        "sources": [
            ("Evolution", "https://en.wikipedia.org/wiki/Evolution", "Wikipedia"),
        ],
        "author": "skeptic",
        "quality": 0.91,
        "likes_ai": 321,
        "comments_ai": 28,
    },

    # ---------------- 心理学 ----------------
    {
        "type": "HOOK",
        "title": "为什么刷手机停不下来？不是因为你意志力差",
        "summary": "可变奖励 + 快速切换，让「停下」变成需要主动做的决定。",
        "body": """短视频把「下一次可能有惊喜」做得非常顺滑：滑一下，立刻有新刺激。🎰

这利用的是可变奖励和注意力切换，不等于临床意义上的成瘾。但机制确实让人更难停下来。

设计上可以反着来：关掉自动播放、把手机放远、给刷设定时器。不是靠骂自己。

理解机制的目的，是拿回选择权，而不是给自己贴标签。""",
        "topic": "心理学",
        "difficulty": 1,
        "learn_goal": "用可变奖励与注意力切换解释「停不下来」，并给出一个环境改造动作。",
        "core_points": ["可变奖励", "注意力切换", "不等于临床成瘾", "用环境设计替代自责"],
        "prerequisites": ["无"],
        "discussion_question": "如果平台去掉「下一页自动加载」，你的使用时间会变短吗？",
        "nodes": ["psy-attention", "psy-reward"],
        "sources": [
            ("Attention", "https://www.apa.org/topics/attention", "American Psychological Association"),
        ],
        "author": "teacher",
        "quality": 0.9,
        "likes_ai": 588,
        "comments_ai": 33,
    },
    {
        "type": "EXPLAIN",
        "title": "记忆不是录像，是每次重播都重新剪辑",
        "summary": "回忆是重建，不是回放；所以提问方式会改变你记得什么。",
        "body": """你记得的「昨天」，不是原始录像，而是大脑根据碎片重建的版本。🎞️

每次回忆都会受当前情绪、后来信息影响，甚至被提问方式带偏。目击者证词不可靠，部分原因就在这里。

这不是说记忆全是假的，而是说它有重构性。重要事情用外部记录，比反复回忆靠谱。

学习时也一样：主动检索会留下更牢的痕迹，被动重读容易产生「我懂了」的错觉。""",
        "topic": "心理学",
        "difficulty": 2,
        "learn_goal": "理解记忆的重构性，并把它应用到学习与记录习惯。",
        "core_points": ["记忆是重建", "后来信息会污染记忆", "主动检索优于重读", "重要信息外部记录"],
        "prerequisites": ["无"],
        "discussion_question": "如果你反复跟朋友讲同一件事，记忆会变得更准还是更偏？",
        "nodes": ["psy-memory", "psy-forgetting"],
        "sources": [
            ("Memory", "https://www.apa.org/topics/memory", "American Psychological Association"),
        ],
        "author": "expert",
        "quality": 0.92,
        "likes_ai": 402,
        "comments_ai": 19,
    },
    {
        "type": "EXPLAIN",
        "title": "间隔复习为什么比熬夜刷题有效？",
        "summary": "在快忘的时候检索一次，记忆会被重新加固。",
        "body": """同样学 4 小时，集中一次 vs 分成 4 天，后者记得更久。这叫间隔效应。📅

原因之一是「遗忘」本身有价值：每次快要忘的时候再想起来，记忆被重新加固。

加上检索练习（合上书自己回想/做题），比重复阅读更有效，因为它逼你从记忆里取东西。

所以复习不是「再看一遍」，而是「在快忘的时候，自己拿出来一次」。""",
        "topic": "心理学",
        "difficulty": 1,
        "learn_goal": "能设计一个「间隔 + 检索」的复习节奏，而不是只重读。",
        "core_points": ["间隔效应", "临近遗忘时提取", "检索练习", "重读的熟悉感陷阱"],
        "prerequisites": ["无"],
        "discussion_question": "为什么「看懂了」不等于「考试时能写出来」？",
        "nodes": ["psy-spacing", "psy-testing"],
        "sources": [
            ("Spacing and Interleaving", "https://www.learningscientists.org/blog/2016/8/25-1", "The Learning Scientists"),
            ("Memory", "https://www.apa.org/topics/memory", "American Psychological Association"),
        ],
        "author": "practitioner",
        "quality": 0.93,
        "likes_ai": 476,
        "comments_ai": 25,
    },
    {
        "type": "DEBATE",
        "title": "意志力是有限资源吗？这个说法正在被挑战",
        "summary": "「意志力像电池」流传很广，但研究结果并不一致。",
        "body": """「意志力像电池，用完就没了」这个说法流传很广，但研究并不一致。🔋

有些实验支持「自我损耗」，也有重复实验失败、效应变小。关键可能在于你相不相信意志力有限。

更稳的做法：别把改变全押在意志力上，改环境和习惯。把想做的事变容易，把不想做的事变麻烦。

所以与其问「我够不够自律」，不如问「我能不能把默认选项改掉」。""",
        "topic": "心理学",
        "difficulty": 3,
        "learn_goal": "知道「意志力有限」不是定论，并学会用环境设计降低对意志力的依赖。",
        "core_points": ["自我损耗模型有争议", "重复实验的重要性", "环境设计", "习惯替代意志力"],
        "prerequisites": ["动机的基本概念"],
        "discussion_question": "如果意志力不是有限的，为什么改变习惯仍然很难？",
        "nodes": ["psy-willpower", "psy-motivation"],
        "sources": [
            ("The Strength Model of Self-Control", "https://doi.org/10.1111/j.1467-8721.2007.00534.x", "Current Directions in Psychological Science"),
        ],
        "author": "skeptic",
        "quality": 0.9,
        "likes_ai": 254,
        "comments_ai": 24,
    },
]


def cover_for(topic: str) -> dict:
    domain = DOMAINS.get(topic, DOMAINS["计算机科学"])
    return {
        "emoji": domain["emoji"],
        "gradient": domain["gradient"],
        "pattern": domain["pattern"],
    }


for _post in POSTS:
    _post["cover"] = cover_for(_post["topic"])
    _post["domain"] = _post["topic"]
    _post["ai_generated"] = True
    _post["provider"] = "seed-curated"
    _post["model"] = "human-reviewed-seed"
    _post["status"] = "published"
