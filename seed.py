"""
Seed Script for Deep Agents Virtual Filesystem

Loads seed data into the storage backends:
- S3: Company documentation from ./s3/
- SQLite: User profiles and conversation history

Run with: python seed.py
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from backends.s3_backend import S3Backend
from backends.sqlite_backend import SQLiteBackend

load_dotenv()

# --- Seed data: Users and their conversations ---

USERS = [
    {
        "slug": "sarah-chen",
        "name": "Sarah Chen",
        "email": "sarah.chen@techstartup.com",
        "role": "Engineering Manager",
        "company": "TechStartup Inc",
        "industry": "SaaS",
        "team_size": 12,
        "interests": ["automation", "code quality", "CI/CD"],
        "current_tools": ["GitHub", "Jenkins", "SonarQube"],
        "budget": "$50k-100k",
        "decision_timeline": "Q1 2025",
        "requirements": None,
        "conversations": [
            {
                "date": "2024-10-15",
                "title": "Initial Discovery Call",
                "notes": [
                    "Team of 12 engineers, growing to 20 by Q2",
                    "Currently using SonarQube but unhappy with false positives",
                    "Interested in DeepCode for AI-powered code review",
                    "Budget approved for developer tooling improvements",
                ],
            },
            {
                "date": "2024-11-02",
                "title": "Technical Deep Dive",
                "notes": [
                    "Demoed DeepCode - impressed with accuracy",
                    "Concerned about integration with existing GitHub workflows",
                    "Asked about custom rule configuration",
                    "Wants to trial with 3 repos first",
                ],
            },
            {
                "date": "2024-11-20",
                "title": "Trial Follow-up",
                "notes": [
                    "Trial going well - caught 3 critical bugs",
                    "Team adoption at 80% after 2 weeks",
                    "Requesting Team plan pricing for 15 users",
                    "Also interested in AutoTest integration",
                ],
            },
            {
                "date": "2024-12-05",
                "title": "Proposal Review",
                "notes": [
                    "Reviewed Team plan proposal",
                    "Wants annual billing discount",
                    "Need to include onboarding for new hires",
                    "Decision expected by end of January",
                ],
            },
        ],
    },
    {
        "slug": "marcus-johnson",
        "name": "Marcus Johnson",
        "email": "mjohnson@citygeneral.org",
        "role": "CTO",
        "company": "City General Hospital",
        "industry": "Healthcare",
        "team_size": 45,
        "interests": ["patient management", "data security", "compliance"],
        "current_tools": ["Epic Systems", "Custom EHR", "Splunk"],
        "budget": "$200k+",
        "decision_timeline": "Q2 2025",
        "requirements": ["HIPAA", "SOC2"],
        "conversations": [
            {
                "date": "2024-09-20",
                "title": "Initial Meeting",
                "notes": [
                    "Hospital with 500+ beds, 45 IT staff",
                    "Looking to modernize patient management system",
                    "Critical requirement: HIPAA compliance",
                    "Current Epic integration must be maintained",
                ],
            },
            {
                "date": "2024-10-10",
                "title": "Security Review",
                "notes": [
                    "Reviewed security architecture in detail",
                    "Needs on-premise deployment option",
                    "BAA agreement is mandatory",
                    "IT security team will conduct penetration testing",
                ],
            },
            {
                "date": "2024-11-05",
                "title": "Technical Requirements",
                "notes": [
                    "HL7 FHIR integration required",
                    "Must support 10,000+ concurrent users",
                    "Real-time alerting for critical patient events",
                    "99.99% uptime SLA needed",
                ],
            },
            {
                "date": "2024-12-01",
                "title": "Budget Planning",
                "notes": [
                    "Hospital board approved healthcare IT budget",
                    "Looking at PatientFlow + MedInsight bundle",
                    "Needs multi-year pricing for budget planning",
                    "Implementation timeline: 6-month rollout",
                ],
            },
        ],
    },
    {
        "slug": "elena-rodriguez",
        "name": "Elena Rodriguez",
        "email": "e.rodriguez@greenmanufacturing.com",
        "role": "Sustainability Director",
        "company": "Green Manufacturing Co",
        "industry": "Manufacturing",
        "team_size": 8,
        "interests": ["carbon tracking", "ESG reporting", "supply chain"],
        "current_tools": ["Excel", "SAP", "Custom dashboards"],
        "budget": "$25k-50k",
        "decision_timeline": "Immediate",
        "requirements": ["SEC compliance", "EU taxonomy"],
        "conversations": [
            {
                "date": "2024-10-01",
                "title": "Urgent Inquiry",
                "notes": [
                    "New SEC climate disclosure rules driving urgency",
                    "Currently tracking emissions manually in Excel",
                    "Needs automated carbon tracking across 5 facilities",
                    "Board presentation on sustainability in 6 weeks",
                ],
            },
            {
                "date": "2024-10-08",
                "title": "Product Demo",
                "notes": [
                    "Demoed CarbonTrack - exactly what they need",
                    "Interested in SupplyGreen for Scope 3 emissions",
                    "Needs data import from SAP ERP system",
                    "Asked about ESGReport for SEC compliance",
                ],
            },
            {
                "date": "2024-10-15",
                "title": "Fast-Track Evaluation",
                "notes": [
                    "Approved Sustainability Suite bundle",
                    "Needs implementation within 4 weeks",
                    "Requesting dedicated onboarding specialist",
                    "EU taxonomy alignment is a bonus requirement",
                ],
            },
            {
                "date": "2024-10-22",
                "title": "Contract Negotiation",
                "notes": [
                    "Reviewing Business tier for CarbonTrack",
                    "Wants Professional SupplyGreen plan",
                    "Asking for non-profit-like discount (B-Corp certified)",
                    "Ready to sign if pricing works out",
                ],
            },
        ],
    },
    {
        "slug": "david-kim",
        "name": "David Kim",
        "email": "dkim@stateuniversity.edu",
        "role": "Director of Online Learning",
        "company": "State University",
        "industry": "Education",
        "team_size": 25,
        "interests": ["LMS", "AI assessment", "accessibility"],
        "current_tools": ["Blackboard", "Zoom", "Turnitin"],
        "budget": "$100k-200k",
        "decision_timeline": "Q3 2025",
        "requirements": ["ADA compliance"],
        "conversations": [
            {
                "date": "2024-09-15",
                "title": "RFI Response",
                "notes": [
                    "University with 30,000 students",
                    "Current Blackboard contract expiring August 2025",
                    "Need modern LMS with AI capabilities",
                    "ADA compliance is non-negotiable",
                ],
            },
            {
                "date": "2024-10-20",
                "title": "Campus Demo",
                "notes": [
                    "Demoed LearnHub and AssessAI to faculty committee",
                    "Faculty impressed with AI grading accuracy",
                    "Concerns about migration from Blackboard",
                    "Need to support SCORM and LTI standards",
                ],
            },
            {
                "date": "2024-11-10",
                "title": "Pilot Program Discussion",
                "notes": [
                    "Proposing pilot with Computer Science department",
                    "500 students in pilot, expanding if successful",
                    "Need integration with student information system",
                    "Faculty training plan required",
                ],
            },
            {
                "date": "2024-12-03",
                "title": "Procurement Process",
                "notes": [
                    "University procurement requires competitive bid",
                    "Need 3-year pricing for budget committee",
                    "Accessibility audit results needed before approval",
                    "Target decision: March 2025 board meeting",
                ],
            },
        ],
    },
    {
        "slug": "priya-sharma",
        "name": "Priya Sharma",
        "email": "priya@fintechinnovations.com",
        "role": "VP Engineering",
        "company": "FinTech Innovations",
        "industry": "Finance",
        "team_size": 60,
        "interests": ["code quality", "security scanning", "deployment"],
        "current_tools": ["GitLab", "Docker", "Kubernetes", "Snyk"],
        "budget": "$150k-300k",
        "decision_timeline": "Q1 2025",
        "requirements": ["SOC2", "PCI-DSS"],
        "conversations": [
            {
                "date": "2024-08-30",
                "title": "Conference Meeting",
                "notes": [
                    "Met at DevSecOps Summit",
                    "60-person engineering team, 5 squads",
                    "Need unified code quality + security platform",
                    "Currently using 4 different tools",
                ],
            },
            {
                "date": "2024-09-25",
                "title": "Security Requirements Review",
                "notes": [
                    "PCI-DSS compliance is mandatory",
                    "Need SAST, DAST, and SCA capabilities",
                    "Integration with GitLab CI/CD pipeline",
                    "SOC 2 audit coming in Q2 2025",
                ],
            },
            {
                "date": "2024-10-30",
                "title": "Proof of Concept",
                "notes": [
                    "Running POC with one squad (12 engineers)",
                    "DeepCode caught security vulnerabilities Snyk missed",
                    "AutoTest reduced test suite time by 40%",
                    "CloudDeploy integration with K8s working well",
                ],
            },
            {
                "date": "2024-11-15",
                "title": "Executive Presentation",
                "notes": [
                    "Presented ROI analysis to CTO",
                    "Projected 30% reduction in security incidents",
                    "Tool consolidation saves $80k/year",
                    "CTO approved Enterprise evaluation",
                ],
            },
            {
                "date": "2024-12-10",
                "title": "Enterprise Negotiation",
                "notes": [
                    "Requesting Enterprise pricing for all 3 products",
                    "Need custom SLA with 4-hour response time",
                    "Dedicated support engineer required",
                    "Multi-year discount discussion",
                ],
            },
        ],
    },
]


def get_all_files(directory: str) -> list[str]:
    """Recursively get all files in a directory."""
    files = []
    for root, _, filenames in os.walk(directory):
        for fname in sorted(filenames):
            fpath = os.path.join(root, fname)
            if os.path.isfile(fpath):
                files.append(fpath)
    return files


def seed_s3() -> None:
    """Upload company documentation to S3."""
    bucket = os.environ.get("AWS_S3_BUCKET")
    endpoint = os.environ.get("AWS_S3_ENDPOINT")
    access_key = os.environ.get("AWS_ACCESS_KEY_ID")
    secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY")
    region = os.environ.get("AWS_DEFAULT_REGION", "us-west-2")
    force_path_style = os.environ.get("AWS_S3_FORCE_PATH_STYLE", "").lower() in ("true", "1", "yes")

    if not all([access_key, secret_key, bucket]):
        print("Error: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_S3_BUCKET are required")
        sys.exit(1)

    print("\nSeeding S3 with company documentation...\n")

    s3 = S3Backend(
        bucket=bucket,
        prefix="docs",
        region=region,
        endpoint_url=endpoint,
        access_key_id=access_key,
        secret_access_key=secret_key,
        force_path_style=force_path_style,
    )

    s3_dir = "./s3"
    success_count = 0
    error_count = 0

    try:
        files = get_all_files(s3_dir)
        for file_path in files:
            relative_path = "/" + os.path.relpath(file_path, s3_dir)
            content = Path(file_path).read_text(encoding="utf-8")

            # Delete first to allow re-seeding
            s3.delete(relative_path)
            result = s3.write_force(relative_path, content)

            if result.error:
                print(f"  [FAIL] {relative_path}: {result.error}")
                error_count += 1
            else:
                print(f"  [OK]   {relative_path}")
                success_count += 1
    except Exception as e:
        print(f"  Error reading s3 directory: {e}")

    print(f"\n  Total: {success_count} succeeded, {error_count} failed")


def seed_sqlite() -> None:
    """Populate SQLite database with user profiles and conversations."""
    print("\nSeeding SQLite database...\n")

    Path("./data").mkdir(parents=True, exist_ok=True)
    db = SQLiteBackend("./data/memories.db")

    # Clear existing data for clean re-seed
    db.clear()

    user_count = 0
    conv_count = 0

    for user_data in USERS:
        # Insert user
        db.upsert_user({
            "slug": user_data["slug"],
            "name": user_data["name"],
            "email": user_data["email"],
            "role": user_data["role"],
            "company": user_data["company"],
            "industry": user_data["industry"],
            "team_size": user_data["team_size"],
            "interests": json.dumps(user_data["interests"]),
            "current_tools": json.dumps(user_data["current_tools"]),
            "budget": user_data["budget"],
            "decision_timeline": user_data["decision_timeline"],
            "requirements": json.dumps(user_data["requirements"]) if user_data["requirements"] else None,
        })

        print(f"  User: {user_data['name']}")
        user_count += 1

        # Insert conversations
        for conv in user_data["conversations"]:
            db.add_conversation(user_data["slug"], conv)
            conv_count += 1

        print(f"    {len(user_data['conversations'])} conversations")

    db.close()
    print(f"\n  Total: {user_count} users, {conv_count} conversations")


def main() -> None:
    print("=" * 60)
    print("Deep Agents Virtual Filesystem - Seed Script")
    print("=" * 60)

    seed_sqlite()
    seed_s3()

    print("\n" + "=" * 60)
    print("Seeding complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
