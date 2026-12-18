import { useEffect, useState } from 'react';
import { api } from './api';

const NOT_LOADED = { welcomeBonus: null, applicationCost: null, assistantCost: null, categories: [], supportEmail: '' };
let cached = null;
let pending = null;

function loadRules() {
  pending ??= api.get('/rules')
    .then((rules) => {
      cached = rules;
      return rules;
    })
    .finally(() => {
      pending = null;
    });
  return pending;
}

/** Token prices, job categories and the support address, as set on the server. */
export function usePlatformRules() {
  const [rules, setRules] = useState(cached || NOT_LOADED);

  useEffect(() => {
    if (cached) return undefined;
    let active = true;
    loadRules().then((loaded) => {
      if (active) setRules(loaded);
    }).catch(() => {
      // The pages still work; only the numbers are missing.
    });
    return () => { active = false; };
  }, []);

  return rules;
}
