from django.core.management.base import BaseCommand
from django.db import transaction

from compass.models import (
    CareerPath,
    CareerSkill,
    LearningResource,
    QuizChoice,
    QuizQuestion,
)


CAREER_PATHS = [
    (
        "Coding",
        "Software development, algorithms, backend/frontend engineering, and building applications.",
    ),
    (
        "UI/UX Design",
        "User research, wireframing, prototyping, visual design, and crafting intuitive interfaces.",
    ),
    (
        "Networking",
        "Network architecture, routing and switching, cloud infrastructure, and connectivity.",
    ),
    (
        "Cybersecurity",
        "Threat analysis, penetration testing, defensive security, and protecting systems and data.",
    ),
]

STARTER_QUESTIONS = [
    (
        1,
        "Which class project sounds most exciting to build?",
        {
            "Coding": "Build a full-stack web or mobile application from scratch.",
            "UI/UX Design": "Design an interactive prototype and conduct usability testing.",
            "Networking": "Configure routers, VLANs, and a reliable campus network.",
            "Cybersecurity": "Audit an app for vulnerabilities and write a security report.",
        },
    ),
    (
        2,
        "When a system breaks, what is your first instinct?",
        {
            "Coding": "Read the stack trace and debug the source code.",
            "UI/UX Design": "Check where users got confused in the workflow.",
            "Networking": "Inspect traffic, DNS, and server connectivity.",
            "Cybersecurity": "Check logs for unauthorized access or suspicious activity.",
        },
    ),
    (
        3,
        "Which skill would you like to master first?",
        {
            "Coding": "Data structures, APIs, and clean architecture.",
            "UI/UX Design": "Design systems, typography, and user journey mapping.",
            "Networking": "TCP/IP, firewall rules, and cloud networking.",
            "Cybersecurity": "Ethical hacking, cryptography, and incident response.",
        },
    ),
    (
        4,
        "What kind of work output gives you the most satisfaction?",
        {
            "Coding": "Shipping clean, well-tested features that solve real problems.",
            "UI/UX Design": "Turning complex tasks into effortless, attractive screens.",
            "Networking": "Keeping distributed systems fast, reachable, and resilient.",
            "Cybersecurity": "Hardening defenses and preventing data breaches.",
        },
    ),
    (
        5,
        "Which toolset are you most curious to explore?",
        {
            "Coding": "Python, JavaScript, Git, and automated test frameworks.",
            "UI/UX Design": "Figma, wireframing kits, and accessibility checkers.",
            "Networking": "Wireshark, Cisco Packet Tracer, and Linux networking tools.",
            "Cybersecurity": "Nmap, Burp Suite, SIEM dashboards, and threat labs.",
        },
    ),
    (
        6,
        "In a team hackathon, which role would you pick?",
        {
            "Coding": "Backend or frontend developer writing the core logic.",
            "UI/UX Design": "Product designer shaping the user flow and interface.",
            "Networking": "Infrastructure lead managing deployment and server uptime.",
            "Cybersecurity": "Security lead reviewing auth, input handling, and data safety.",
        },
    ),
]


