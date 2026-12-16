import BuyerOrderIntake from './buyer-order-intake.jsx';

export const metadata = {
  title: 'Submit an order request | Sakhi Sutra',
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

export default async function BuyerOrderIntakePage({ params }) {
  const { token } = await params;
  return <BuyerOrderIntake token={token} />;
}
