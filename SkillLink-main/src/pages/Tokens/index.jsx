import { useEffect, useState } from 'react';
import {
  Coins, ArrowDownLeft, ArrowUpRight, Gift,
  Clock, Wallet, History, ShoppingCart
} from 'lucide-react';
import { useStore } from '../../context/StoreContext';
import { api } from '../../services/api';
import { usePlatformRules } from '../../services/rules';
import './index.css';

export default function Tokens() {
  const { user, tokenTransactions = [], purchaseTokens } = useStore();
  const rules = usePlatformRules();
  const [toast, setToast] = useState('');
  const [packages, setPackages] = useState([]);
  const [totals, setTotals] = useState({ totalSpent: 0, totalReceived: 0 });
  const [buying, setBuying] = useState('');

  const balance = user?.tokens ?? 0;
  const transactions = tokenTransactions;

  useEffect(() => {
    api.get('/tokens/packages').then(setPackages).catch(() => setPackages([]));
  }, []);

  // Totals come from the server so they include history beyond the loaded page.
  useEffect(() => {
    api.get('/tokens/balance').then(setTotals).catch(() => {});
  }, [tokenTransactions]);

  const earned = totals.totalReceived;
  const spent = totals.totalSpent;

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => setToast(''), 2800);
  };

  const handleBuy = async (pkg) => {
    setBuying(pkg.id);
    const result = await purchaseTokens(pkg.id);
    setBuying('');
    showToast(result.message);
  };

  const getTransactionIcon = (item) => {
    const amount = Number(item.amount) || 0;
    if (amount > 0) return <ArrowDownLeft size={19} />;
    return <ArrowUpRight size={19} />;
  };

  const getTransactionTitle = (item) => item.description ||
    (Number(item.amount) > 0 ? 'Tokens received' : 'Tokens spent');

  const getTransactionDate = (item) => {
    const date = new Date(item.createdAt);
    if (Number.isNaN(date.getTime())) return 'Date not available';
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };
  return (
    <div className="tokens-page">
      <div className="tokens-heading">
        <div>
          <span className="tokens-eyebrow">YOUR DIGITAL WALLET</span>
          <h1>Token Store</h1>
          <p>Manage your tokens and keep track of your activity.</p>
        </div>
        <div className="tokens-heading-icon"><Wallet size={25} /></div>
      </div>

      <section className="tokens-balance-card">
        <div className="tokens-balance-content">
          <span>AVAILABLE BALANCE</span>
          <div className="tokens-balance-number">
            <Coins size={32} />
            <strong>{balance.toLocaleString()}</strong>
          </div>
          <p>{user?.role === 'client' ? 'Use your tokens for the AI Assistant.' : 'Use your tokens to apply to jobs and for the AI Assistant.'}</p>
          <small>Demo store: no real money is charged and no card details are needed.</small>
        </div>
        <div className="tokens-balance-decoration">
          <div className="tokens-coin-large"><Coins size={76} /></div>
          <div className="tokens-coin-small"><Coins size={34} /></div>
        </div>
      </section>

      <section className="tokens-packages">
        {packages.map((pkg) => (
          <article className="tokens-package" key={pkg.id}>
            <span className="tokens-package-name">{pkg.name}</span>
            <strong><Coins size={20} /> {pkg.tokens} tokens</strong>
            <span className="tokens-package-price">${pkg.priceUsd}</span>
            <button onClick={() => handleBuy(pkg)} disabled={Boolean(buying)}>
              <ShoppingCart size={16} /> {buying === pkg.id ? 'Adding…' : 'Buy (demo)'}
            </button>
          </article>
        ))}
      </section>

      <section className="tokens-stats-grid">
        <article className="tokens-stat-card">
          <div className="tokens-stat-icon earned"><ArrowDownLeft size={20} /></div>
          <div>
            <span>Total Received</span>
            <strong>+{earned.toLocaleString()}</strong>
            <small>Tokens received</small>
          </div>
        </article>

        <article className="tokens-stat-card">
          <div className="tokens-stat-icon spent"><ArrowUpRight size={20} /></div>
          <div>
            <span>Total Spent</span>
            <strong>-{spent.toLocaleString()}</strong>
            <small>Tokens used</small>
          </div>
        </article>

        <article className="tokens-stat-card">
          <div className="tokens-stat-icon current"><Coins size={20} /></div>
          <div>
            <span>Current Balance</span>
            <strong>{balance.toLocaleString()}</strong>
            <small>Available tokens</small>
          </div>
        </article>
      </section>

      <section className="tokens-history-section">
        <div className="tokens-history-heading">
          <div>
            <h2><History size={20} /> Transaction History</h2>
            <p>All your token activity in one place.</p>
          </div>
          <span>{transactions.length} transactions</span>
        </div>

        {transactions.length > 0 ? (
          <div className="tokens-transactions">
            {transactions.map((item) => {
              const amount = Number(item.amount) || 0;
              const positive = amount > 0;

              return (
                <article
                  className="tokens-transaction"
                  key={item.id}
                >
                  <div className={`tokens-transaction-icon ${positive ? 'positive' : 'negative'}`}>
                    {getTransactionIcon(item)}
                  </div>

                  <div className="tokens-transaction-info">
                    <strong>{getTransactionTitle(item)}</strong>
                    <span><Clock size={13} /> {getTransactionDate(item)}</span>
                  </div>

                  <div className={`tokens-transaction-amount ${positive ? 'positive' : 'negative'}`}>
                    {positive ? '+' : ''}{amount.toLocaleString()} Tokens
                  </div>
                </article>
              );
            })}
          </div>
        ) : (
          <div className="tokens-empty">
            <div><History size={30} /></div>
            <h3>No transactions yet</h3>
            <p>Your token transactions will appear here.</p>
          </div>
        )}
      </section>

      <section className="tokens-info-card">
        <div className="tokens-info-icon"><Gift size={22} /></div>
        <div>
          <h3>How do tokens work?</h3>
          <p>
            {user?.role === 'client'
              ? `Posting projects is free. Each answer from the AI Assistant costs ${rules.assistantCost ?? '…'} tokens.`
              : `Every job application costs ${rules.applicationCost ?? '…'} tokens, and each answer from the AI Assistant costs ${rules.assistantCost ?? '…'} tokens.`}
            {' '}Greetings and questions the assistant cannot answer are free.
          </p>
        </div>
      </section>

      {toast && <div className="tokens-toast">{toast}</div>}
    </div>
  );
}
