"""Live quickstart.md walk & Gujarati enterprise organization seeder.

Empties down non-admin data and seeds authentic organization data:
  * Super Admin (retained for test cases / admin login flow)
  * 7 Enterprise Teams with at least 6-8 members per team (Platform Engineering has 12, Support has 8)
  * All users have authentic Gujarati names and emails
  * Support Team: 1 TL (Devendra Patel) + 7 Members with real skills & profiles
  * Platform Engineering Team: 2 TLs (Chirag Patel, Kunjal Bhavsar) + 10 Members with deep skills & profiles
  * Staffed remaining teams (DevOps, Product, Security, Finance, HR) with 7 members each
  * Real enterprise categories (approval-gated and direct-to-open)
  * Real sample tickets across departments
  * Replays Scenarios 1-5 verifying all 23 ticket lifecycle state machine checks

Usage:
  python scripts/quickstart_003_walk.py
  python scripts/quickstart_003_walk.py --seed-only
  python scripts/quickstart_003_walk.py --no-reset   (skip database emptying)
"""

import asyncio
import os
import sys
from typing import Any

import httpx

# Ensure backend modules can be imported for direct DB maintenance
BACKEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import text  # noqa: E402
from app.core.database import get_engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402

BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")
ADMIN_EMAIL = os.environ.get("INITIAL_ADMIN_EMAIL", "admin@ticket.local")
ADMIN_PASSWORD = os.environ.get("INITIAL_ADMIN_PASSWORD", "change-me-please")
PW = "Welcome@123"


def login(email: str, password: str = PW) -> httpx.Client:
    c = httpx.Client(base_url=BASE, timeout=20.0)
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email} ({r.status_code}): {r.text}"
    return c


async def empty_down_database() -> None:
    """Empty down DB while preserving Super Admin required for authentication."""
    print("\nEmptying down database (preserving Super Admin only)...")
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        await conn.execute(text("TRUNCATE TABLE ticket_history;"))
        await conn.execute(text("TRUNCATE TABLE tickets;"))
        await conn.execute(text("TRUNCATE TABLE skill_profiles;"))
        await conn.execute(text("TRUNCATE TABLE user_history;"))
        await conn.execute(text("TRUNCATE TABLE team_leaders;"))
        await conn.execute(text("TRUNCATE TABLE sessions;"))
        await conn.execute(text("TRUNCATE TABLE login_attempts;"))
        await conn.execute(text("DELETE FROM users WHERE role != 'super_admin';"))
        await conn.execute(text("TRUNCATE TABLE teams;"))
        await conn.execute(text("TRUNCATE TABLE categories;"))

        # Guarantee Super Admin exists
        res = await conn.execute(
            text("SELECT id FROM users WHERE role = 'super_admin' AND is_active = 1 LIMIT 1;")
        )
        if not res.scalar():
            pwd_hash = hash_password(ADMIN_PASSWORD)
            await conn.execute(
                text(
                    "INSERT INTO users (full_name, email, password_hash, role, is_active) "
                    "VALUES ('System Admin', :email, :pwd, 'super_admin', 1);"
                ),
                {"email": ADMIN_EMAIL, "pwd": pwd_hash},
            )
        await conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
    print("Database emptied successfully. Retained active Super Admin.")


# ---------------------------------------------------------------------------
# Organization Definitions (Gujarati Roster)
# ---------------------------------------------------------------------------

TEAMS_DATA = [
    {
        "name": "Support",
        "description": "Tier-1/Tier-2 customer and internal technical support handled by AI ticket assignment",
    },
    {
        "name": "Platform Engineering",
        "description": "Core backend architecture, microservices, databases, and developer platform tooling",
    },
    {
        "name": "DevOps & Cloud Infrastructure",
        "description": "Kubernetes orchestration, cloud platforms, CI/CD pipelines, and infrastructure-as-code",
    },
    {
        "name": "Product & Design",
        "description": "Product management, user research, wireframing, design systems, and UX flows",
    },
    {
        "name": "Cybersecurity & Compliance",
        "description": "Information security, threat detection, audit compliance, and access governance",
    },
    {
        "name": "Finance & Billing Operations",
        "description": "Financial reporting, billing dispute resolution, invoice management, and procurement",
    },
    {
        "name": "Human Resources & Workplace",
        "description": "Talent acquisition, employee experience, workplace amenities, and IT onboarding",
    },
]

CATEGORIES_DATA = [
    {
        "name": "Access & Elevated Permissions",
        "description": "Production database access, admin role requests, AWS console elevation, and security access grants",
        "needs_approval": True,
    },
    {
        "name": "Hardware & Workstation Procurement",
        "description": "Laptops, monitors, developer workstation replacements, and specialized peripherals",
        "needs_approval": True,
    },
    {
        "name": "Software Licenses & Tools",
        "description": "Commercial software licenses, SaaS subscriptions, IDE tools, and cloud developer seats",
        "needs_approval": True,
    },
    {
        "name": "Production Infrastructure Change",
        "description": "Database migration execution, network topology changes, and firewall modifications",
        "needs_approval": True,
    },
    {
        "name": "Network & VPN Issues",
        "description": "VPN connection drops, corporate Wi-Fi outages, DNS resolution failures, and latency spikes",
        "needs_approval": False,
    },
    {
        "name": "Application Bug & Error",
        "description": "System crash reports, API 500 exceptions, broken form validations, and frontend rendering defects",
        "needs_approval": False,
    },
    {
        "name": "Incident & Outage",
        "description": "Service downtime, degraded response latency, critical alerts, and partial cluster degradation",
        "needs_approval": False,
    },
    {
        "name": "Billing & Invoicing Inquiries",
        "description": "Customer payment disputes, invoice generation, subscription plan questions, and refund handling",
        "needs_approval": False,
    },
    {
        "name": "General IT & Workplace Support",
        "description": "Password resets, meeting room AV issues, desk equipment setup, and IT onboarding",
        "needs_approval": False,
    },
]

