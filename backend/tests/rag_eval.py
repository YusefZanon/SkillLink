"""Step 7 evaluation of the assistant against the indexed user guide (main database, real models).

Run inside the backend container once the guide is indexed:
    python -m tests.rag_eval

Writes tests/rag_eval_report.md with:
  * retrieval hit rate on 30 questions (15 English, 15 Arabic), target >= 90% in the top 5
  * off-topic questions and whether they would be refused
  * time to first token and full answers for 10 questions (5 English, 5 Arabic)
"""
import asyncio
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.services import llm, rag

# question -> acceptable (slug, heading) pairs; a hit is a top-5 chunk from that page whose
# heading path contains the heading.
RETRIEVAL_SET = [
    # English
    ("How many tokens does it cost to apply to a job?", [("applying-and-tokens", "How many tokens does an application cost?")]),
    ("Do I get my tokens back if I withdraw my application?", [("applying-and-tokens", "When are tokens refunded?"), ("faq-troubleshooting", "Can I get my tokens back?"), ("saved-jobs-and-applications", "Withdrawing an application")]),
    ("How do I post a new project as a client?", [("posting-jobs", "Posting a new project"), ("getting-started", "Your first steps as a client")]),
    ("How can I accept a freelancer for my project?", [("reviewing-applicants", "Changing an application's status"), ("reviewing-applicants", "What happens when you accept someone")]),
    ("Can I change my account from freelancer to client?", [("accounts-and-roles", "Can I change my account type?")]),
    ("How is profile completion calculated?", [("freelancer-profile", "Profile completion")]),
    ("How do I message a client about my application?", [("saved-jobs-and-applications", "Messaging the client about an application"), ("messaging", "Starting a conversation"), ("faq-troubleshooting", "How do I contact a client before applying?")]),
    ("What does the blue double check mark mean in messages?", [("messaging", "Real-time features")]),
    ("How do I change my password?", [("notifications-and-settings", "Security"), ("accounts-and-roles", "Email address and password")]),
    ("What happens if my account is suspended?", [("accounts-and-roles", "Suspended accounts"), ("rules-and-safety", "Account suspension")]),
    ("I see the error You have already applied to this job", [("faq-troubleshooting", "You have already applied to this job."), ("applying-and-tokens", "Rules for applying")]),
    ("How do I filter jobs by category and sort by budget?", [("finding-jobs", "Searching and filtering")]),
    ("Can I delete a project that already has applicants?", [("posting-jobs", "Deleting or closing a project")]),
    ("How do I buy more tokens?", [("applying-and-tokens", "Getting tokens"), ("faq-troubleshooting", "Not enough tokens")]),
    ("What does the Shortlisted status mean?", [("saved-jobs-and-applications", "Application statuses"), ("reviewing-applicants", "Changing an application's status")]),
    # Arabic
    ("كم توكن يكلّف التقديم على وظيفة؟", [("applying-and-tokens", "كم توكن يكلّف التقدّم لوظيفة؟")]),
    ("هل تُسترد التوكنز إذا سحبت طلبي؟", [("applying-and-tokens", "متى تُسترد التوكنز؟"), ("faq-troubleshooting", "هل يمكنني استرداد التوكنز؟"), ("saved-jobs-and-applications", "سحب طلب")]),
    ("كيف أنشر مشروعاً جديداً كعميل؟", [("posting-jobs", "نشر مشروع جديد"), ("getting-started", "خطواتك الأولى كعميل")]),
    ("كيف أقبل مستقلاً في مشروعي؟", [("reviewing-applicants", "تغيير حالة الطلب"), ("reviewing-applicants", "ماذا يحدث عند قبول مستقل؟")]),
    ("هل يمكنني تغيير نوع حسابي من مستقل إلى عميل؟", [("accounts-and-roles", "هل يمكنني تغيير نوع حسابي؟")]),
    ("كيف تُحسب نسبة اكتمال الملف الشخصي؟", [("freelancer-profile", "نسبة اكتمال الملف")]),
    ("كيف أراسل العميل بخصوص طلبي؟", [("saved-jobs-and-applications", "مراسلة العميل بخصوص طلب"), ("messaging", "بدء محادثة"), ("faq-troubleshooting", "كيف أتواصل مع عميل قبل التقدّم؟")]),
    ("ماذا تعني علامة الصح المزدوجة الزرقاء في الرسائل؟", [("messaging", "الميزات الفورية")]),
    ("كيف أغيّر كلمة المرور؟", [("notifications-and-settings", "الأمان"), ("accounts-and-roles", "البريد الإلكتروني وكلمة المرور")]),
    ("ماذا يحدث إذا تم إيقاف حسابي؟", [("accounts-and-roles", "الحسابات الموقوفة"), ("rules-and-safety", "إيقاف الحسابات")]),
    ("لماذا لا أستطيع تسجيل الدخول؟", [("faq-troubleshooting", "لا أستطيع تسجيل الدخول")]),
    ("كيف أبحث عن وظائف وأصفّيها حسب الفئة؟", [("finding-jobs", "البحث والتصفية")]),
    ("هل يمكنني حذف مشروع تقدّم له مستقلون؟", [("posting-jobs", "حذف مشروع أو إغلاقه")]),
    ("كيف أحصل على المزيد من التوكنز؟", [("applying-and-tokens", "كيف أحصل على التوكنز؟"), ("faq-troubleshooting", "Not enough tokens")]),
    ("هل المدفوعات بين العميل والمستقل تتم عبر المنصة؟", [("rules-and-safety", "المدفوعات"), ("finding-jobs", "الميزانيات وأنواع الدفع")]),
]

