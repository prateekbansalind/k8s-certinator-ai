"""
K8s Certinator AI — Workflow Graph Builder

Constructs the MAF graph-based workflow that wires the Coordinator
executor to specialist executors, with a shared CriticExecutor node
that validates output and can loop back for revision.

Graph topology::

    InputGuardExecutor (start)
        │  (regex safety gate — blocks injections / harmful content)
        ▼
    CoordinatorExecutor
        │
        └── switch-case on RoutingDecision.route:
              ├── "certification-info"  → CertInfoExecutor  ──► CriticExecutor
              │                                                    ├── PASS → emit
              │                                                    └── FAIL → revision
              │
              ├── "study-plan-generator" → LearningPathFetcherExecutor
              │                                 │ (LearningPathsData)
              │                                 ▼
              │                          StudyPlanGeneratorExecutor ──► CriticExecutor
              │                                                            ├── PASS → PostStudyPlanExecutor
              │                                                            │             ├── HITL YES → PracticeQuestionsExecutor
              │                                                            │             └── HITL NO  → end
              │                                                            └── FAIL → revision
              │
              ├── "practice-questions"   → PracticeQuestionsExecutor (HITL quiz loop)
              │                                 ├── PASS  → congratulations (terminal)
              │                                 └── FAIL  → HITL study plan offer
              │                                       ├── YES → LearningPathFetcher pipeline
              │                                       └── NO  → end
              │
              └── default      → GeneralExecutor
"""

import logging
import os
from typing import Any

from agent_framework import (
    AgentRunResponseUpdate,
    AgentRunUpdateEvent,
    Case,
    Default,
    Role,
    TextContent,
    WorkflowBuilder,
    WorkflowContext,
    WorkflowViz,
    executor,
)
from azure.identity.aio import DefaultAzureCredential

from agents import (
    create_cert_info_agent,
    create_coordinator_agent,
    create_critic_agent,
    create_learning_path_fetcher_agent,
    create_practice_agent,
    create_study_plan_agent,
)
from config import (
    GENERATE_WORKFLOW_VISUALIZATION,
    LLM_ENDPOINT,
    LLM_PROVIDER,
)
from executors.cert_info_executor import CertInfoExecutor
from executors.coordinator_executor import CoordinatorExecutor
from executors.critic_executor import CriticExecutor
from executors.input_guard_executor import InputGuardExecutor
from executors.learning_path_fetcher_executor import LearningPathFetcherExecutor
from executors.models import (
    ApprovedStudyPlanOutput,
    RevisionRequest,
    RoutingDecision,
    StudyPlanFromQuizRequest,
)
from executors.post_study_plan_executor import PostStudyPlanExecutor
from executors.practice_questions_executor import PracticeQuestionsExecutor
from executors.study_plan_generator_executor import StudyPlanGeneratorExecutor
from tools.mcp import create_k8s_docs_mcp_tool
from tools.schedule import schedule_study_plan

logger = logging.getLogger(__name__)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── Routing condition helpers ─────────────────────────────────────────────

def _is_route(expected: str):
    def condition(msg: Any) -> bool:
        return isinstance(msg, RoutingDecision) and msg.route == expected
    return condition


def _revision_for(executor_id: str):
    def condition(msg: Any) -> bool:
        return (
            isinstance(msg, RevisionRequest)
            and msg.source_executor_id == executor_id
        )
    return condition


def _is_approved_study_plan(msg: Any) -> bool:
    return isinstance(msg, ApprovedStudyPlanOutput)


def _is_study_plan_from_quiz(msg: Any) -> bool:
    return isinstance(msg, StudyPlanFromQuizRequest)


# ── Workflow visualization ────────────────────────────────────────────────

def _generate_workflow_visualization(workflow: Any) -> None:
    print("Generating workflow visualization...")
    viz = WorkflowViz(workflow)
    print("Mermaid string: \n=======")
    print(viz.to_mermaid())
    print("=======")
    svg_path = os.path.join(_PROJECT_ROOT, "workflow.svg")
    svg_file = viz.export(filename=svg_path, format="svg")
    print(f"SVG file saved to: {svg_file}")


# ── General-response handler (function-based executor) ────────────────────

@executor(id="general-executor")
async def general_handler(
    decision: RoutingDecision,
    ctx: WorkflowContext,
) -> None:
    """Emit the Coordinator's direct response for general queries."""
    from uuid import uuid4

    text = decision.response or "How can I help you with Kubernetes certification preparation today?"
    await ctx.add_event(
        AgentRunUpdateEvent(
            "general-executor",
            data=AgentRunResponseUpdate(
                contents=[TextContent(text=text)],
                role=Role.ASSISTANT,
                response_id=str(uuid4()),
            ),
        )
    )


