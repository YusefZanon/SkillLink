"""Demo users, jobs, applications and conversations. Safe to run repeatedly."""
import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    Activity, Application, ClientProfile, Conversation, ConversationParticipant, FreelancerProfile, Job, Message,
    Notification, TokenTransaction, User,
)
from app.services.users import get_or_create_skills

log = logging.getLogger("seed")

DEMO_PASSWORD = "Demo12345"
DEMO_DOMAIN = "demo.skilllink.app"

CLIENTS = [
    ("ahmed.hassan", "Ahmed Hassan", "TechVision", "Cairo, Egypt", "Product company building SaaS tools for retailers."),
    ("sarah.mohamed", "Sarah Mohamed", "Creative Studio", "Alexandria, Egypt", "Design studio for mobile-first brands."),
    ("omar.khaled", "Omar Khaled", "NextGen", "Giza, Egypt", "Start-up studio launching web platforms."),
    ("laila.mostafa", "Laila Mostafa", "Bright Media", "Dubai, UAE", "Digital marketing agency."),
]

FREELANCERS = [
    ("mohamed.ahmed", "Mohamed Ahmed", "Frontend Developer", "Cairo, Egypt", Decimal("15"),
     "Passionate frontend developer building modern and responsive web applications with React.",
     ["React", "JavaScript", "HTML", "CSS", "UI Design"]),
    ("mariam.ali", "Mariam Ali", "UI/UX Designer", "Mansoura, Egypt", Decimal("18"),
     "Product designer focused on clean mobile experiences, design systems and usability testing.",
     ["Figma", "UI Design", "Prototyping", "User Research"]),
    ("youssef.ibrahim", "Youssef Ibrahim", "Full Stack Developer", "Cairo, Egypt", Decimal("25"),
     "Full stack engineer shipping web platforms with React, Node.js, Python and PostgreSQL.",
     ["React", "Node.js", "Python", "PostgreSQL", "MongoDB"]),
    ("nour.hassan", "Nour Hassan", "Content Writer & Translator", "Amman, Jordan", Decimal("12"),
     "Bilingual Arabic/English writer for websites, blogs and product documentation.",
     ["Copywriting", "Translation", "SEO", "Arabic"]),
]

VERIFIED = {"ahmed.hassan", "sarah.mohamed", "mohamed.ahmed", "mariam.ali"}

# (client, title, category, work_type, min, max, payment, experience, featured, days_ago, deadline_days, skills, desc)
JOBS = [
    ("ahmed.hassan", "React Frontend Developer", "Web Development", "Remote", 500, 800, "fixed", "Intermediate",
     True, 0, 30, ["React", "JavaScript", "CSS"],
     "We are looking for a React developer to build responsive web interfaces and reusable components for our "
     "retail dashboard."),
    ("sarah.mohamed", "UI/UX Designer for Mobile App", "UI/UX Design", "Remote", 300, 600, "fixed", "Intermediate",
     False, 0, 25, ["Figma", "UI Design", "Prototyping"],
     "Design a clean and user-friendly mobile application experience using Figma, including a clickable prototype."),
    ("ahmed.hassan", "JavaScript Developer", "Web Development", "Hybrid", 20, 30, "hourly", "Entry Level",
     False, 1, 40, ["JavaScript", "HTML", "CSS"],
     "Help our team develop and maintain JavaScript web applications. Around 20 hours per week."),
    ("omar.khaled", "Full Stack Web Developer", "Web Development", "Remote", 900, 1500, "fixed", "Expert",
     True, 1, 45, ["React", "Node.js", "MongoDB"],
     "Build a complete web platform with a modern frontend, a REST API and a database. Clean code and tests required."),
    ("laila.mostafa", "Landing Page Designer", "UI/UX Design", "Remote", 150, 300, "fixed", "Entry Level",
     False, 2, 20, ["Figma", "Landing Pages", "UI Design"],
     "Create a modern landing page design for a new digital product launch, desktop and mobile versions."),
    ("laila.mostafa", "Arabic/English Blog Writer", "Writing & Translation", "Remote", 100, 250, "fixed",
     "Intermediate", False, 3, 30, ["Copywriting", "Arabic", "SEO"],
     "Write eight SEO-friendly blog posts in Arabic and English about digital marketing for small businesses."),
    ("omar.khaled", "Python API Developer", "Data & AI", "Remote", 600, 900, "fixed", "Expert",
     False, 4, 35, ["Python", "PostgreSQL", "FastAPI"],
     "Build a documented REST API with authentication and PostgreSQL for an internal analytics tool."),
    ("sarah.mohamed", "Brand Identity & Social Media Kit", "Graphic Design", "Remote", 150, 300, "fixed",
     "Intermediate", False, 5, 28, ["Branding", "Illustrator", "Social Media"],
     "Create a brand identity and a set of social media templates for a new coffee shop."),
    ("ahmed.hassan", "Mobile App Developer (Flutter)", "Mobile Development", "Onsite", 1000, 2000, "fixed", "Expert",
     False, 6, 60, ["Flutter", "Dart", "Firebase"],
     "Develop a cross-platform shopping app connected to our existing API. Work from our Cairo office."),
    ("laila.mostafa", "Social Media Ads Specialist", "Digital Marketing", "Remote", 15, 25, "hourly",
     "Intermediate", False, 7, 30, ["Facebook Ads", "Google Ads", "Analytics"],
     "Plan and run paid social campaigns for three e-commerce clients and report results weekly."),
]

