import type { Metadata } from "next";

import { LegalLayout } from "@/components/legal/legal-layout";

export const metadata: Metadata = { title: "隐私通知" };

export default function PrivacyPage() {
  return (
    <LegalLayout title="隐私通知" updated="2026-12-09">
      <h2 className="text-base font-bold">1. 我们收集什么</h2>
      <p>
        匿名账户标识、显示名称；注册后还包括邮箱和密码哈希（不保存明文密码）。
        学习行为包括阅读、点赞、收藏、评论、测验、复习、刷动停留与快速划走信号。
        你主动导入的教材文本、课时内容与阅读进度。
      </p>
      <h2 className="text-base font-bold">2. 用来做什么</h2>
      <p>
        提供信息流推荐、学习脉冲、掌握度与复习安排；展示 AI 人格讨论；同步你在不同设备上的学习进度；
        防止滥用并排查故障。不会出售你的个人数据。
      </p>
      <h2 className="text-base font-bold">3. AI 与第三方处理</h2>
      <p>
        当你发表评论或请求 AI 回复时，帖子内容、你的评论与人格设置可能发送给模型供应商（当前为
        Cloudflare Workers AI）以生成回复。联网检索可能把查询发送给搜索供应商（当前为 TinyFish）。
        导入教材默认只保存在你的账户内，不会自动发送给模型或公开。
      </p>
      <h2 className="text-base font-bold">4. 保存与删除</h2>
      <p>
        数据保存在应用数据库中，直到你删除账户。你可以在「我的 → 删除账户」永久删除账户及其学习记录、
        评论、AI 记忆和教材。删除不可恢复。
      </p>
      <h2 className="text-base font-bold">5. 你的选择</h2>
      <p>
        你可以先匿名体验、随时绑定邮箱保存进度，或不使用 AI 讨论功能。阅读与点赞只作为兴趣信号，
        不会被当作已掌握。
      </p>
      <h2 className="text-base font-bold">6. 安全边界</h2>
      <p>
        我们使用 JWT、密码哈希与用户隔离；但任何在线服务都无法承诺绝对安全。请勿在评论或教材中上传
        身份证号、银行卡、密码等敏感信息。
      </p>
    </LegalLayout>
  );
}