USERS_DATA = [
    # =========================================================================
    # 1. Support Team (1 TL + 7 Members = 8 Users)
    # =========================================================================
    {
        "full_name": "Devendra Patel",
        "email": "devendra.patel@ticket.local",
        "role": "team_leader",
        "team_name": "Support",
        "is_lead_of": ["Support"],
        "skills": [
            {"name": "Customer Escalations", "proficiency": "Expert"},
            {"name": "SLA Management", "proficiency": "Expert"},
            {"name": "Incident Response", "proficiency": "Expert"},
            {"name": "Team Leadership", "proficiency": "Expert"},
            {"name": "Billing Inquiries", "proficiency": "Intermediate"},
        ],
        "years_experience": 10,
        "bio": "Support team lead with 10+ years managing high-severity incident dispatching, SLA adherence, and cross-department escalations.",
    },
    {
        "full_name": "Priya Bhavsar",
        "email": "priya.bhavsar@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Networking", "proficiency": "Expert"},
            {"name": "VPN", "proficiency": "Expert"},
            {"name": "Firewalls", "proficiency": "Expert"},
            {"name": "DNS", "proficiency": "Intermediate"},
            {"name": "TCP/IP", "proficiency": "Intermediate"},
            {"name": "Wi-Fi", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Network support specialist. Resolves corporate VPN tunnel drops, routing conflicts, DNS issues, and Wi-Fi access point configurations.",
    },
    {
        "full_name": "Rahul Shah",
        "email": "rahul.shah@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Python", "proficiency": "Expert"},
            {"name": "FastAPI", "proficiency": "Expert"},
            {"name": "SQL", "proficiency": "Expert"},
            {"name": "REST API", "proficiency": "Expert"},
            {"name": "Database Debugging", "proficiency": "Intermediate"},
            {"name": "Bug Fixing", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Backend software support engineer specializing in debugging Python application tracebacks, database deadlocks, and REST API issues.",
    },
    {
        "full_name": "Kinjal Desai",
        "email": "kinjal.desai@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Desktop Hardware", "proficiency": "Expert"},
            {"name": "macOS", "proficiency": "Expert"},
            {"name": "Windows", "proficiency": "Expert"},
            {"name": "Printers", "proficiency": "Intermediate"},
            {"name": "Laptop Setup", "proficiency": "Expert"},
            {"name": "MDM / Jamf", "proficiency": "Intermediate"},
        ],
        "years_experience": 7,
        "bio": "End-user workplace technician. Handles workstation boot failures, peripheral hardware repairs, OS reimaging, Jamf profile deployments, and printer fleet management.",
    },
    {
        "full_name": "Jigar Mehta",
        "email": "jigar.mehta@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Linux", "proficiency": "Expert"},
            {"name": "Docker", "proficiency": "Intermediate"},
            {"name": "Bash", "proficiency": "Expert"},
            {"name": "Git", "proficiency": "Expert"},
            {"name": "Webhooks", "proficiency": "Intermediate"},
            {"name": "Application Logs", "proficiency": "Expert"},
        ],
        "years_experience": 4,
        "bio": "Systems support engineer specializing in Linux server diagnostics, containerized workloads, shell debugging, and production log analysis.",
    },
    {
        "full_name": "Dhwani Trivedi",
        "email": "dhwani.trivedi@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Identity & Access", "proficiency": "Expert"},
            {"name": "SSO", "proficiency": "Expert"},
            {"name": "Okta", "proficiency": "Expert"},
            {"name": "Active Directory", "proficiency": "Expert"},
            {"name": "OAuth2", "proficiency": "Intermediate"},
            {"name": "SAML", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Enterprise identity and access specialist. Manages Okta SSO provisioning, Active Directory syncs, OAuth2 tokens, and security access policies.",
    },
    {
        "full_name": "Harshil Vora",
        "email": "harshil.vora@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Customer Support", "proficiency": "Expert"},
            {"name": "Zendesk", "proficiency": "Expert"},
            {"name": "Jira Service Desk", "proficiency": "Expert"},
            {"name": "Ticket Triage", "proficiency": "Expert"},
            {"name": "Email Support", "proficiency": "Expert"},
        ],
        "years_experience": 4,
        "bio": "Tier-1 support engineer handling inbound customer tickets, initial incident classification, customer communication, and ticket lifecycle tracking.",
    },
    {
        "full_name": "Riddhi Parekh",
        "email": "riddhi.parekh@ticket.local",
        "role": "team_member",
        "team_name": "Support",
        "skills": [
            {"name": "Troubleshooting", "proficiency": "Expert"},
            {"name": "Application Support", "proficiency": "Expert"},
            {"name": "Browser Debugging", "proficiency": "Expert"},
            {"name": "User Acceptance Testing", "proficiency": "Intermediate"},
        ],
        "years_experience": 3,
        "bio": "Application support specialist assisting users with web portal glitches, session cookies, cache invalidations, and client-side troubleshooting.",
    },

    # =========================================================================
    # 2. Platform Engineering Team (2 TLs + 10 Members = 12 Users)
    # =========================================================================
    {
        "full_name": "Chirag Patel",
        "email": "chirag.patel@ticket.local",
        "role": "team_leader",
        "team_name": "Platform Engineering",
        "is_lead_of": ["Platform Engineering"],
        "skills": [
            {"name": "System Architecture", "proficiency": "Expert"},
            {"name": "Distributed Systems", "proficiency": "Expert"},
            {"name": "Go", "proficiency": "Expert"},
            {"name": "Microservices", "proficiency": "Expert"},
            {"name": "Technical Leadership", "proficiency": "Expert"},
        ],
        "years_experience": 12,
        "bio": "Principal architect driving platform scalability, decoupled asynchronous architectures, and core engineering standards.",
    },
    {
        "full_name": "Kunjal Bhavsar",
        "email": "kunjal.bhavsar@ticket.local",
        "role": "team_leader",
        "team_name": "Platform Engineering",
        "is_lead_of": ["Platform Engineering"],
        "skills": [
            {"name": "Backend Architecture", "proficiency": "Expert"},
            {"name": "Python", "proficiency": "Expert"},
            {"name": "PostgreSQL", "proficiency": "Expert"},
            {"name": "Code Review", "proficiency": "Expert"},
            {"name": "Agile Delivery", "proficiency": "Expert"},
        ],
        "years_experience": 9,
        "bio": "Engineering team lead managing sprint execution, API design governance, high-concurrency database schemas, and microservice resilience.",
    },
    {
        "full_name": "Parth Mehta",
        "email": "parth.mehta@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "React", "proficiency": "Expert"},
            {"name": "TypeScript", "proficiency": "Expert"},
            {"name": "Next.js", "proficiency": "Expert"},
            {"name": "State Management", "proficiency": "Intermediate"},
            {"name": "Frontend Architecture", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Senior frontend developer focused on high-performance React UI components, TypeScript strictly-typed workflows, and web performance.",
    },
    {
        "full_name": "Forum Joshi",
        "email": "forum.joshi@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "React", "proficiency": "Expert"},
            {"name": "TailwindCSS", "proficiency": "Expert"},
            {"name": "Accessibility", "proficiency": "Expert"},
            {"name": "CSS3", "proficiency": "Expert"},
            {"name": "Component Testing", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "Frontend engineer dedicated to responsive design implementations, accessible UI patterns (WCAG 2.1 AA), and Tailwind design systems.",
    },
    {
        "full_name": "Hardik Shah",
        "email": "hardik.shah@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "Python", "proficiency": "Expert"},
            {"name": "SQLAlchemy", "proficiency": "Expert"},
            {"name": "Kafka", "proficiency": "Intermediate"},
            {"name": "AsyncIO", "proficiency": "Expert"},
            {"name": "Microservices", "proficiency": "Expert"},
        ],
        "years_experience": 7,
        "bio": "Senior backend engineer developing asynchronous data ingestion pipelines, event streaming with Kafka, and SQLAlchemy persistence layers.",
    },
    {
        "full_name": "Mansi Pandya",
        "email": "mansi.pandya@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "FastAPI", "proficiency": "Expert"},
            {"name": "Redis", "proficiency": "Expert"},
            {"name": "Celery", "proficiency": "Intermediate"},
            {"name": "REST API", "proficiency": "Expert"},
            {"name": "Python", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Backend developer focusing on low-latency REST APIs, caching layers with Redis, and background worker queues.",
    },
    {
        "full_name": "Meet Dave",
        "email": "meet.dave@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "Node.js", "proficiency": "Expert"},
            {"name": "TypeScript", "proficiency": "Expert"},
            {"name": "GraphQL", "proficiency": "Intermediate"},
            {"name": "React", "proficiency": "Intermediate"},
            {"name": "Full Stack", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Full-stack engineer bridging client-side components with Node.js and TypeScript microservices.",
    },
    {
        "full_name": "Hetal Solanki",
        "email": "hetal.solanki@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "MySQL", "proficiency": "Expert"},
            {"name": "PostgreSQL", "proficiency": "Expert"},
            {"name": "Query Optimization", "proficiency": "Expert"},
            {"name": "Database Indexing", "proficiency": "Expert"},
            {"name": "Replication", "proficiency": "Intermediate"},
        ],
        "years_experience": 8,
        "bio": "Database administrator and data engineer optimizing complex relational queries, connection pooling, and replication integrity.",
    },
    {
        "full_name": "Tushar Bhatt",
        "email": "tushar.bhatt@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "Playwright", "proficiency": "Expert"},
            {"name": "pytest", "proficiency": "Expert"},
            {"name": "Vitest", "proficiency": "Intermediate"},
            {"name": "CI/CD", "proficiency": "Expert"},
            {"name": "Test Automation", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Quality assurance engineer automating end-to-end integration flows, automated browser testing, and CI pipeline gates.",
    },
    {
        "full_name": "Bansi Prajapati",
        "email": "bansi.prajapati@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "OpenAPI", "proficiency": "Expert"},
            {"name": "Swagger", "proficiency": "Expert"},
            {"name": "API Gateways", "proficiency": "Intermediate"},
            {"name": "REST", "proficiency": "Expert"},
            {"name": "gRPC", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "API contract specialist ensuring type-safe schemas across client and server boundaries, Swagger docs, and edge routing.",
    },
    {
        "full_name": "Pratik Raval",
        "email": "pratik.raval@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "Kubernetes", "proficiency": "Expert"},
            {"name": "Terraform", "proficiency": "Expert"},
            {"name": "Prometheus", "proficiency": "Intermediate"},
            {"name": "Grafana", "proficiency": "Intermediate"},
            {"name": "SRE", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Site reliability and platform engineer managing infrastructure-as-code, cluster observability, and deployment health metrics.",
    },
    {
        "full_name": "Urvi Shukla",
        "email": "urvi.shukla@ticket.local",
        "role": "team_member",
        "team_name": "Platform Engineering",
        "skills": [
            {"name": "Performance Profiling", "proficiency": "Expert"},
            {"name": "Load Testing", "proficiency": "Expert"},
            {"name": "Locust", "proficiency": "Expert"},
            {"name": "Memory Leaks", "proficiency": "Intermediate"},
            {"name": "Benchmarking", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Performance test engineer conducting stress testing, memory bottleneck identification, and end-to-end latency optimizations.",
    },

    # =========================================================================
    # 3. DevOps & Cloud Infrastructure (1 TL + 6 Members = 7 Users)
    # =========================================================================
    {
        "full_name": "Bhavin Panchal",
        "email": "bhavin.panchal@ticket.local",
        "role": "team_leader",
        "team_name": "DevOps & Cloud Infrastructure",
        "is_lead_of": ["DevOps & Cloud Infrastructure"],
        "skills": [
            {"name": "Cloud Architecture", "proficiency": "Expert"},
            {"name": "Kubernetes", "proficiency": "Expert"},
            {"name": "Terraform", "proficiency": "Expert"},
            {"name": "CI/CD", "proficiency": "Expert"},
        ],
        "years_experience": 9,
        "bio": "DevOps team lead specializing in AWS and multi-cloud architectures, Kubernetes clusters, and automated release gates.",
    },
    {
        "full_name": "Snehal Soni",
        "email": "snehal.soni@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "AWS", "proficiency": "Expert"},
            {"name": "Docker", "proficiency": "Expert"},
            {"name": "GitHub Actions", "proficiency": "Intermediate"},
            {"name": "Linux", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Cloud infrastructure engineer provisioning serverless workflows, container image pipelines, and monitoring.",
    },
    {
        "full_name": "Darshan Zaveri",
        "email": "darshan.zaveri@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "Terraform", "proficiency": "Expert"},
            {"name": "Ansible", "proficiency": "Expert"},
            {"name": "Infrastructure as Code", "proficiency": "Expert"},
            {"name": "AWS", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Infrastructure-as-code engineer automating multi-region AWS VPCs, transit gateways, and Ansible configuration playbooks.",
    },
    {
        "full_name": "Pooja Modha",
        "email": "pooja.modha@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "CI/CD", "proficiency": "Expert"},
            {"name": "GitLab CI", "proficiency": "Expert"},
            {"name": "Docker", "proficiency": "Expert"},
            {"name": "Helm", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "Release engineer maintaining automated build matrices, Helm chart templating, and staging deployment verification pipelines.",
    },
    {
        "full_name": "Yash Chokshi",
        "email": "yash.chokshi@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "Observability", "proficiency": "Expert"},
            {"name": "Prometheus", "proficiency": "Expert"},
            {"name": "Grafana", "proficiency": "Expert"},
            {"name": "Datadog", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "Monitoring and observability specialist configuring Prometheus metrics exporters, Datadog synthetics, and PagerDuty escalation policies.",
    },
    {
        "full_name": "Kruti Majmudar",
        "email": "kruti.majmudar@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "Cloud Security", "proficiency": "Expert"},
            {"name": "IAM", "proficiency": "Expert"},
            {"name": "Vault", "proficiency": "Intermediate"},
            {"name": "AWS Security Groups", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Cloud security engineer managing HashiCorp Vault secrets, AWS IAM least-privilege policies, and encryption keys.",
    },
    {
        "full_name": "Aniket Dholakia",
        "email": "aniket.dholakia@ticket.local",
        "role": "team_member",
        "team_name": "DevOps & Cloud Infrastructure",
        "skills": [
            {"name": "Linux Administration", "proficiency": "Expert"},
            {"name": "Shell Scripting", "proficiency": "Expert"},
            {"name": "Backup & Recovery", "proficiency": "Expert"},
            {"name": "Nginx", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Systems engineer managing bare-metal hypervisors, automated snapshot backups, disaster recovery runbooks, and reverse proxies.",
    },

    # =========================================================================
    # 4. Product & Design (1 TL + 6 Members = 7 Users)
    # =========================================================================
    {
        "full_name": "Swati Desai",
        "email": "swati.desai@ticket.local",
        "role": "team_leader",
        "team_name": "Product & Design",
        "is_lead_of": ["Product & Design"],
        "skills": [
            {"name": "Product Strategy", "proficiency": "Expert"},
            {"name": "User Research", "proficiency": "Expert"},
            {"name": "Agile", "proficiency": "Expert"},
            {"name": "Roadmap Planning", "proficiency": "Expert"},
        ],
        "years_experience": 8,
        "bio": "Product management lead driving product discovery, user journeys, metric-driven release roadmaps, and stakeholder alignment.",
    },
    {
        "full_name": "Ketan Trivedi",
        "email": "ketan.trivedi@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "Figma", "proficiency": "Expert"},
            {"name": "UI Design", "proficiency": "Expert"},
            {"name": "Design Systems", "proficiency": "Expert"},
            {"name": "Prototyping", "proficiency": "Intermediate"},
        ],
        "years_experience": 5,
        "bio": "Senior product designer building atomic design systems, interactive component prototypes, and responsive desktop-first interfaces.",
    },
    {
        "full_name": "Neha Shah",
        "email": "neha.shah@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "User Research", "proficiency": "Expert"},
            {"name": "Usability Testing", "proficiency": "Expert"},
            {"name": "Customer Interviews", "proficiency": "Expert"},
            {"name": "Wireframing", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "UX researcher running qualitative user interviews, usability benchmarking, usability friction analysis, and heuristic evaluations.",
    },
    {
        "full_name": "Maulik Parekh",
        "email": "maulik.parekh@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "Technical Product Management", "proficiency": "Expert"},
            {"name": "User Stories", "proficiency": "Expert"},
            {"name": "Sprint Planning", "proficiency": "Expert"},
            {"name": "Acceptance Criteria", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Technical product manager scoping ticketing feature requirements, writing detailed PRDs, and defining measurable acceptance criteria.",
    },
    {
        "full_name": "Payal Dave",
        "email": "payal.dave@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "Interaction Design", "proficiency": "Expert"},
            {"name": "Micro-interactions", "proficiency": "Expert"},
            {"name": "Mobile Responsive Design", "proficiency": "Expert"},
            {"name": "Design Systems", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "Interaction designer specializing in micro-animations, keyboard navigation flows, modal patterns, and clean visual affordances.",
    },
    {
        "full_name": "Tejas Bhatt",
        "email": "tejas.bhatt@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "Data Analytics", "proficiency": "Expert"},
            {"name": "Amplitude", "proficiency": "Expert"},
            {"name": "Mixpanel", "proficiency": "Expert"},
            {"name": "Product Metrics", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Product analytics specialist measuring user conversion funnels, onboarding retention drop-offs, and feature adoption rates.",
    },
    {
        "full_name": "Divya Solanki",
        "email": "divya.solanki@ticket.local",
        "role": "team_member",
        "team_name": "Product & Design",
        "skills": [
            {"name": "Graphic Design", "proficiency": "Expert"},
            {"name": "Design Documentation", "proficiency": "Expert"},
            {"name": "Accessibility Design", "proficiency": "Expert"},
            {"name": "WCAG", "proficiency": "Intermediate"},
        ],
        "years_experience": 3,
        "bio": "Visual designer crafting accessible color palettes, high-contrast typography hierarchies, and intuitive iconography.",
    },

    # =========================================================================
    # 5. Cybersecurity & Compliance (1 TL + 6 Members = 7 Users)
    # =========================================================================
    {
        "full_name": "Hitesh Mehta",
        "email": "hitesh.mehta@ticket.local",
        "role": "team_leader",
        "team_name": "Cybersecurity & Compliance",
        "is_lead_of": ["Cybersecurity & Compliance"],
        "skills": [
            {"name": "InfoSec", "proficiency": "Expert"},
            {"name": "Threat Modeling", "proficiency": "Expert"},
            {"name": "SOC2 Compliance", "proficiency": "Expert"},
            {"name": "Penetration Testing", "proficiency": "Expert"},
        ],
        "years_experience": 11,
        "bio": "Chief Information Security Officer driving defense-in-depth architecture, SOC2 Type II certifications, and executive risk reviews.",
    },
    {
        "full_name": "Avani Patel",
        "email": "avani.patel@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Vulnerability Scanning", "proficiency": "Expert"},
            {"name": "SIEM", "proficiency": "Intermediate"},
            {"name": "Cryptography", "proficiency": "Intermediate"},
            {"name": "Security Auditing", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Security analyst monitoring real-time SIEM alerts, triage of automated dependency vulnerability scans, and endpoint malware reports.",
    },
    {
        "full_name": "Keyur Joshi",
        "email": "keyur.joshi@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Penetration Testing", "proficiency": "Expert"},
            {"name": "OWASP Top 10", "proficiency": "Expert"},
            {"name": "Burp Suite", "proficiency": "Expert"},
            {"name": "Code Auditing", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Application security engineer performing authenticated web application penetration testing, API fuzzing, and code security audits.",
    },
    {
        "full_name": "Komal Pandya",
        "email": "komal.pandya@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Compliance Auditing", "proficiency": "Expert"},
            {"name": "ISO 27001", "proficiency": "Expert"},
            {"name": "GDPR", "proficiency": "Expert"},
            {"name": "Security Policies", "proficiency": "Expert"},
        ],
        "years_experience": 7,
        "bio": "Governance, risk, and compliance lead managing external ISO 27001 and SOC2 audits, privacy impact assessments, and vendor evaluations.",
    },
    {
        "full_name": "Nirav Vora",
        "email": "nirav.vora@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Incident Response", "proficiency": "Expert"},
            {"name": "Forensics", "proficiency": "Expert"},
            {"name": "Threat Hunting", "proficiency": "Intermediate"},
            {"name": "Malware Analysis", "proficiency": "Intermediate"},
        ],
        "years_experience": 5,
        "bio": "Incident response engineer conducting forensic timeline reconstruction, log anomaly investigations, and containment procedures.",
    },
    {
        "full_name": "Dharini Raval",
        "email": "dharini.raval@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Network Security", "proficiency": "Expert"},
            {"name": "IDS/IPS", "proficiency": "Expert"},
            {"name": "WAF", "proficiency": "Expert"},
            {"name": "Cloudflare", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "Network defense engineer managing web application firewall rules, Cloudflare bot mitigation, and IDS intrusion signatures.",
    },
    {
        "full_name": "Brijesh Dave",
        "email": "brijesh.dave@ticket.local",
        "role": "team_member",
        "team_name": "Cybersecurity & Compliance",
        "skills": [
            {"name": "Access Governance", "proficiency": "Expert"},
            {"name": "Privilege Management", "proficiency": "Expert"},
            {"name": "Keycloak", "proficiency": "Intermediate"},
            {"name": "Zero Trust", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Identity security engineer designing Zero Trust access boundaries, least-privilege PAM workflows, and session token security.",
    },

    # =========================================================================
    # 6. Finance & Billing Operations (1 TL + 6 Members = 7 Users)
    # =========================================================================
    {
        "full_name": "Ketan Shah",
        "email": "ketan.shah@ticket.local",
        "role": "team_leader",
        "team_name": "Finance & Billing Operations",
        "is_lead_of": ["Finance & Billing Operations"],
        "skills": [
            {"name": "Financial Auditing", "proficiency": "Expert"},
            {"name": "Billing Systems", "proficiency": "Expert"},
            {"name": "Accounting", "proficiency": "Expert"},
            {"name": "Risk Analysis", "proficiency": "Intermediate"},
        ],
        "years_experience": 10,
        "bio": "Finance operations manager handling billing reconciliation, corporate expense governance, tax compliance, and revenue audits.",
    },
    {
        "full_name": "Jagruti Patel",
        "email": "jagruti.patel@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Invoice Processing", "proficiency": "Expert"},
            {"name": "Accounts Payable", "proficiency": "Expert"},
            {"name": "Vendor Management", "proficiency": "Intermediate"},
            {"name": "Excel", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Billing specialist processing vendor disbursements, software license renewal reconciliations, and departmental chargebacks.",
    },
    {
        "full_name": "Mehul Desai",
        "email": "mehul.desai@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Stripe Billing", "proficiency": "Expert"},
            {"name": "Payment Gateways", "proficiency": "Expert"},
            {"name": "Credit Card Disputes", "proficiency": "Expert"},
            {"name": "Refund Handling", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Payment operations analyst handling failed recurring customer charges, Stripe webhook reconciliations, and chargeback disputes.",
    },
    {
        "full_name": "Bhavna Trivedi",
        "email": "bhavna.trivedi@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Payroll Management", "proficiency": "Expert"},
            {"name": "Benefits Accounting", "proficiency": "Expert"},
            {"name": "Financial Forecasting", "proficiency": "Intermediate"},
            {"name": "QuickBooks", "proficiency": "Expert"},
        ],
        "years_experience": 7,
        "bio": "Corporate payroll and compensation accountant managing staff payroll deductions, bonus allocations, and financial reporting.",
    },
    {
        "full_name": "Priyesh Parekh",
        "email": "priyesh.parekh@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Budget Tracking", "proficiency": "Expert"},
            {"name": "Cost Allocation", "proficiency": "Expert"},
            {"name": "Cloud Spend Optimization", "proficiency": "Intermediate"},
            {"name": "Financial Modeling", "proficiency": "Expert"},
        ],
        "years_experience": 4,
        "bio": "Financial planning analyst tracking monthly AWS/cloud infrastructure expenditures against department budget caps.",
    },
    {
        "full_name": "Mitali Bhatt",
        "email": "mitali.bhatt@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Accounts Receivable", "proficiency": "Expert"},
            {"name": "Revenue Recognition", "proficiency": "Expert"},
            {"name": "Subscription Auditing", "proficiency": "Expert"},
            {"name": "ERP Systems", "proficiency": "Intermediate"},
        ],
        "years_experience": 5,
        "bio": "Senior accountant overseeing enterprise invoicing schedules, Net-30 collection cycles, and GAAP revenue recognition.",
    },
    {
        "full_name": "Chintan Solanki",
        "email": "chintan.solanki@ticket.local",
        "role": "team_member",
        "team_name": "Finance & Billing Operations",
        "skills": [
            {"name": "Procurement", "proficiency": "Expert"},
            {"name": "Contract Negotiations", "proficiency": "Expert"},
            {"name": "Vendor SLA Review", "proficiency": "Expert"},
            {"name": "Purchase Orders", "proficiency": "Expert"},
        ],
        "years_experience": 6,
        "bio": "Procurement specialist negotiating software tool vendor contracts, equipment purchase orders, and enterprise discounts.",
    },

    # =========================================================================
    # 7. Human Resources & Workplace (1 TL + 6 Members = 7 Users)
    # =========================================================================
    {
        "full_name": "Falguni Mehta",
        "email": "falguni.mehta@ticket.local",
        "role": "team_leader",
        "team_name": "Human Resources & Workplace",
        "is_lead_of": ["Human Resources & Workplace"],
        "skills": [
            {"name": "Talent Management", "proficiency": "Expert"},
            {"name": "Employee Relations", "proficiency": "Expert"},
            {"name": "HRIS", "proficiency": "Expert"},
            {"name": "Conflict Resolution", "proficiency": "Expert"},
        ],
        "years_experience": 9,
        "bio": "HR director overseeing employee lifecycle, workplace culture, leadership coaching, and organizational policy development.",
    },
    {
        "full_name": "Jaimin Bhavsar",
        "email": "jaimin.bhavsar@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Onboarding Coordination", "proficiency": "Expert"},
            {"name": "Workplace Operations", "proficiency": "Expert"},
            {"name": "Asset Tracking", "proficiency": "Intermediate"},
            {"name": "Employee Helpdesk", "proficiency": "Expert"},
        ],
        "years_experience": 5,
        "bio": "Workplace experience coordinator handling new hire orientation, laptop handovers, desk allocations, and access badges.",
    },
    {
        "full_name": "Vaishali Pandya",
        "email": "vaishali.pandya@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Technical Recruiting", "proficiency": "Expert"},
            {"name": "Candidate Sourcing", "proficiency": "Expert"},
            {"name": "Interview Scheduling", "proficiency": "Expert"},
            {"name": "Compensation Benchmarking", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Senior talent acquisition partner managing engineering and product hiring pipelines, offer negotiations, and candidate experience.",
    },
    {
        "full_name": "Nilesh Joshi",
        "email": "nilesh.joshi@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Employee Engagement", "proficiency": "Expert"},
            {"name": "Performance Reviews", "proficiency": "Expert"},
            {"name": "HR Analytics", "proficiency": "Intermediate"},
            {"name": "Offboarding Management", "proficiency": "Expert"},
        ],
        "years_experience": 4,
        "bio": "People operations specialist facilitating 360-degree review cycles, pulse surveys, exit interviews, and retention initiatives.",
    },
    {
        "full_name": "Dipti Shah",
        "email": "dipti.shah@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Workplace Facilities", "proficiency": "Expert"},
            {"name": "Office Ergonomics", "proficiency": "Expert"},
            {"name": "Event Planning", "proficiency": "Expert"},
            {"name": "Vendor Coordination", "proficiency": "Intermediate"},
        ],
        "years_experience": 5,
        "bio": "Facilities manager managing office physical infrastructure, ergonomic workspace assessments, catering, and health & safety compliance.",
    },
    {
        "full_name": "Paresh Vora",
        "email": "paresh.vora@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Employee Benefits", "proficiency": "Expert"},
            {"name": "Health Insurance Admin", "proficiency": "Expert"},
            {"name": "Leave Management", "proficiency": "Expert"},
            {"name": "Compliance", "proficiency": "Intermediate"},
        ],
        "years_experience": 6,
        "bio": "Benefits and wellness administrator managing healthcare enrollment, leave-of-absence requests, and compliance filings.",
    },
    {
        "full_name": "Hansa Parikh",
        "email": "hansa.parikh@ticket.local",
        "role": "team_member",
        "team_name": "Human Resources & Workplace",
        "skills": [
            {"name": "Learning & Development", "proficiency": "Expert"},
            {"name": "Training Coordination", "proficiency": "Expert"},
            {"name": "Documentation", "proficiency": "Expert"},
            {"name": "Workshop Facilitation", "proficiency": "Intermediate"},
        ],
        "years_experience": 4,
        "bio": "L&D coordinator administering internal technical training programs, manager workshops, and knowledge base documentation.",
    },
]


