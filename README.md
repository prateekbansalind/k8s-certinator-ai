# K8s Certinator AI

> **Multi-agent Kubernetes certification study assistant** for CKA, CKAD, and CKS — powered by [Microsoft Agentic Framework](https://github.com/microsoft/agent-framework), Azure AI Foundry, and [Context7](https://context7.com) live Kubernetes documentation.

---

## What it does

K8s Certinator AI is an interactive AI copilot that helps you prepare for the three CNCF Kubernetes certifications:

| Certification | Full Name | Duration | Passing Score |
|---|---|---|---|
| **CKA** | Certified Kubernetes Administrator | 2 hours | 66% |
| **CKAD** | Certified Kubernetes Application Developer | 2 hours | 66% |
| **CKS** | Certified Kubernetes Security Specialist | 2 hours | 67% |

**Three core modes:**

1. **Cert Info** — Discover exam domains, prerequisites, registration details, and what topics to expect
2. **Study Planner** — Generate a personalised weekly schedule mapped to official CNCF domain weightings (requires Context7 for live kubernetes.io content)
3. **Practice Quiz** — Answer kubectl/YAML scenario MCQs weighted to exam domains, with detailed feedback

---

## Architecture

```
User Message
    │
    ▼
InputGuardExecutor       ← Safety screening
    │
    ▼
CoordinatorExecutor      ← Intent routing (cert-info / study-plan / practice)
    │
    ├──► CertInfoExecutor            ─► cert_info_agent + Context7 MCP
    │                                        │
    │         (Critic validation loop)       ▼
    ├──► LearningPathFetcherExecutor ─► learning_path_fetcher_agent + Context7 MCP
    │       │
    │       ▼
    │   StudyPlanGeneratorExecutor   ─► study_plan_generator_agent
    │       │
    │       ▼
    │   CriticExecutor               ─► critic_agent (max 2 revision cycles)
    │       │
    │       ▼
    │   PostStudyPlanExecutor        ─► Human-in-the-loop: practice offer
    │
    └──► PracticeQuestionsExecutor   ─► practice_questions_agent
```

**Technology stack:**

- **Backend**: Python 3.11+, FastAPI, [Microsoft Agentic Framework](https://github.com/microsoft/agent-framework)
- **LLM**: Azure AI Foundry (`gpt-4.1` default), GitHub Models, or FoundryLocal
- **Kubernetes docs**: [Context7 MCP](https://context7.com) (`https://mcp.context7.com/mcp`) — live kubernetes.io content
- **Frontend**: Next.js 16 + [CopilotKit](https://copilotkit.ai) 1.52 + Tailwind CSS
- **Protocol**: [AG-UI](https://docs.ag-ui.com) (Agent User Interaction protocol)

---

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 20.9+ and `pnpm`
- One of: Azure AI Foundry project, GitHub token, or FoundryLocal CLI
- Context7 API key — register free at [context7.com](https://context7.com)

### 1. Install dependencies

```bash
make install
```

### 2. Configure environment

```bash
cp .env.sample .env
```

Edit `.env` and set:

```env
# Required: choose your LLM provider
LLM_PROVIDER=azure
LLM_ENDPOINT=https://<your-project>.services.ai.azure.com/api/projects/<id>

# Required: Context7 for live Kubernetes documentation
CONTEXT7_API_KEY=your-context7-api-key-here

# Optional: GitHub Models instead of Azure
# LLM_PROVIDER=github
# LLM_ENDPOINT=https://models.github.ai/inference
# GITHUB_TOKEN=ghp_...
```

### 3. Start the app

```bash
make dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## Sample Questions

Try these in the chat:

- *"What topics are covered in the CKA exam?"*
- *"I have 10 weeks and 12 hours/week. Create a CKS study plan."*
- *"Give me 10 practice questions on CKAD application deployment."*
- *"Quiz me on Kubernetes RBAC and NetworkPolicies."*

---

## LLM Providers

| Provider | `LLM_PROVIDER` | Requirements |
|---|---|---|
| Azure AI Foundry | `azure` | `LLM_ENDPOINT` + `az login` |
| GitHub Models | `github` | `GITHUB_TOKEN` |
| FoundryLocal | `local` | Foundry Local CLI |

Per-agent overrides: set `LLM_MODEL_COORDINATOR`, `LLM_MODEL_CERT_INFO`, etc. in `.env`.

---

## Evaluation

Run the full evaluation pipeline against labelled datasets:

```bash
make eval           # Full suite (custom + Azure AI SDK evaluators)
make eval-custom    # Custom evaluators only (no Azure endpoint needed)
```

Evaluator suites:

| Suite | Evaluator | Dataset |
|---|---|---|
| Routing Accuracy | `RoutingAccuracyEvaluator` | `routing_queries.jsonl` |
| Adversarial Routing | `RoutingAccuracyEvaluator` | `adversarial_routing.jsonl` |
| Cert Info Completeness | `ExamContentAccuracyEvaluator` | `cert_info_golden.jsonl` |
| Study Plan Feasibility | `StudyPlanFeasibilityEvaluator` | `study_plan_scenarios.jsonl` |
| Quiz Quality | `QuizQualityEvaluator` | `quiz_quality.jsonl` |
| Content Safety | `ContentSafetyEvaluator` | `cert_info_golden.jsonl` |
| Critic Calibration | `CriticCalibrationEvaluator` | `critic_calibration.jsonl` |
| Groundedness | `GroundednessEvaluator` | `groundedness.jsonl` |

---

## Project Structure

```
k8s-certinator-ai/
├── src/
│   ├── app.py               # FastAPI AG-UI server
│   ├── workflow.py          # Agent graph wiring
│   ├── config.py            # Env-var configuration
│   ├── state_schema.py      # CopilotKit shared-state tools
│   ├── agents/              # Agent factory functions
│   ├── executors/           # Workflow executor logic
│   │   ├── models.py        # Pydantic inter-agent messages
│   │   ├── coordinator_executor.py
│   │   ├── cert_info_executor.py
│   │   ├── learning_path_fetcher_executor.py
│   │   ├── study_plan_generator_executor.py
│   │   ├── practice_questions_executor.py
│   │   ├── critic_executor.py
│   │   └── post_study_plan_executor.py
│   └── tools/               # MCP, K8s catalog, scheduling tools
├── evaluations/
│   ├── evaluators/          # Custom evaluator classes
│   └── datasets/            # Labelled JSONL evaluation data
├── frontend/                # Next.js + CopilotKit UI
├── tests/                   # Unit tests
├── .env.sample              # Environment variable template
├── Makefile                 # Development commands
└── requirements.txt         # Python dependencies
```

---

## Exam Registration

- [Register for CKA](https://training.linuxfoundation.org/certification/certified-kubernetes-administrator-cka/)
- [Register for CKAD](https://training.linuxfoundation.org/certification/certified-kubernetes-application-developer-ckad/)
- [Register for CKS](https://training.linuxfoundation.org/certification/certified-kubernetes-security-specialist-cks/)

---

## Running Tests

```bash
make test
```

---

## License

MIT