# (freelancer, job title, status, cover letter)
APPLICATIONS = [
    ("mohamed.ahmed", "React Frontend Developer", "shortlisted",
     "Hi! I have built several React dashboards with reusable components. I'd love to help."),
    ("mohamed.ahmed", "Landing Page Designer", "under_review",
     "I can design and also implement the landing page in React if needed."),
    ("mariam.ali", "UI/UX Designer for Mobile App", "accepted",
     "I specialise in mobile UX and can deliver a full Figma prototype in two weeks."),
    ("youssef.ibrahim", "Full Stack Web Developer", "under_review",
     "Experienced with React, Node.js and MongoDB. Portfolio available on request."),
    ("youssef.ibrahim", "React Frontend Developer", "under_review",
     "I build React frontends with tests and clean component structure."),
    ("nour.hassan", "Arabic/English Blog Writer", "under_review",
     "Native Arabic speaker, fluent English. I write SEO content for marketing agencies."),
]

# (freelancer, job title, [(from_freelancer?, text)])
CONVERSATIONS = [
    ("mohamed.ahmed", "React Frontend Developer", [
        (False, "Hi Mohamed! I checked your profile and I really like your work."),
        (True, "Thank you! I would love to hear more about the project."),
        (False, "Can you build a responsive dashboard using React?"),
        (True, "Absolutely! I have experience building dashboards with React."),
        (False, "That sounds great. Can we discuss the requirements tomorrow?"),
    ]),
    ("mariam.ali", "UI/UX Designer for Mobile App", [
        (False, "Welcome aboard, Mariam! I've accepted your application."),
        (True, "Thank you! I'll share the first wireframes by Thursday."),
    ]),
]


def demo_email(handle: str) -> str:
    return f"{handle}@{DEMO_DOMAIN}"


