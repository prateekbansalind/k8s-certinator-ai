"use client";

import { useAgent, useCopilotKit } from "@copilotkit/react-core/v2";

const PROMPTS = [
  "What topics are covered in the CKA exam?",
  "I have 10 weeks and 12 hours/week. Create a CKS study plan.",
  "Give me 10 practice questions on CKAD application deployment.",
  "Quiz me on Kubernetes RBAC and NetworkPolicies.",
];

export default function PromptChips() {
  const { agent } = useAgent({ agentId: "my_agent" });
  const { copilotkit } = useCopilotKit();

  async function send(text: string) {
    agent.addMessage({
      id: crypto.randomUUID(),
      role: "user",
      content: text,
    });
    try {
      await copilotkit.runAgent({ agent });
    } catch (err) {
      console.error("[PromptChips] runAgent failed", err);
    }
  }

  return (
    <div className="prompt-chips-section">
      <p className="prompt-chips-label">Try asking:</p>
      <div className="prompt-chips-list">
        {PROMPTS.map((text) => (
          <button
            key={text}
            type="button"
            className="prompt-chip"
            onClick={() => send(text)}
          >
            &ldquo;{text}&rdquo;
          </button>
        ))}
      </div>
    </div>
  );
}