# ---------------------------------------------------------------------------
# Seeding Logic
# ---------------------------------------------------------------------------

def seed_organization(admin: httpx.Client) -> dict[str, Any]:
    print("\n" + "=" * 60)
    print("Seeding Organization Data")
    print("=" * 60)

    # 1. Teams
    print("\n--- Ensuring 7 Enterprise Teams ---")
    teams_by_name: dict[str, dict[str, Any]] = {}
    existing_teams = admin.get("/api/teams").json()
    for t in existing_teams:
        teams_by_name[t["name"].lower()] = t

    for t_spec in TEAMS_DATA:
        key = t_spec["name"].lower()
        if key in teams_by_name:
            team = teams_by_name[key]
            if t_spec["description"] and team.get("description") != t_spec["description"]:
                admin.put(f"/api/teams/{team['id']}", json={"description": t_spec["description"]})
            print(f"  [Team] Reusing '{t_spec['name']}' (ID: {team['id']})")
        else:
            r = admin.post("/api/teams", json=t_spec)
            assert r.status_code == 201, f"Failed creating team {t_spec['name']}: {r.text}"
            team = r.json()
            teams_by_name[key] = team
            print(f"  [Team] Created '{t_spec['name']}' (ID: {team['id']})")

    # 2. Categories
    print("\n--- Ensuring Enterprise Categories ---")
    cats_by_name: dict[str, dict[str, Any]] = {}
    existing_cats = admin.get("/api/categories?include_inactive=true").json()
    for c in existing_cats:
        cats_by_name[c["name"].lower()] = c

    for c_spec in CATEGORIES_DATA:
        key = c_spec["name"].lower()
        if key in cats_by_name:
            cat = cats_by_name[key]
            if (c_spec.get("description") and cat.get("description") != c_spec["description"]) or cat.get("needs_approval") != c_spec["needs_approval"]:
                admin.put(
                    f"/api/categories/{cat['id']}",
                    json={"description": c_spec["description"], "needs_approval": c_spec["needs_approval"]},
                )
            print(f"  [Category] Reusing '{c_spec['name']}' (ID: {cat['id']}, Approval: {c_spec['needs_approval']})")
        else:
            r = admin.post("/api/categories", json=c_spec)
            assert r.status_code == 201, f"Failed creating category {c_spec['name']}: {r.text}"
            cat = r.json()
            cats_by_name[key] = cat
            print(f"  [Category] Created '{c_spec['name']}' (ID: {cat['id']}, Approval: {c_spec['needs_approval']})")

    # 3. Users, Leaderships, and Skill Profiles
    print(f"\n--- Ensuring {len(USERS_DATA)} Gujarati Users & Skill Profiles ---")
    users_by_email: dict[str, dict[str, Any]] = {}
    all_users = admin.get("/api/users?include_inactive=true").json()
    for u in all_users:
        users_by_email[u["email"].lower()] = u

    for u_spec in USERS_DATA:
        email_key = u_spec["email"].lower()
        team = teams_by_name[u_spec["team_name"].lower()]
        target_team_id = team["id"]

        if email_key in users_by_email:
            user = users_by_email[email_key]
            needs_update = False
            update_payload: dict[str, Any] = {}
            if user.get("team") is None or user["team"]["id"] != target_team_id:
                update_payload["team_id"] = target_team_id
                needs_update = True
            if user.get("role") != u_spec["role"]:
                update_payload["role"] = u_spec["role"]
                needs_update = True
            if user.get("full_name") != u_spec["full_name"]:
                update_payload["full_name"] = u_spec["full_name"]
                needs_update = True
            if not user.get("is_active"):
                update_payload["is_active"] = True
                needs_update = True

            if needs_update:
                admin.put(f"/api/users/{user['id']}", json=update_payload)
            admin.post(f"/api/users/{user['id']}/reset-password", json={"new_password": PW})
            print(f"  [User] Reusing '{u_spec['full_name']}' <{u_spec['email']}>")
        else:
            r = admin.post(
                "/api/users",
                json={
                    "full_name": u_spec["full_name"],
                    "email": u_spec["email"],
                    "password": PW,
                    "role": u_spec["role"],
                    "team_id": target_team_id,
                },
            )
            assert r.status_code == 201, f"Failed creating user {u_spec['email']}: {r.text}"
            user = r.json()
            users_by_email[email_key] = user
            print(f"  [User] Created '{u_spec['full_name']}' <{u_spec['email']}>")

        # Assign team leadership if declared
        for led_team_name in u_spec.get("is_lead_of", []):
            led_team = teams_by_name[led_team_name.lower()]
            r = admin.post(f"/api/teams/{led_team['id']}/leaders", json={"user_id": user["id"]})
            assert r.status_code in (200, 201, 409), f"Leadership assignment error: {r.text}"

        # Upsert Skill Profile
        if "skills" in u_spec:
            r = admin.put(
                f"/api/users/{user['id']}/skill-profile",
                json={
                    "skills": u_spec["skills"],
                    "years_experience": u_spec.get("years_experience", 0),
                    "bio": u_spec.get("bio", ""),
                },
            )
            assert r.status_code == 200, f"Skill profile error for {u_spec['email']}: {r.text}"

    print(f"\n[SUCCESS] All {len(TEAMS_DATA)} Teams, {len(CATEGORIES_DATA)} Categories, and {len(USERS_DATA)} Gujarati Users with full Skill Profiles are seeded.")
    return {
        "teams": teams_by_name,
        "categories": cats_by_name,
        "users": users_by_email,
    }