async def seed_demo(db: AsyncSession) -> None:
    if await db.scalar(select(User.id).where(User.email == demo_email(FREELANCERS[0][0]))):
        log.info("Demo data already present; skipping.")
        return

    now = datetime.now(UTC)
    password_hash = hash_password(DEMO_PASSWORD)
    users: dict[str, User] = {}

    for handle, name, company, location, bio in CLIENTS:
        user = User(id=uuid.uuid4(), email=demo_email(handle), password_hash=password_hash, full_name=name,
                    role="client", token_balance=settings.welcome_bonus, is_verified=handle in VERIFIED)
        user.client_profile = ClientProfile(company_name=company, location=location, bio=bio)
        users[handle] = user
        db.add(user)

    for handle, name, title, location, rate, bio, skills in FREELANCERS:
        user = User(id=uuid.uuid4(), email=demo_email(handle), password_hash=password_hash, full_name=name,
                    role="freelancer", token_balance=settings.welcome_bonus + 200, is_verified=handle in VERIFIED)
        user.freelancer_profile = FreelancerProfile(title=title, location=location, hourly_rate=rate, bio=bio)
        user.skills = await get_or_create_skills(db, skills)
        users[handle] = user
        db.add(user)
    await db.flush()

    for user in users.values():
        db.add(TokenTransaction(user_id=user.id, type="bonus", amount=settings.welcome_bonus,
                                description="Welcome bonus"))
        if user.role == "freelancer":
            db.add(TokenTransaction(user_id=user.id, type="bonus", amount=200, description="Demo starter bonus"))
        db.add(Notification(user_id=user.id, title="Welcome to SkillLink!",
                            message="This is a demo account. Explore freely — nothing here is real."))

    jobs: dict[str, Job] = {}
    for (client, title, category, work_type, low, high, payment, experience, featured, days_ago, deadline_days,
         skills, description) in JOBS:
        job = Job(id=uuid.uuid4(), client_id=users[client].id, title=title, description=description,
                  category=category, work_type=work_type, budget_min=low, budget_max=high, payment_type=payment,
                  experience_level=experience, tokens_required=settings.application_token_cost,
                  featured=featured, status="open",
                  deadline=date.today() + timedelta(days=deadline_days),
                  created_at=now - timedelta(days=days_ago, hours=len(jobs)))
        job.skills = await get_or_create_skills(db, skills)
        jobs[title] = job
        db.add(job)
        db.add(Activity(user_id=users[client].id, type="published", title="Job published", description=title,
                        created_at=job.created_at))
    # One job waits for approval, so the admin page is not empty.
    db.add(Job(id=uuid.uuid4(), client_id=users["omar.khaled"].id, title="Online Store Product Photos",
               description="Edit and retouch 60 product photos for an online store, with a consistent white background.",
               category="Graphic Design", work_type="Remote", budget_min=80, budget_max=160, payment_type="fixed",
               experience_level="Entry Level", tokens_required=settings.application_token_cost, status="pending",
               deadline=date.today() + timedelta(days=21)))
    await db.flush()

    applications: dict[tuple[str, str], Application] = {}
    for handle, title, status_, letter in APPLICATIONS:
        job, freelancer = jobs[title], users[handle]
        application = Application(id=uuid.uuid4(), job_id=job.id, freelancer_id=freelancer.id, cover_letter=letter,
                                  status=status_, tokens_spent=job.tokens_required)
        if status_ == "accepted":
            job.status = "in_progress"
        freelancer.token_balance -= job.tokens_required
        applications[(handle, title)] = application
        db.add(application)
        db.add(TokenTransaction(user_id=freelancer.id, type="spent", amount=-job.tokens_required,
                                description=f"Application: {title}", reference_id=application.id))
        db.add(Activity(user_id=freelancer.id, type="application", title="Application submitted",
                        description=f"You applied for {title}."))
    await db.flush()

    for handle, title, lines in CONVERSATIONS:
        application = applications[(handle, title)]
        freelancer_id, client_id = users[handle].id, jobs[title].client_id
        conversation = Conversation(id=uuid.uuid4(), application_id=application.id)
        db.add(conversation)
        await db.flush()
        start = now - timedelta(hours=len(lines) + 1)
        last = None
        for index, (from_freelancer, text_) in enumerate(lines):
            last = start + timedelta(minutes=7 * index)
            db.add(Message(conversation_id=conversation.id, sender_id=freelancer_id if from_freelancer else client_id,
                           body=text_, created_at=last))
        conversation.last_message_at = last
        db.add_all([
            ConversationParticipant(conversation_id=conversation.id, user_id=freelancer_id,
                                    last_read_at=start + timedelta(minutes=7 * (len(lines) - 2))),
            ConversationParticipant(conversation_id=conversation.id, user_id=client_id, last_read_at=last),
        ])

    await db.commit()
    log.info("Seeded demo data: %d users, %d jobs, %d applications", len(users), len(jobs), len(applications))
