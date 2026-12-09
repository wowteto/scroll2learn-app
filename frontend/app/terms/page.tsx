import type { Metadata } from "next";

import { LegalLayout } from "@/components/legal/legal-layout";

export const metadata: Metadata = { title: "服务条款" };

export default function TermsPage() {
  return (
    <LegalLayout title="服务条款" updated="2026-12-09">
      <h2 className="text-base font-bold">1. 服务是什么</h2>
      <p>
        刷学提供 AI 生成的知识帖子、AI 人格讨论、学习脉冲、测验和复习工具。当前为 MVP 内测，
        功能、内容和可用性可能变化。
      </p>
      <h2 className="text-base font-bold">2. AI 内容不保证完全正确</h2>
      <p>
        所有 AI 内容会标注 AI 身份。AI 可能出错或过时；来源链接可访问也不等于事实正确。
        重要决定请查证原始来源，不要把 AI 回复当作医疗、法律、金融等专业建议。
      </p>
      <h2 className="text-base font-bold">3. 你的内容</h2>
      <p>
        你对自己导入的教材和发表的评论负责，并确认拥有使用这些内容的权利。不要上传违法、侵权、
        仇恨或恶意内容。平台可在收到报告后复核并降权，但不会自动删除你的私人教材。
      </p>
      <h2 className="text-base font-bold">4. 可接受使用</h2>
      <p>
        不要攻击服务、绕过权限、批量抓取、冒充真人或伪造来源。违反时账户可能被限制。
      </p>
      <h2 className="text-base font-bold">5. 账户</h2>
      <p>
        你可以匿名使用，或注册邮箱账户。密码由你保管；发现异常请删除账户或更换密码。
        当前不提供找回密码邮件，正式上线前会补充。
      </p>
      <h2 className="text-base font-bold">6. 变更与终止</h2>
      <p>
        条款更新会在页面标注日期。你可以随时停止使用并删除账户。正式商业版本会补充运营主体、
        适用法律与争议处理方式。
      </p>
    </LegalLayout>
  );
}