CAREER_DETAILS = {
    "Coding": {
        "job_roles": "Software Developer, Backend Engineer, Full-Stack Web Developer, Mobile App Developer, QA Automation Engineer",
        "skills": [
            ("Python / Programming Logic", "Writing clean functions, loops, OOP, and problem-solving.", 4),
            ("Data Structures & Algorithms", "Arrays, hash maps, trees, sorting, and complexity analysis.", 4),
            ("Web Frameworks & APIs", "Building RESTful endpoints and server-rendered apps (e.g., Django).", 4),
            ("Relational Databases & SQL", "Schema design, joins, migrations, and query optimization.", 4),
            ("Git & Automated Testing", "Branching, pull requests, unit tests, and debugging.", 3),
        ],
        "resources": [
            ("freeCodeCamp - Scientific Computing with Python", "https://www.freecodecamp.org/learn/scientific-computing-with-python/", "Course"),
            ("Django Official Documentation & Tutorial", "https://docs.djangoproject.com/en/stable/intro/tutorial01/", "Docs"),
            ("MDN Web Docs - Learn Web Development", "https://developer.mozilla.org/en-US/docs/Learn", "Docs"),
        ],
    },
    "UI/UX Design": {
        "job_roles": "UI/UX Designer, Product Designer, Interaction Designer, UX Researcher, Design Systems Specialist",
        "skills": [
            ("Wireframing & Prototyping", "Creating low- and high-fidelity interactive prototypes.", 4),
            ("User Research & Usability Testing", "Conducting interviews, user flows, and heuristic evaluations.", 4),
            ("Visual Hierarchy & Typography", "Layout grids, color contrast, spacing, and readable type.", 4),
            ("Design Tools (Figma)", "Components, auto-layout, variants, and shared design systems.", 4),
            ("Web Accessibility (WCAG)", "Designing inclusive interfaces for keyboard and screen-reader users.", 3),
        ],
        "resources": [
            ("Figma Learn - Design Basics", "https://help.figma.com/hc/en-us/categories/360002051613", "Docs"),
            ("Laws of UX", "https://lawsofux.com/", "Docs"),
            ("Google UX Design Foundations (Coursera Audit)", "https://www.coursera.org/learn/foundations-user-experience-design", "Course"),
        ],
    },
    "Networking": {
        "job_roles": "Network Administrator, Network Engineer, Systems Administrator, Cloud Infrastructure Engineer, NOC Technician",
        "skills": [
            ("TCP/IP & Subnetting", "IPv4/IPv6 addressing, CIDR notation, and packet routing.", 4),
            ("Routing & Switching (VLANs)", "Configuring switches, VLANs, trunking, and static/dynamic routes.", 4),
            ("DNS, DHCP & Core Services", "Troubleshooting name resolution, IP allocation, and gateways.", 4),
            ("Linux & CLI Administration", "Managing servers, SSH, network interfaces, and system logs.", 4),
            ("Cloud & Firewall Fundamentals", "Security groups, VPNs, load balancers, and uptime monitoring.", 3),
        ],
        "resources": [
            ("Cisco Networking Academy - Networking Basics", "https://www.netacad.com/courses/networking-basics", "Course"),
            ("Cloudflare Learning Center - What is DNS?", "https://www.cloudflare.com/learning/dns/what-is-dns/", "Docs"),
            ("Wireshark Official User's Guide", "https://www.wireshark.org/docs/wsug_html_chunked/", "Docs"),
        ],
    },
    "Cybersecurity": {
        "job_roles": "SOC Analyst, Penetration Tester, Application Security Engineer, Incident Responder, Vulnerability Analyst",
        "skills": [
            ("Web Application Security (OWASP)", "Preventing SQLi, XSS, CSRF, and broken access control.", 4),
            ("Network Security & Traffic Analysis", "Detecting suspicious packets, port scans, and anomalies.", 4),
            ("Linux & Scripting for Security", "Automating checks and inspecting logs in Linux environments.", 4),
            ("Vulnerability Assessment", "Scanning, triaging CVEs, and writing remediation reports.", 4),
            ("Identity, Auth & Cryptography", "Hashing, TLS/HTTPS, least privilege, and MFA concepts.", 3),
        ],
        "resources": [
            ("OWASP Top Ten Web Application Security Risks", "https://owasp.org/www-project-top-ten/", "Docs"),
            ("TryHackMe - Pre Security & Intro Labs", "https://tryhackme.com/path/outline/presecurity", "Practice"),
            ("PortSwigger Web Security Academy", "https://portswigger.net/web-security", "Practice"),
        ],
    },
}


class Command(BaseCommand):
    help = "Seed default IT career paths and starter quiz questions."

    @transaction.atomic
    def handle(self, *args, **options):
        careers = {}
        created_careers = 0
        for name, description in CAREER_PATHS:
            details = CAREER_DETAILS.get(name, {})
            job_roles = details.get("job_roles", "")
            career, created = CareerPath.objects.get_or_create(
                name=name,
                defaults={"description": description, "job_roles": job_roles},
            )
            update_fields = []
            if not created and not career.description:
                career.description = description
                update_fields.append("description")
            if not created and not career.job_roles and job_roles:
                career.job_roles = job_roles
                update_fields.append("job_roles")
            if update_fields:
                career.save(update_fields=update_fields)
            careers[name] = career
            if created:
                created_careers += 1

            for skill_name, skill_desc, target_level in details.get("skills", []):
                CareerSkill.objects.get_or_create(
                    career_path=career,
                    name=skill_name,
                    defaults={
                        "description": skill_desc,
                        "target_level": target_level,
                    },
                )

            for res_title, res_url, res_type in details.get("resources", []):
                LearningResource.objects.get_or_create(
                    career_path=career,
                    title=res_title,
                    defaults={
                        "url": res_url,
                        "resource_type": res_type,
                        "is_free": True,
                    },
                )

        created_questions = 0
        for order, text, choices_map in STARTER_QUESTIONS:
            question, created = QuizQuestion.objects.get_or_create(
                text=text,
                defaults={"order": order, "is_active": True},
            )
            if created:
                created_questions += 1
            for career_name, choice_text in choices_map.items():
                QuizChoice.objects.get_or_create(
                    question=question,
                    career_path=careers[career_name],
                    defaults={"text": choice_text},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_careers} career paths and "
                f"{created_questions} starter questions added."
            )
        )