# ---------------------------------------------------------------------------
# Quickstart Scenarios Walk (Feature 003 Validation)
# ---------------------------------------------------------------------------

def run_scenarios(admin: httpx.Client, seeded: dict[str, Any]) -> int:
    ok = 0

    def check(name: str, cond: bool) -> None:
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name)
        if cond:
            ok += 1

    print("\n" + "=" * 60)
    print("Replaying Feature 003 Quickstart Walk Scenarios")
    print("=" * 60)

    # Actor mapping to real seeded Gujarati entities
    leader = seeded["users"]["devendra.patel@ticket.local"]       # Support TL
    member_a = seeded["users"]["priya.bhavsar@ticket.local"]      # Support Member
    member_b = seeded["users"]["rahul.shah@ticket.local"]         # Support Member
    other_leader = seeded["users"]["chirag.patel@ticket.local"]   # Platform Engineering TL (non-Support leader)
    requester = seeded["users"]["parth.mehta@ticket.local"]        # Platform Engineering Member

    cat_approval = seeded["categories"]["access & elevated permissions"]
    cat_open = seeded["categories"]["network & vpn issues"]

    req = login(requester["email"])

    # --- Scenario 1 (SC-001): approval-needed ticket rejected with reason.
    print("\n--- Scenario 1: Approval Workflow & Non-Author Rejections ---")
    r = req.post("/api/tickets", json={
        "category_id": cat_approval["id"],
        "description": "Production DB Access request for quarterly audit", "priority": "high",
    })
    check("S1.1 pending_approval on create",
          r.status_code == 201 and r.json()["status"] == "pending_approval")
    tid = r.json()["id"]

    lead = login(leader["email"])
    check("S1.2 leader sees pending queue",
          any(t["id"] == tid
              for t in lead.get("/api/tickets?status=pending_approval").json()))
    r = lead.post(f"/api/tickets/{tid}/reject",
                  json={"reason": "Duplicate of an existing audit request"})
    check("S1.3 reject with reason",
          r.status_code == 200 and r.json()["status"] == "rejected"
          and r.json()["rejection_reason"] == "Duplicate of an existing audit request")
    check("S1.4 creator still sees reason",
          req.get(f"/api/tickets/{tid}").json()["rejection_reason"] is not None)
    check("S1.5 terminal for approve",
          lead.post(f"/api/tickets/{tid}/approve").status_code == 409)
    check("S1.5 terminal for assign",
          lead.post(f"/api/tickets/{tid}/assign",
                    json={"assignee_id": member_a["id"]}).status_code == 409)
    check("S1.5 non-actor status change refused",
          lead.post(f"/api/tickets/{tid}/status",
                    json={"to_status": "open"}).status_code == 403)

    # Non-designated leader refused on a fresh pending ticket.
    r = req.post("/api/tickets", json={
        "category_id": cat_approval["id"],
        "description": "Temporary staging jump-host access", "priority": "low",
    })
    tid2 = r.json()["id"]
    ops_lead = login(other_leader["email"])
    check("S1.6 non-designated leader 403",
          ops_lead.post(f"/api/tickets/{tid2}/reject", json={}).status_code == 403)
    lead.post(f"/api/tickets/{tid2}/reject", json={})  # clean up

    # A leader's own ticket can never be self-decided (FR-008).
    r = lead.post("/api/tickets", json={
        "category_id": cat_approval["id"],
        "description": "Leader personal elevated console token", "priority": "medium",
    })
    check("S1.7 creator cannot self-decide",
          lead.post(f"/api/tickets/{r.json()['id']}/approve").status_code == 403)

    # --- Scenario 2 (SC-002): open ticket walked to done.
    print("\n--- Scenario 2: Direct Open Ticket Lifecycle Walk to Done ---")
    r = req.post("/api/tickets", json={
        "category_id": cat_open["id"],
        "description": "Office floor 2 switch dropping VLAN packets", "priority": "critical",
    })
    check("S2.1 open immediately",
          r.status_code == 201 and r.json()["status"] == "open")
    tid3 = r.json()["id"]
    r = admin.post(f"/api/tickets/{tid3}/assign", json={"assignee_id": member_a["id"]})
    check("S2.2 assignment keeps status open",
          r.status_code == 200 and r.json()["status"] == "open")
    mem_a = login(member_a["email"])
    statuses = [
        mem_a.post(f"/api/tickets/{tid3}/status", json={"to_status": target}).status_code
        for target in ("in_progress", "on_hold", "in_progress", "done")
    ]
    check("S2.3-4 walk to done", statuses == [200, 200, 200, 200])
    check("S2.5 done is terminal",
          mem_a.post(f"/api/tickets/{tid3}/status",
                     json={"to_status": "in_progress"}).status_code == 409)

    # --- Scenario 3: reassignment and history completeness (SC-004).
    print("\n--- Scenario 3: Reassignment & Immutable Audit History ---")
    r = req.post("/api/tickets", json={
        "category_id": cat_open["id"],
        "description": "Core router BGP session flapping", "priority": "medium",
    })
    tid4 = r.json()["id"]
    admin.post(f"/api/tickets/{tid4}/assign", json={"assignee_id": member_a["id"]})
    mem_a.post(f"/api/tickets/{tid4}/status", json={"to_status": "in_progress"})
    r = admin.post(f"/api/tickets/{tid4}/assign", json={"assignee_id": member_b["id"]})
    check("S3.1 reassignment keeps status",
          r.status_code == 200 and r.json()["status"] == "in_progress")
    check("S3.1b member A lost rights",
          mem_a.post(f"/api/tickets/{tid4}/status",
                     json={"to_status": "on_hold"}).status_code == 403)
    mem_b = login(member_b["email"])
    check("S3.1c member B gained rights",
          mem_b.post(f"/api/tickets/{tid4}/status",
                     json={"to_status": "on_hold"}).status_code == 200)
    history = req.get(f"/api/tickets/{tid4}/history").json()
    check("S3.2 full ordered history",
          [e["event_type"] for e in history]
          == ["created", "assigned", "status_changed", "reassigned", "status_changed"])
    check("S3.3 no mutation routes",
          httpx.put(f"{BASE}/api/tickets/{tid4}/history").status_code == 405
          and httpx.delete(f"{BASE}/api/tickets/{tid4}/history").status_code == 405)

    # --- Scenario 4 (SC-005): wrong-role denials.
    print("\n--- Scenario 4: Permission Denials & Role Boundaries ---")
    check("S4 assign as member",
          mem_b.post(f"/api/tickets/{tid4}/assign",
                     json={"assignee_id": member_a["id"]}).status_code == 403)
    r = req.post("/api/tickets", json={
        "category_id": cat_approval["id"],
        "description": "Privileged role grant request", "priority": "low",
    })
    tid5 = r.json()["id"]
    check("S4 approve as member",
          req.post(f"/api/tickets/{tid5}/approve").status_code == 403)
    check("S4 status on others' ticket",
          req.post(f"/api/tickets/{tid4}/status",
                   json={"to_status": "in_progress"}).status_code == 403)

    # --- Scenario 5: concurrent conflicting actions — exactly one wins.
    print("\n--- Scenario 5: Concurrency Safety & Mutex Locking ---")
    r = req.post("/api/tickets", json={
        "category_id": cat_open["id"],
        "description": "Conflict resolution verification test", "priority": "high",
    })
    tid6 = r.json()["id"]
    admin.post(f"/api/tickets/{tid6}/assign", json={"assignee_id": member_a["id"]})
    ra = mem_a.post(f"/api/tickets/{tid6}/status", json={"to_status": "in_progress"})
    rb = admin.post(f"/api/tickets/{tid6}/status",
                    json={"to_status": "in_progress"})  # stale view of the ticket
    check("S5 exactly one wins", ra.status_code == 200 and rb.status_code == 409)
    history = admin.get(f"/api/tickets/{tid6}/history").json()
    check("S5 no duplicate history",
          len([e for e in history if e["event_type"] == "status_changed"]) == 1)

    # --- Additional Representative Active Organization Tickets ---
    print("\n--- Seeding Additional Representative Enterprise Tickets ---")
    c_hw = seeded["categories"]["hardware & workstation procurement"]
    c_bug = seeded["categories"]["application bug & error"]
    c_bill = seeded["categories"]["billing & invoicing inquiries"]

    forum = seeded["users"]["forum.joshi@ticket.local"]
    hardik = seeded["users"]["hardik.shah@ticket.local"]
    mansi = seeded["users"]["mansi.pandya@ticket.local"]
    jagruti = seeded["users"]["jagruti.patel@ticket.local"]

    # 1. Hardware approval ticket
    forum_c = login(forum["email"])
    r = forum_c.post("/api/tickets", json={
        "category_id": c_hw["id"],
        "description": "Ergonomic 4K 27-inch secondary monitor for UI accessibility evaluations",
        "priority": "medium",
    })
    if r.status_code == 201:
        print(f"  [Ticket #{r.json()['id']}] Created: Hardware procurement (pending_approval)")

    # 2. Open Bug report assigned to Backend
    mansi_c = login(mansi["email"])
    r = mansi_c.post("/api/tickets", json={
        "category_id": c_bug["id"],
        "description": "FastAPI background worker timeout during batch CSV user export",
        "priority": "high",
    })
    if r.status_code == 201:
        t_bug_id = r.json()["id"]
        admin.post(f"/api/tickets/{t_bug_id}/assign", json={"assignee_id": hardik["id"]})
        hardik_c = login(hardik["email"])
        hardik_c.post(f"/api/tickets/{t_bug_id}/status", json={"to_status": "in_progress"})
        print(f"  [Ticket #{t_bug_id}] Created & in_progress: Application bug assigned to Hardik Shah")

    # 3. Resolved Billing ticket
    jagruti_c = login(jagruti["email"])
    r = jagruti_c.post("/api/tickets", json={
        "category_id": c_bill["id"],
        "description": "Adjust enterprise subscription seat count from 50 to 75",
        "priority": "low",
    })
    if r.status_code == 201:
        t_bill_id = r.json()["id"]
        admin.post(f"/api/tickets/{t_bill_id}/assign", json={"assignee_id": leader["id"]})
        lead.post(f"/api/tickets/{t_bill_id}/status", json={"to_status": "in_progress"})
        lead.post(f"/api/tickets/{t_bill_id}/status", json={"to_status": "done"})
        print(f"  [Ticket #{t_bill_id}] Created & done: Billing seat adjustment handled by Devendra Patel")

    print(f"\n{ok} quickstart checks passed successfully!")
    return 0 if ok == 23 else 1


def main() -> int:
    seed_only = "--seed-only" in sys.argv
    skip_reset = "--no-reset" in sys.argv

    if not skip_reset:
        asyncio.run(empty_down_database())

    print(f"\nConnecting to API at {BASE} as Super Admin ({ADMIN_EMAIL})...")
    admin = login(ADMIN_EMAIL, ADMIN_PASSWORD)
    seeded = seed_organization(admin)

    if seed_only:
        print("\n[--seed-only requested]: skipping scenario walk.")
        return 0

    return run_scenarios(admin, seeded)


if __name__ == "__main__":
    sys.exit(main())
