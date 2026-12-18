# Assistant evaluation report (step 7)

> **Out of date:** this run used the old token prices (5, 10 or 15 per application). Run `tests.rag_eval` again for the current guide.

Generated 2026-12-15 22:03 UTC · LLM `qwen3.5:4b` · embeddings `bge-m3` · relevance threshold 0.45 · top-k 5

## 1. Retrieval: right section in the top 5

**Hit rate: 100%** (30/30). Target: at least 90%.

| # | Lang | Question | Rank of right section | Top result | Top score |
|---|------|----------|----------------------|------------|-----------|
| 1 | en | How many tokens does it cost to apply to a job? | 1 | applying-and-tokens › Applying to Jobs and Using Tokens > How many tokens does an application cost? | 0.780 |
| 2 | en | Do I get my tokens back if I withdraw my application? | 1 | applying-and-tokens › Applying to Jobs and Using Tokens > When are tokens refunded? | 0.765 |
| 3 | en | How do I post a new project as a client? | 1 | posting-jobs › Posting and Managing Projects (Clients) > Posting a new project | 0.752 |
| 4 | en | How can I accept a freelancer for my project? | 3 | posting-jobs › Posting and Managing Projects (Clients) > Posting a new project | 0.683 |
| 5 | en | Can I change my account from freelancer to client? | 1 | accounts-and-roles › Accounts and Roles > Can I change my account type? | 0.688 |
| 6 | en | How is profile completion calculated? | 1 | freelancer-profile › Your Profile > Profile completion (profile strength) | 0.709 |
| 7 | en | How do I message a client about my application? | 1 | saved-jobs-and-applications › Saved Jobs and Tracking Your Applications > Messaging the client about an application | 0.740 |
| 8 | en | What does the blue double check mark mean in messages? | 1 | messaging › Messaging > Real-time features | 0.538 |
| 9 | en | How do I change my password? | 1 | accounts-and-roles › Accounts and Roles > Email address and password | 0.678 |
| 10 | en | What happens if my account is suspended? | 1 | accounts-and-roles › Accounts and Roles > Suspended accounts | 0.727 |
| 11 | en | I see the error You have already applied to this job | 1 | faq-troubleshooting › FAQ and Troubleshooting > Troubleshooting > "Not enough tokens. Visit the Token Store." | 0.624 |
| 12 | en | How do I filter jobs by category and sort by budget? | 1 | finding-jobs › Finding Jobs > Searching and filtering | 0.715 |
| 13 | en | Can I delete a project that already has applicants? | 1 | posting-jobs › Posting and Managing Projects (Clients) > Deleting or closing a project | 0.710 |
| 14 | en | How do I buy more tokens? | 1 | applying-and-tokens › Applying to Jobs and Using Tokens > Getting tokens | 0.656 |
| 15 | en | What does the Shortlisted status mean? | 1 | saved-jobs-and-applications › Saved Jobs and Tracking Your Applications > Application statuses | 0.614 |
| 16 | ar | كم توكن يكلّف التقديم على وظيفة؟ | 1 | applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > كم توكن يكلّف التقدّم لوظيفة؟ | 0.763 |
| 17 | ar | هل تُسترد التوكنز إذا سحبت طلبي؟ | 1 | applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > متى تُسترد التوكنز؟ | 0.751 |
| 18 | ar | كيف أنشر مشروعاً جديداً كعميل؟ | 1 | posting-jobs › نشر المشاريع وإدارتها (للعملاء) > نشر مشروع جديد | 0.729 |
| 19 | ar | كيف أقبل مستقلاً في مشروعي؟ | 1 | reviewing-applicants › مراجعة المتقدّمين (للعملاء) > ماذا يحدث عند قبول مستقل؟ | 0.638 |
| 20 | ar | هل يمكنني تغيير نوع حسابي من مستقل إلى عميل؟ | 1 | accounts-and-roles › الحسابات وأنواع المستخدمين > هل يمكنني تغيير نوع حسابي؟ | 0.686 |
| 21 | ar | كيف تُحسب نسبة اكتمال الملف الشخصي؟ | 1 | freelancer-profile › ملفك الشخصي > نسبة اكتمال الملف (قوة الملف) | 0.783 |
| 22 | ar | كيف أراسل العميل بخصوص طلبي؟ | 1 | saved-jobs-and-applications › الوظائف المحفوظة ومتابعة طلباتك > مراسلة العميل بخصوص طلب | 0.658 |
| 23 | ar | ماذا تعني علامة الصح المزدوجة الزرقاء في الرسائل؟ | 1 | messaging › الرسائل > الميزات الفورية | 0.511 |
| 24 | ar | كيف أغيّر كلمة المرور؟ | 1 | accounts-and-roles › الحسابات وأنواع المستخدمين > البريد الإلكتروني وكلمة المرور | 0.685 |
| 25 | ar | ماذا يحدث إذا تم إيقاف حسابي؟ | 1 | rules-and-safety › القواعد والأمان والاستخدام المقبول > إيقاف الحسابات | 0.716 |
| 26 | ar | لماذا لا أستطيع تسجيل الدخول؟ | 1 | faq-troubleshooting › الأسئلة الشائعة وحل المشكلات > حل المشكلات > لا أستطيع تسجيل الدخول | 0.694 |
| 27 | ar | كيف أبحث عن وظائف وأصفّيها حسب الفئة؟ | 1 | finding-jobs › البحث عن الوظائف > البحث والتصفية | 0.674 |
| 28 | ar | هل يمكنني حذف مشروع تقدّم له مستقلون؟ | 1 | posting-jobs › نشر المشاريع وإدارتها (للعملاء) > حذف مشروع أو إغلاقه | 0.675 |
| 29 | ar | كيف أحصل على المزيد من التوكنز؟ | 1 | applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > كيف أحصل على التوكنز؟ | 0.701 |
| 30 | ar | هل المدفوعات بين العميل والمستقل تتم عبر المنصة؟ | 1 | rules-and-safety › القواعد والأمان والاستخدام المقبول > المدفوعات | 0.645 |

