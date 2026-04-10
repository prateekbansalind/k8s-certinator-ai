---
name: k8s-docs
description: 'Query official Kubernetes and CNCF documentation to find concepts, tasks, tutorials, and API references for CKA, CKAD, and CKS exam preparation. Uses Context7 MCP to retrieve live content from kubernetes.io and CNCF sources.'
---

# Kubernetes Docs

Research skill for the Kubernetes and CNCF ecosystem. Covers kubernetes.io documentation, CNCF project docs, and certification-specific content for CKA, CKAD, and CKS.

---

## Primary: Context7 MCP

Use Context7 for all Kubernetes documentation queries. Context7 provides live, up-to-date content from kubernetes.io and related CNCF sources.

### Step 1 — Resolve the library ID (once per session)

Call `mcp_context7_resolve-library-id` with the technology name, e.g.:
- `"kubernetes"` → resolves to the kubernetes.io library ID
- `"helm"` → resolves to the Helm docs library ID

### Step 2 — Query docs

Call `mcp_context7_query-docs` with the resolved library ID and a specific query.

---

## Key Library IDs

| Library | Use for |
|---------|---------|
| `/websites/kubernetes_io` | Core kubernetes.io docs — concepts, tasks, tutorials, API reference |
| `/cncf/cncf.io` | CNCF project landscape, certifications overview |
| `/helm/helm.sh` | Helm package manager — charts, repositories, templating |
| `/istio/istio.io` | Istio service mesh — traffic management, security policies |
| `/prometheus/prometheus.io` | Prometheus monitoring — PromQL, alerting, scrape configs |

---

## Exam Domain Coverage

### CKA — Certified Kubernetes Administrator
| Domain | Weight | Key Topics |
|--------|--------|------------|
| Cluster Architecture, Installation & Configuration | 25% | kubeadm, etcd backup, RBAC |
| Workloads & Scheduling | 15% | Deployments, DaemonSets, resource limits |
| Services & Networking | 20% | Services, Ingress, NetworkPolicy, DNS |
| Storage | 10% | PV, PVC, StorageClass |
| Troubleshooting | 30% | Pod/cluster debugging, logging |

### CKAD — Certified Kubernetes Application Developer
| Domain | Weight | Key Topics |
|--------|--------|------------|
| Application Design and Build | 20% | Containers, multi-container pods, Jobs |
| Application Deployment | 20% | Rolling updates, Helm, Kustomize |
| Application Observability and Maintenance | 15% | Probes, metrics, debugging |
| Application Environment, Configuration and Security | 25% | ConfigMaps, Secrets, RBAC, SecurityContext |
| Services & Networking | 20% | Services, Ingress, NetworkPolicy |

### CKS — Certified Kubernetes Security Specialist
| Domain | Weight | Key Topics |
|--------|--------|------------|
| Cluster Setup | 10% | CIS benchmarks, TLS, Ingress TLS |
| Cluster Hardening | 15% | RBAC, ServiceAccounts, API server flags |
| System Hardening | 15% | AppArmor, Seccomp, host namespaces |
| Minimize Microservice Vulnerabilities | 20% | Pod Security Admission, OPA, Secrets |
| Supply Chain Security | 20% | Image signing, admission controllers, Trivy |
| Monitoring, Logging and Runtime Security | 20% | Audit logs, Falco, runtime threat detection |

---

## Writing Effective Queries

Be specific — include Kubernetes version, exam domain, and task intent:

```
# ❌ Too broad
"networking"
"security"

# ✅ Specific
"Kubernetes NetworkPolicy ingress egress rules examples"
"kubeadm init cluster setup certificate authority"
"CKA troubleshooting pod CrashLoopBackOff kubectl logs"
"CKAD rolling update deployment strategy maxSurge maxUnavailable"
"CKS AppArmor profile pod annotation Kubernetes 1.31"
"etcd snapshot backup restore procedure"
"RBAC ClusterRole ServiceAccount binding example"
```

Include context:
- **Kubernetes version** when relevant (`1.29`, `1.30`, `1.31`)
- **Exam context** (`CKA`, `CKAD`, `CKS`)
- **Task intent** (`how-to`, `troubleshoot`, `concept`, `API reference`)
