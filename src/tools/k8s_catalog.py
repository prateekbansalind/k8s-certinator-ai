"""
K8s Certinator AI — Kubernetes Exam Catalog Tool

Provides the list of official study resources per Kubernetes certification.
Based on the official CNCF curriculum and kubernetes.io documentation structure.
"""

from __future__ import annotations

import logging
from typing import Annotated

from agent_framework import ai_function

logger = logging.getLogger(__name__)

# ── Official CNCF Exam Domain Weights (as of Kubernetes v1.31) ──────────
_EXAM_DOMAINS: dict[str, list[dict]] = {
    "CKA": [
        {"name": "Cluster Architecture, Installation & Configuration", "weight": 25},
        {"name": "Workloads & Scheduling", "weight": 15},
        {"name": "Services & Networking", "weight": 20},
        {"name": "Storage", "weight": 10},
        {"name": "Troubleshooting", "weight": 30},
    ],
    "CKAD": [
        {"name": "Application Design and Build", "weight": 20},
        {"name": "Application Deployment", "weight": 20},
        {"name": "Application Observability and Maintenance", "weight": 15},
        {"name": "Application Environment, Configuration and Security", "weight": 25},
        {"name": "Services & Networking", "weight": 20},
    ],
    "CKS": [
        {"name": "Cluster Setup", "weight": 10},
        {"name": "Cluster Hardening", "weight": 15},
        {"name": "System Hardening", "weight": 15},
        {"name": "Minimize Microservice Vulnerabilities", "weight": 20},
        {"name": "Supply Chain Security", "weight": 20},
        {"name": "Monitoring, Logging and Runtime Security", "weight": 20},
    ],
}

