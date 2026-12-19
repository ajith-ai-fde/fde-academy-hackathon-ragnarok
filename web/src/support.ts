import {ClipboardDocumentListIcon, ShieldCheckIcon, WrenchScrewdriverIcon, WalletIcon} from '@heroicons/react/24/outline';

export const topics = [
  {
    title: 'Reporting a claim', short: 'Claims', icon: ClipboardDocumentListIcon, tone: 'green',
    description: 'Know when to report an accident and what documents you’ll need.',
    questions: [
      'How do I report an accident?',
      'Which documents do I need for a claim?',
      'How soon must I report a loss?',
      'I lost my RC. What can I use instead?',
    ],
  },
  {
    title: 'Policy coverage', short: 'Coverage', icon: ShieldCheckIcon, tone: 'blue',
    description: 'Understand your cover, add-ons and what’s excluded.',
    questions: [
      'Does Nil Depreciation cover tyres?',
      'Does a claim affect my No Claim Bonus?',
      'How much can I claim for consumables?',
      'Does Nil Depreciation apply to a third claim?',
    ],
  },
  {
    title: 'Garages & repairs', short: 'Repairs', icon: WrenchScrewdriverIcon, tone: 'orange',
    description: 'Get help with cashless repairs, towing and garage visits.',
    questions: [
      'Which garages offer cashless repairs?',
      'What’s the towing limit outside a metro city?',
      'Do night-time accidents need a physical survey?',
      'What is the tier 2 labour rate for wheel alignment?',
    ],
  },
  {
    title: 'Payments & payouts', short: 'Payments', icon: WalletIcon, tone: 'purple',
    description: 'Learn about settlement times, deductions and reimbursements.',
    questions: [
      'How long does settlement take?',
      'How much is the compulsory deductible?',
      'Does Nil Depreciation waive the deductible?',
      'How long does LaneSure have to resolve a complaint?',
    ],
  },
];

export const starters: Record<string, string[]> = {
  public: [topics[0].questions[0], topics[0].questions[1], topics[2].questions[0], topics[3].questions[0]],
  customer: ['What is the status of my claim?', 'How much will LaneSure pay on my claim?',
    topics[0].questions[1], topics[3].questions[0]],
  claims_executive: ['How many claims are waiting for a manager?', 'Who approves a constructive total loss?',
    'How many losses were reported each day in Pune in the last 7 days?', 'What is the executive approval limit?'],
  claims_manager: ['How many claims are referred right now?', 'How many claims have been settled in Pune?',
    'How many losses were reported each day in Pune in the last 7 days?', 'Who approves a constructive total loss?'],
};

export const steps = [
  ['Report the incident', 'Use the LaneSure app, helpline or claims email. Keep your policy number and the date of the incident handy.'],
  ['Gather your documents', 'Prepare your claim form, driving licence, registration certificate and repair invoice. A police report is needed for theft or third-party injury.'],
  ['Arrange the repair', 'Choose a network garage for cashless repairs. For other garages, keep your invoices for reimbursement.'],
];

export const faqs = [
  ['How soon should I report an accident?', 'Report it as soon as possible. The usual deadline is 48 hours for policies starting on or after 1 October 2026 and 7 days for earlier policies. If you’re late, explain the delay to the claims team for review.'],
  ['Can I get cashless repairs at any garage?', 'Cashless repairs are available at LaneSure network garages. At other garages, you pay for the repairs and claim reimbursement for eligible costs.'],
  ['What if I’ve lost my registration certificate?', 'You can use the digital certificate in DigiLocker or a certified copy from the registering authority. An ordinary photocopy isn’t sufficient.'],
  ['How long will my claim take to settle?', 'LaneSure aims to settle within 7 days of receiving the last required document. While the claim is open, you should receive an update at least every 48 hours.'],
];
