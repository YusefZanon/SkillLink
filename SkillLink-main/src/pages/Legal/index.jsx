import { Link } from 'react-router-dom';
import { usePlatformRules } from '../../services/rules';
import './index.css';

const PAGES = {
  terms: {
    title: 'Terms of Service',
    sections: [
      ['What SkillLink is', 'SkillLink is a student graduation project that connects clients with freelancers. It is provided as it is, for demonstration and learning.'],
      ['Your account', 'Use your real name and honest information. Keep your password private. You are responsible for what happens under your account.'],
      ['Projects and applications', 'Post only real projects and apply only to work you can do. The SkillLink team checks new projects and can refuse them. Each application costs tokens, and tokens are not refunded when an application is rejected or cancelled because the client chose someone else.'],
      ['Tokens', 'Tokens have no value in money and cannot be exchanged or paid out. Purchases in the Token Store are a demonstration: no real payment is made.'],
      ['Payments between users', 'SkillLink does not process payments between clients and freelancers. Agree on payment directly with the other person.'],
      ['Behaviour', 'Harassment, spam, fraud and illegal content are not allowed. Accounts that break these rules can be suspended.'],
    ],
  },
  privacy: {
    title: 'Privacy Policy',
    sections: [
      ['What is stored', 'Your name, email address, an encrypted form of your password, your profile, and what you do on SkillLink: projects, applications, messages, token history and questions to the AI Assistant.'],
      ['Who can see it', 'Other users see your public profile, but never your email address. Messages are visible to the two people in the conversation. Administrators can see account details, project texts and platform statistics.'],
      ['The AI Assistant', 'The assistant runs on the SkillLink server. Your questions are not sent to another company. You can delete your chats on the AI Assistant page.'],
      ['Cookies and browser storage', 'One cookie keeps you logged in. Your browser also remembers your display and notification choices. There is no advertising or tracking.'],
      ['Deleting your data', 'To have your account and its data deleted, contact support.'],
    ],
  },
};

export default function Legal({ page }) {
  const { supportEmail } = usePlatformRules();
  const { title, sections } = PAGES[page];
  return (
    <main className="legal-page">
      <Link to="/" className="legal-back">← Back to SkillLink</Link>
      <h1>{title}</h1>
      {sections.map(([heading, text]) => (
        <section key={heading}>
          <h2>{heading}</h2>
          <p>{text}</p>
        </section>
      ))}
      {supportEmail && <p className="legal-contact">Questions? Contact {supportEmail}.</p>}
    </main>
  );
}
