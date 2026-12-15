import WorkerVoiceApp from './worker-voice-app.jsx';

export const dynamic = 'force-dynamic';

export const metadata = {
  title: 'Sakhi Sutra Worker Voice',
  description: 'Talk with the Sakhi Sutra worker voice assistant.',
  manifest: '/worker.webmanifest',
  appleWebApp: { capable: true, title: 'Sakhi Voice', statusBarStyle: 'default' },
};

export default function WorkerPage() {
  return <WorkerVoiceApp privacyContact={process.env.SAKHI_PRIVACY_CONTACT || ''} />;
}