# ── Official Study Resources per Domain ─────────────────────────────────
_STUDY_RESOURCES: dict[str, dict[str, list[dict]]] = {
    "CKA": {
        "Cluster Architecture, Installation & Configuration": [
            {
                "title": "Kubernetes Components",
                "url": "https://kubernetes.io/docs/concepts/overview/components/",
                "duration_minutes": 20,
                "resource_type": "concept",
            },
            {
                "title": "Installing kubeadm",
                "url": "https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
            {
                "title": "Creating a cluster with kubeadm",
                "url": "https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/",
                "duration_minutes": 45,
                "resource_type": "task",
            },
            {
                "title": "Configuring a Kubernetes Cluster",
                "url": "https://kubernetes.io/docs/tasks/administer-cluster/",
                "duration_minutes": 40,
                "resource_type": "task",
            },
            {
                "title": "ETCD Backup and Restore",
                "url": "https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
        ],
        "Workloads & Scheduling": [
            {
                "title": "Pods",
                "url": "https://kubernetes.io/docs/concepts/workloads/pods/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Deployments",
                "url": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "DaemonSets",
                "url": "https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/",
                "duration_minutes": 20,
                "resource_type": "concept",
            },
            {
                "title": "Resource Management for Pods and Containers",
                "url": "https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Assigning Pods to Nodes",
                "url": "https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
        ],
        "Services & Networking": [
            {
                "title": "Service",
                "url": "https://kubernetes.io/docs/concepts/services-networking/service/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "Ingress",
                "url": "https://kubernetes.io/docs/concepts/services-networking/ingress/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "Network Policies",
                "url": "https://kubernetes.io/docs/concepts/services-networking/network-policies/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "DNS for Services and Pods",
                "url": "https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
        ],
        "Storage": [
            {
                "title": "Volumes",
                "url": "https://kubernetes.io/docs/concepts/storage/volumes/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "Persistent Volumes",
                "url": "https://kubernetes.io/docs/concepts/storage/persistent-volumes/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "StorageClasses",
                "url": "https://kubernetes.io/docs/concepts/storage/storage-classes/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
        ],
        "Troubleshooting": [
            {
                "title": "Troubleshoot Applications",
                "url": "https://kubernetes.io/docs/tasks/debug/debug-application/",
                "duration_minutes": 40,
                "resource_type": "task",
            },
            {
                "title": "Troubleshoot Clusters",
                "url": "https://kubernetes.io/docs/tasks/debug/debug-cluster/",
                "duration_minutes": 45,
                "resource_type": "task",
            },
            {
                "title": "Logging Architecture",
                "url": "https://kubernetes.io/docs/concepts/cluster-administration/logging/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Tools for Monitoring Resources",
                "url": "https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-usage-monitoring/",
                "duration_minutes": 20,
                "resource_type": "task",
            },
        ],
    },
    "CKAD": {
        "Application Design and Build": [
            {
                "title": "Define and Build Container Images",
                "url": "https://kubernetes.io/docs/tasks/configure-pod-container/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
            {
                "title": "Multi-Container Pods",
                "url": "https://kubernetes.io/docs/concepts/workloads/pods/#init-containers",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "ConfigMaps",
                "url": "https://kubernetes.io/docs/concepts/configuration/configmap/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Jobs and CronJobs",
                "url": "https://kubernetes.io/docs/concepts/workloads/controllers/job/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
        ],
        "Application Deployment": [
            {
                "title": "Deployments",
                "url": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "Rolling Updates and Rollbacks",
                "url": "https://kubernetes.io/docs/tutorials/kubernetes-basics/update/",
                "duration_minutes": 25,
                "resource_type": "tutorial",
            },
            {
                "title": "Helm — The Kubernetes Package Manager",
                "url": "https://helm.sh/docs/",
                "duration_minutes": 40,
                "resource_type": "documentation",
            },
        ],
        "Application Observability and Maintenance": [
            {
                "title": "Liveness, Readiness and Startup Probes",
                "url": "https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
            {
                "title": "Monitoring, Logging and Debugging",
                "url": "https://kubernetes.io/docs/tasks/debug/",
                "duration_minutes": 35,
                "resource_type": "task",
            },
        ],
        "Application Environment, Configuration and Security": [
            {
                "title": "Secrets",
                "url": "https://kubernetes.io/docs/concepts/configuration/secret/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Service Accounts",
                "url": "https://kubernetes.io/docs/concepts/security/service-accounts/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Security Context",
                "url": "https://kubernetes.io/docs/tasks/configure-pod-container/security-context/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
            {
                "title": "Resource Limits and Quotas",
                "url": "https://kubernetes.io/docs/concepts/policy/resource-quotas/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
        ],
        "Services & Networking": [
            {
                "title": "Service",
                "url": "https://kubernetes.io/docs/concepts/services-networking/service/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "Ingress",
                "url": "https://kubernetes.io/docs/concepts/services-networking/ingress/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "Network Policies",
                "url": "https://kubernetes.io/docs/concepts/services-networking/network-policies/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
        ],
    },
    "CKS": {
        "Cluster Setup": [
            {
                "title": "CIS Kubernetes Benchmark",
                "url": "https://kubernetes.io/docs/tasks/administer-cluster/securing-a-cluster/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
            {
                "title": "Kubernetes API Server Security",
                "url": "https://kubernetes.io/docs/concepts/security/controlling-access/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "Ingress with TLS",
                "url": "https://kubernetes.io/docs/concepts/services-networking/ingress/#tls",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
        ],
        "Cluster Hardening": [
            {
                "title": "Role-Based Access Control",
                "url": "https://kubernetes.io/docs/reference/access-authn-authz/rbac/",
                "duration_minutes": 40,
                "resource_type": "reference",
            },
            {
                "title": "Service Accounts and Token Projection",
                "url": "https://kubernetes.io/docs/concepts/security/service-accounts/",
                "duration_minutes": 30,
                "resource_type": "concept",
            },
        ],
        "System Hardening": [
            {
                "title": "AppArmor",
                "url": "https://kubernetes.io/docs/tutorials/security/apparmor/",
                "duration_minutes": 30,
                "resource_type": "tutorial",
            },
            {
                "title": "Seccomp",
                "url": "https://kubernetes.io/docs/tutorials/security/seccomp/",
                "duration_minutes": 30,
                "resource_type": "tutorial",
            },
        ],
        "Minimize Microservice Vulnerabilities": [
            {
                "title": "Pod Security Admission",
                "url": "https://kubernetes.io/docs/concepts/security/pod-security-admission/",
                "duration_minutes": 35,
                "resource_type": "concept",
            },
            {
                "title": "Secrets Management",
                "url": "https://kubernetes.io/docs/concepts/configuration/secret/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
            {
                "title": "Container Sandboxing with gVisor",
                "url": "https://kubernetes.io/docs/concepts/containers/runtime-class/",
                "duration_minutes": 25,
                "resource_type": "concept",
            },
        ],
        "Supply Chain Security": [
            {
                "title": "Image Security Policy",
                "url": "https://kubernetes.io/docs/tasks/administer-cluster/verify-signed-artifacts/",
                "duration_minutes": 30,
                "resource_type": "task",
            },
            {
                "title": "Admission Controllers",
                "url": "https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/",
                "duration_minutes": 35,
                "resource_type": "reference",
            },
        ],
        "Monitoring, Logging and Runtime Security": [
            {
                "title": "Audit Logging",
                "url": "https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/",
                "duration_minutes": 35,
                "resource_type": "task",
            },
            {
                "title": "Falco Runtime Security",
                "url": "https://falco.org/docs/",
                "duration_minutes": 40,
                "resource_type": "documentation",
            },
        ],
    },
}


@ai_function(
    name="fetch_exam_study_paths",
    description=(
        "Fetch the official Kubernetes certification study paths and resources "
        "for a given exam code (CKA, CKAD, or CKS). Returns a structured list "
        "of study paths organised by exam domain, with resource URLs and "
        "estimated study durations."
    ),
)
def fetch_exam_study_paths(
    exam_code: Annotated[
        str,
        "Kubernetes certification exam code. One of: CKA, CKAD, CKS.",
    ],
) -> str:
    """Return study paths and resources for the specified Kubernetes exam."""
    import json

    code = exam_code.upper().strip()
    if code not in _EXAM_DOMAINS:
        return json.dumps(
            {
                "error": f"Unknown exam code: {exam_code}. Supported: CKA, CKAD, CKS.",
            }
        )

    domains = _EXAM_DOMAINS[code]
    domain_resources = _STUDY_RESOURCES.get(code, {})

    study_paths = []
    for domain_info in domains:
        domain_name = domain_info["name"]
        weight = domain_info["weight"]
        resources = domain_resources.get(domain_name, [])

        enriched_resources = [
            {
                **r,
                "exam_domain": domain_name,
                "exam_weight_pct": weight,
            }
            for r in resources
        ]

        total_minutes = sum(r["duration_minutes"] for r in enriched_resources)
        study_paths.append(
            {
                "title": domain_name,
                "url": f"https://kubernetes.io/docs/",
                "duration_minutes": total_minutes,
                "resource_count": len(enriched_resources),
                "resources": enriched_resources,
            }
        )

    result = {
        "examCode": code,
        "examDomains": [
            {"name": d["name"], "exam_weight_pct": d["weight"]} for d in domains
        ],
        "studyPaths": study_paths,
    }

    logger.info(
        "fetch_exam_study_paths: %s → %d domains, %d total resources",
        code,
        len(domains),
        sum(len(domain_resources.get(d["name"], [])) for d in domains),
    )

    return json.dumps(result)