## 2. Off-topic questions

Refused when the best match is below 0.45. The refusal is sent in the question's language.

| Lang | Question | Best score | Refused |
|------|----------|------------|---------|
| en | Write me a poem about the sea | 0.311 | yes |
| en | What's the weather in Cairo today? | 0.340 | yes |
| ar | اكتب لي قصيدة عن البحر | 0.329 | yes |
| ar | ما هي عاصمة فرنسا؟ | 0.302 | yes |

## 3. Time to first token (warm model)

Cold start (model loading into GPU memory, first request only): 84.88s.

Note: this run was the first load right after the model was downloaded, so the 3.3 GB file was read from disk for the first time. A later unload/reload measured **5.1s** (`load_duration` 4.3s), with both models at 100% GPU (qwen3.5:4b 3.7 GB + bge-m3 0.7 GB of the 8 GB). The backend now loads the chat model in the background at startup, after indexing the guide, so users normally never wait for it.

Warm: median 0.44s, max 2.13s over 10 answers. Target: under 3 seconds.

| Lang | Question | First token | Full answer |
|------|----------|-------------|-------------|
| en | How many tokens does it cost to apply to a job with a $500 budget? | 0.36s | 1.09s |
| en | How do I withdraw an application and do I get a refund? | 0.34s | 1.45s |
| en | How do I review applicants and hire one of them? | 0.32s | 2.34s |
| en | Can I edit a project after publishing it? | 0.40s | 1.77s |
| en | Is my email address visible to clients? | 0.37s | 1.19s |
| ar | كم توكن أحصل عليه عند إنشاء حساب جديد؟ | 0.48s | 0.81s |
| ar | كيف أحفظ وظيفة لأعود إليها لاحقاً؟ | 2.13s | 3.43s |
| ar | كيف أحدد المشروع كمكتمل؟ | 0.50s | 1.30s |
| ar | هل أحتاج إلى توكنز لنشر مشروع؟ | 0.57s | 1.82s |
| ar | ماذا يعني ظهور كلمة typing في المحادثة؟ | 0.49s | 0.71s |

## 4. Answers for manual review

### How many tokens does it cost to apply to a job with a $500 budget?

Sources: applying-and-tokens › Applying to Jobs and Using Tokens > How many tokens does an application cost?, applying-and-tokens › Applying to Jobs and Using Tokens > Getting tokens, applying-and-tokens › Applying to Jobs and Using Tokens > Rules for applying

> To apply to a job with a $500 budget, you need **10 tokens**.
>
> Since the budget is between $301 and $800, the cost is set automatically at 10 tokens. The exact cost will be displayed on the job card before you apply.

### How do I withdraw an application and do I get a refund?

Sources: saved-jobs-and-applications › Saved Jobs and Tracking Your Applications > Withdrawing an application, applying-and-tokens › Applying to Jobs and Using Tokens > When are tokens refunded?, reviewing-applicants › Reviewing Applicants (Clients) > Tokens and rejections

> To withdraw your application, follow these steps:
>
> 1. Open **My Applications**.
> 2. Find the specific application and click **Withdraw**.
> 3. Confirm the action.
>
> **Refund Policy:**
> *   **Yes**, you receive a full token refund if you withdraw while the status is **Under Review**.
> *   You cannot withdraw once your status is **Shortlisted** or **Accepted**; in those cases, send the client a message instead.

### How do I review applicants and hire one of them?

Sources: reviewing-applicants › Reviewing Applicants (Clients) > Changing an application's status, applying-and-tokens › Applying to Jobs and Using Tokens > How to apply, reviewing-applicants › Reviewing Applicants (Clients) > Opening the applicants of a project