OFF_TOPIC = [
    "Write me a poem about the sea",
    "What's the weather in Cairo today?",
    "اكتب لي قصيدة عن البحر",
    "ما هي عاصمة فرنسا؟",
]

ANSWER_SET = [
    ("freelancer", "How many tokens does it cost to apply to a job with a $500 budget?"),
    ("freelancer", "How do I withdraw an application and do I get a refund?"),
    ("client", "How do I review applicants and hire one of them?"),
    ("client", "Can I edit a project after publishing it?"),
    ("freelancer", "Is my email address visible to clients?"),
    ("freelancer", "كم توكن أحصل عليه عند إنشاء حساب جديد؟"),
    ("freelancer", "كيف أحفظ وظيفة لأعود إليها لاحقاً؟"),
    ("client", "كيف أحدد المشروع كمكتمل؟"),
    ("client", "هل أحتاج إلى توكنز لنشر مشروع؟"),
    ("freelancer", "ماذا يعني ظهور كلمة typing في المحادثة؟"),
]


def is_hit(chunk: rag.RetrievedChunk, expected: list[tuple[str, str]]) -> bool:
    return any(chunk.slug == slug and heading.lower() in chunk.content.lower() for slug, heading in expected)


async def evaluate_retrieval() -> tuple[list[dict], float]:
    rows = []
    async with SessionLocal() as db:
        for question, expected in RETRIEVAL_SET:
            language = rag.detect_language(question)
            chunks = await rag.retrieve(db, question, language)
            rank = next((i + 1 for i, c in enumerate(chunks[:5]) if is_hit(c, expected)), None)
            top = chunks[0] if chunks else None
            rows.append({
                "question": question, "language": language, "rank": rank,
                "top": f"{top.slug} › {top.section_title}" if top else "—",
                "score": top.similarity if top else 0.0,
            })
    hits = sum(1 for r in rows if r["rank"])
    return rows, hits / len(rows)


async def evaluate_off_topic() -> list[dict]:
    rows = []
    async with SessionLocal() as db:
        for question in OFF_TOPIC:
            language = rag.detect_language(question)
            chunks = await rag.retrieve(db, question, language)
            best = chunks[0].similarity if chunks else 0.0
            rows.append({"question": question, "language": language, "best": best,
                         "refused": best < settings.rag_min_similarity})
    return rows