# ── Workflow factory ──────────────────────────────────────────────────────

async def build_workflow():
    """Create all agents and assemble the K8s Certinator AI workflow graph."""
    use_azure = LLM_PROVIDER == "azure"
    credential = DefaultAzureCredential() if use_azure else None
    project_endpoint = LLM_ENDPOINT if use_azure else None

    if LLM_PROVIDER == "github":
        logger.info("Using GitHub Models for LLM inference")
    elif LLM_PROVIDER == "local":
        logger.info("Using FoundryLocal for local LLM inference")
    else:
        logger.info("Using Azure AI Foundry for cloud LLM inference")

    # ── Create MCP tool ───────────────────────────────────────────────
    mcp_tool = create_k8s_docs_mcp_tool()

    # ── Create agents ─────────────────────────────────────────────────
    coordinator_agent = create_coordinator_agent(
        project_endpoint=project_endpoint,
        credential=credential,
    )

    cert_info_agent = create_cert_info_agent(
        k8s_mcp_tool=mcp_tool,
        project_endpoint=project_endpoint,
        credential=credential,
    )

    learning_path_agent = create_learning_path_fetcher_agent(
        k8s_mcp_tool=mcp_tool,
        project_endpoint=project_endpoint,
        credential=credential,
    )

    study_plan_agent = create_study_plan_agent(
        schedule_study_plan_tool=schedule_study_plan,
        project_endpoint=project_endpoint,
        credential=credential,
    )

    practice_agent = create_practice_agent(
        project_endpoint=project_endpoint,
        credential=credential,
    )

    critic_agent = create_critic_agent(
        project_endpoint=project_endpoint,
        credential=credential,
    )

    # ── Instantiate executors ─────────────────────────────────────────
    input_guard_executor = InputGuardExecutor()
    coordinator_executor = CoordinatorExecutor(coordinator_agent)
    cert_info_executor = CertInfoExecutor(cert_info_agent=cert_info_agent)
    learning_path_fetcher_executor = LearningPathFetcherExecutor(
        learning_path_agent=learning_path_agent,
    )
    study_plan_generator_executor = StudyPlanGeneratorExecutor(
        study_plan_agent=study_plan_agent,
    )
    practice_questions_executor = PracticeQuestionsExecutor(
        practice_agent=practice_agent,
    )
    critic_executor = CriticExecutor(critic_agent=critic_agent)
    post_study_plan_executor = PostStudyPlanExecutor()

    # ── Build the workflow graph ──────────────────────────────────────
    workflow = (
        WorkflowBuilder()
        .set_start_executor(input_guard_executor)
        .add_edge(input_guard_executor, coordinator_executor)
        .add_switch_case_edge_group(
            coordinator_executor,
            [
                Case(
                    condition=_is_route("certification-info"),
                    target=cert_info_executor,
                ),
                Case(
                    condition=_is_route("study-plan-generator"),
                    target=learning_path_fetcher_executor,
                ),
                Case(
                    condition=_is_route("practice-questions"),
                    target=practice_questions_executor,
                ),
                Default(target=general_handler),
            ],
        )
        # Specialist → Critic validation edges
        .add_edge(cert_info_executor, critic_executor)
        # LearningPathFetcherExecutor → StudyPlanGeneratorExecutor pipeline
        .add_edge(learning_path_fetcher_executor, study_plan_generator_executor)
        .add_edge(study_plan_generator_executor, critic_executor)
        # Critic → PostStudyPlanExecutor (approved study plans)
        .add_edge(
            critic_executor,
            post_study_plan_executor,
            condition=_is_approved_study_plan,
        )
        # PostStudyPlanExecutor → Practice (student wants practice)
        .add_edge(post_study_plan_executor, practice_questions_executor)
        # Practice → LearningPathFetcherExecutor (post-quiz study plan)
        .add_edge(
            practice_questions_executor,
            learning_path_fetcher_executor,
            condition=_is_study_plan_from_quiz,
        )
        # Critic → Specialist revision loops (conditional)
        .add_edge(
            critic_executor,
            cert_info_executor,
            condition=_revision_for("certification-info-executor"),
        )
        .add_edge(
            critic_executor,
            study_plan_generator_executor,
            condition=_revision_for("study-plan-generator-executor"),
        )
        .build()
    )

    if GENERATE_WORKFLOW_VISUALIZATION:
        _generate_workflow_visualization(workflow)

    agent = workflow.as_agent()
    logger.info("K8s Certinator AI workflow built successfully")
    return agent, credential