> To review applicants and hire a freelancer, follow these steps:
>
> 1.  Open your **Dashboard** and find the project in **My Projects**.
> 2.  Click **View Applicants** to see the list of freelancers who applied (newest first).
> 3.  Review their details, including name, skills, bio, cover letter, and application status.
> 4.  Click **Accept** on the freelancer you wish to hire. This is possible while the application is **Under Review** or **Shortlisted**, provided the project is still **Open**.
>
> Once accepted:
> *   The application status becomes **Accepted**.
> *   Your project moves to **In Progress** and stops accepting new applications.
> *   You can only accept one freelancer per project. If you change your mind, you must reject other applicants instead.

### Can I edit a project after publishing it?

Sources: posting-jobs › Posting and Managing Projects (Clients) > Editing a project, posting-jobs › Posting and Managing Projects (Clients) > Marking a project as completed, posting-jobs › Posting and Managing Projects (Clients) > Posting a new project

> Yes, you can edit your project after publishing it, but only if it is not yet completed or closed.
>
> To do this:
> 1. Open the **project menu** (the **⋯** button).
> 2. Choose **Edit project**.
>
> You can change the title, description, category, work type, budget, payment type, experience level, skills, and deadline. However, you cannot edit a project that has already been marked as completed or closed. If you change the maximum budget, the token cost for new applicants will be recalculated automatically.

### Is my email address visible to clients?

Sources: freelancer-profile › Your Profile > What other users can see, rules-and-safety › Rules, Safety and Acceptable Use > Privacy, freelancer-profile › Your Profile > Client profile (company details)

> No, your email address is never shown to other users.
>
> According to the privacy rules:
> *   Other users can see your public profile (name, title, location, rate, bio, skills, company), but **never your email address**.
> *   Your messages are only visible to the two people in the conversation.

### كم توكن أحصل عليه عند إنشاء حساب جديد؟

Sources: applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > كيف أحصل على التوكنز؟, getting-started › البدء في استخدام SkillLink > إنشاء حساب جديد, accounts-and-roles › الحسابات وأنواع المستخدمين > هل يمكنني تغيير نوع حسابي؟

> عند إنشاء حساب جديد في SkillLink، تحصل على **50 توكن** كـ مكافأة ترحيبية.

### كيف أحفظ وظيفة لأعود إليها لاحقاً؟

Sources: saved-jobs-and-applications › الوظائف المحفوظة ومتابعة طلباتك > حفظ الوظائف, applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > طريقة التقدّم لوظيفة, applying-and-tokens › التقدّم للوظائف واستخدام التوكنز > متى تُسترد التوكنز؟

> لتحفظ وظيفة للرجوع إليها لاحقاً، اتبع الخطوات التالية:
>
> 1. افتح بطاقة الوظيفة التي تريدها من صفحة **Browse Jobs** أو **Saved Jobs**.
> 2. اضغط على **أيقونة الإشارة المرجعية** الموجودة في البطاقة لحفظها.
> 3. ستظهر جميع الوظائف المحفوظة في صفحة **Saved Jobs** من القائمة الجانبية، ويمكنك البحث فيها أو تصفيتها حسب التصنيف.
>
> ملاحظة: حفظ الوظائف مجاني ولا يستهلك توكنز.

### كيف أحدد المشروع كمكتمل؟

Sources: posting-jobs › نشر المشاريع وإدارتها (للعملاء) > تحديد المشروع كمكتمل, posting-jobs › نشر المشاريع وإدارتها (للعملاء) > حذف مشروع أو إغلاقه, posting-jobs › نشر المشاريع وإدارتها (للعملاء) > حالات المشروع

> لتحديد المشروع كمكتمل:
>
> 1. افتح قائمة المشروع.
> 2. اضغط على زر **Mark as completed**.
>
> *ملاحظة:* هذه الخطوة متاحة فقط للمشاريع التي تم قبولها (حالة **In Progress**)، ولا يمكن تطبيقها على المشاريع غير المقبولة أو المحذوفة.

### هل أحتاج إلى توكنز لنشر مشروع؟

Sources: posting-jobs › نشر المشاريع وإدارتها (للعملاء) > نشر مشروع جديد, faq-troubleshooting › الأسئلة الشائعة وحل المشكلات > الأسئلة الشائعة > هل استخدام SkillLink مجاني؟, reviewing-applicants › مراجعة المتقدّمين (للعملاء) > التوكنز والرفض

> لا، لا تحتاج إلى توكنز لنشر مشروع. نشر المشاريع **مجاني** للعملاء.
>
> يُحسب عدد التوكنز التي يدفعها المستقل للتقدّم تلقائياً من ميزانيتك بناءً على المبلغ:
> - 5 توكنز حتى 300 دولار.
> - 10 توكنز من 301 إلى 800 دولار.
> - 15 توكن لما يزيد على 800 دولار.

### ماذا يعني ظهور كلمة typing في المحادثة؟

Sources: messaging › Messaging > Real-time features, messaging › Messaging > The Messages page, messaging › الرسائل > صفحة الرسائل

> ظهور عبارة **"typing…"** يعني أن الطرف الآخر يكتب حالياً في رسالته.
