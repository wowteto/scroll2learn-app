import type { Metadata } from "next";

import { LegalLayout } from "@/components/legal/legal-layout";

export const metadata: Metadata = { title: "退款条款" };

export default function RefundPage() {
  return (
    <LegalLayout title="退款条款" updated="2026-12-09">
      <h2 className="text-base font-bold">1. 当前状态：免费内测</h2>
      <p>
        当前刷学 MVP 不收取费用，没有订阅、自动续费或隐藏扣款。你不需要绑定支付方式，
        也不会因为使用 AI 讨论、教材或测验而被收费。
      </p>
      <h2 className="text-base font-bold">2. 未来如果开通付费</h2>
      <p>
        如果未来推出付费订阅，会在购买前明确展示价格、周期、自动续费规则和取消方式；
        未明确同意不会扣费。计划规则：
      </p>
      <ul className="list-disc space-y-1 pl-5">
        <li>购买后 7 天内且未使用付费功能，可申请全额退款；</li>
        <li>已使用部分按实际使用周期比例退款，已消耗的 AI 成本不退；</li>
        <li>自动续费可随时关闭，关闭后到期不再扣费；</li>
        <li>退款申请渠道会在正式付费页面公布，并在 7 个工作日内处理。</li>
      </ul>
      <h2 className="text-base font-bold">3. 第三方费用</h2>
      <p>
        你自己购买的模型 API、云服务或 TinyFish 自动化额度由对应服务商计费，刷学不代收也不退款。
      </p>
      <h2 className="text-base font-bold">4. 联系与争议</h2>
      <p>
        正式商业上线前会补充运营主体、联系邮箱与适用法律。当前内测阶段的退款问题可通过项目维护者处理。
      </p>
    </LegalLayout>
  );
}
