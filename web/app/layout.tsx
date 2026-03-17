import { Space_Grotesk } from 'next/font/google';
import './globals.css';
import type { Metadata } from 'next';
import { AuthProvider } from '../lib/auth';

const font = Space_Grotesk({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'SMART EDU JOURNAL',
  description: 'Русскоязычная образовательная платформа для Moodle, web, mobile и Telegram',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body className={font.className}>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