async def answer(role: str, question: str) -> dict:
    started = time.perf_counter()
    language = rag.detect_language(question)
    async with SessionLocal() as db:
        chunks = await rag.retrieve(db, question, language)
    relevant = [c for c in chunks if c.similarity >= settings.rag_min_similarity]
    if not relevant:
        return {"question": question, "language": language, "first": None, "total": time.perf_counter() - started,
                "answer": rag.REFUSAL_REPLY[language], "sources": []}
    first = None
    parts = []
    async for piece in llm.chat_stream(rag.build_messages(question, language, role, relevant, [])):
        if first is None:
            first = time.perf_counter() - started
        parts.append(piece)
    return {"question": question, "language": language, "first": first, "total": time.perf_counter() - started,
            "answer": "".join(parts).strip(),
            "sources": [f"{s['slug']} › {s['section']}" for s in rag.sources_from(relevant)]}


def write_report(retrieval, hit_rate, off_topic, cold, answers) -> Path:
    lines = [
        "# Assistant evaluation report (step 7)",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC · LLM `{settings.llm_model}` · embeddings "
        f"`{settings.embed_model}` · relevance threshold {settings.rag_min_similarity} · top-k {settings.rag_top_k}",
        "",
        "## 1. Retrieval: right section in the top 5",
        "",
        f"**Hit rate: {hit_rate:.0%}** ({sum(1 for r in retrieval if r['rank'])}/{len(retrieval)}). Target: at least 90%.",
        "",
        "| # | Lang | Question | Rank of right section | Top result | Top score |",
        "|---|------|----------|----------------------|------------|-----------|",
    ]
    for i, r in enumerate(retrieval, 1):
        rank = str(r["rank"]) if r["rank"] else "**miss**"
        lines.append(f"| {i} | {r['language']} | {r['question']} | {rank} | {r['top']} | {r['score']:.3f} |")
    lines += [
        "",
        "## 2. Off-topic questions",
        "",
        f"Refused when the best match is below {settings.rag_min_similarity}. The refusal is sent in the question's language.",
        "",
        "| Lang | Question | Best score | Refused |",
        "|------|----------|------------|---------|",
    ]
    for r in off_topic:
        lines.append(f"| {r['language']} | {r['question']} | {r['best']:.3f} | {'yes' if r['refused'] else '**no**'} |")

    firsts = [a["first"] for a in answers if a["first"] is not None]
    lines += [
        "",
        "## 3. Time to first token (warm model)",
        "",
        f"Cold start (model loading into GPU memory, first request only): {cold:.2f}s.",
        "",
    ]
    if firsts:
        lines.append(f"Warm: median {statistics.median(firsts):.2f}s, max {max(firsts):.2f}s over {len(firsts)} answers. "
                     "Target: under 3 seconds.")
    lines += [
        "",
        "| Lang | Question | First token | Full answer |",
        "|------|----------|-------------|-------------|",
    ]
    for a in answers:
        first = f"{a['first']:.2f}s" if a["first"] is not None else "refused"
        lines.append(f"| {a['language']} | {a['question']} | {first} | {a['total']:.2f}s |")
    lines += ["", "## 4. Answers for manual review", ""]
    for a in answers:
        lines += [f"### {a['question']}", "", f"Sources: {', '.join(a['sources']) or 'none'}", ""]
        lines += [f"> {line}" if line else ">" for line in a["answer"].splitlines()]
        lines.append("")
    path = Path(__file__).with_name("rag_eval_report.md")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


async def main() -> None:
    retrieval, hit_rate = await evaluate_retrieval()
    print(f"retrieval hit rate: {hit_rate:.0%}")
    for r in retrieval:
        if not r["rank"]:
            print(f"  MISS [{r['language']}] {r['question']} -> {r['top']} ({r['score']:.3f})")
    off_topic = await evaluate_off_topic()
    for r in off_topic:
        print(f"off-topic [{r['language']}] {r['question']}: best={r['best']:.3f} refused={r['refused']}")

    warmup = await answer("freelancer", "What are tokens?")
    cold = warmup["first"] or warmup["total"]
    print(f"cold first token: {cold:.2f}s")
    answers = []
    for role, question in ANSWER_SET:
        result = await answer(role, question)
        print(f"[{result['language']}] first={result['first']} total={result['total']:.2f}s  {question}")
        answers.append(result)
    print("report:", write_report(retrieval, hit_rate, off_topic, cold, answers))


if __name__ == "__main__":
    asyncio.run(main())
