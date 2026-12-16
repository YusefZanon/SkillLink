/** Welcome text and suggested guide questions for each role. */

export function welcomeText(user) {
  const name = user?.fullName?.split(' ')[0] || '';
  return `Hi${name ? ` ${name}` : ''}! 👋 I'm the **SkillLink Assistant**. I answer questions about using SkillLink, based on the official user guide. Ask in English or Arabic.

مرحباً! أنا مساعد SkillLink. اسألني عن طريقة استخدام المنصة بالعربية أو الإنجليزية.`;
}

const QUICK_ACTIONS = {
  freelancer: [
    { title: 'How do tokens work?', prompt: 'How do tokens work and how many tokens does it cost to apply to a job?' },
    { title: 'Apply to a job', prompt: 'How do I apply to a job?' },
    { title: 'كيف أحسّن ملفي الشخصي؟', prompt: 'كيف أكمل ملفي الشخصي وأرفع نسبة اكتماله؟' },
    { title: 'Message a client', prompt: 'How can I send a message to a client?' },
  ],
  client: [
    { title: 'Post a project', prompt: 'How do I post a new project?' },
    { title: 'Review applicants', prompt: 'How do I review applicants and accept a freelancer?' },
    { title: 'كيف أراسل المستقل؟', prompt: 'كيف أرسل رسالة إلى مستقل قدّم على مشروعي؟' },
    { title: 'Complete a project', prompt: 'How do I mark a project as completed?' },
  ],
  admin: [
    { title: 'Token rules', prompt: 'How many tokens does it cost to apply to a job?' },
    { title: 'Platform rules', prompt: 'What are the platform rules and what can lead to suspension?' },
    { title: 'كيف تعمل الرسائل؟', prompt: 'كيف تعمل الرسائل بين العميل والمستقل؟' },
  ],
};

export function quickActionsFor(role) {
  return QUICK_ACTIONS[role] || QUICK_ACTIONS.freelancer;
}
