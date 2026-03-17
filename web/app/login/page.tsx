'use client';

import { FormEvent, useState } from 'react';

import { useAuth } from '../../lib/auth';

const workspaceCards = [
  {
    role: 'student' as const,
    eyebrow: 'Рекомендуется',
    title: 'Пространство студента',
    description: 'Курсы, домашние задания, посещаемость, уведомления и Telegram-привязка.',
    accent: 'from-orange-400/25 via-orange-200/10 to-transparent',
  },
  {
    role: 'teacher' as const,
    eyebrow: 'Синхронизация включена',
    title: 'Преподаватель / Админ',
    description: 'Синхронизация курсов, контроль посещаемости, публикация и проверка заданий.',
    accent: 'from-teal-300/25 via-teal-100/10 to-transparent',
  },
];

export default function LoginPage() {
  const { login, ready } = useAuth();
  const [role, setRole] = useState<'teacher' | 'student'>('student');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);

    try {
      await login({ identifier, password, role });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось выполнить вход');
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden px-4 py-10">
      <div className="grid w-full max-w-7xl gap-6 lg:grid-cols-[1.15fr_0.85fr]">
        <section className="glass-strong grid-lines relative overflow-hidden px-8 py-10 lg:px-10">
          <div className="flex flex-wrap gap-2 text-xs uppercase tracking-[0.24em] text-slate-300/72">
            <span className="rounded-full border border-white/10 bg-white/6 px-3 py-1">SMART EDU JOURNAL</span>
            <span className="rounded-full border border-white/10 bg-white/6 px-3 py-1">Сначала Moodle</span>
            <span className="rounded-full border border-white/10 bg-white/6 px-3 py-1">Веб + мобильное + бот</span>
          </div>

          <h1 className="mt-8 max-w-3xl text-4xl font-semibold leading-tight text-white md:text-6xl">
            Единая учебная среда для Moodle, посещаемости, домашних заданий и Telegram.
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-7 text-slate-200/78 md:text-lg">
            Сначала выберите нужный режим входа. Студенческий режим безопасен по умолчанию и не запускает teacher-sync.
            Режим преподавателя включается только явно и предназначен для владельцев курсов и администраторов.
          </p>

          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {[
              ['Безопасные роли', 'Студент и преподаватель разделены ещё до выдачи токена.'],
              ['Живой парсинг Moodle', 'Курсы, задания, посещаемость и уведомления подтягиваются прямо из Moodle.'],
              ['Telegram готов', 'Код привязки генерируется в профиле без второго аккаунта.'],
            ].map(([title, subtitle], index) => (
              <article
                key={title}
                className="glass animate-rise relative overflow-hidden p-5"
                style={{ animationDelay: `${index * 70}ms` }}
              >
                <div className="absolute inset-x-5 top-0 h-px bg-gradient-to-r from-transparent via-white/20 to-transparent" />
                <p className="text-sm font-semibold text-white">{title}</p>
                <p className="mt-3 text-sm leading-6 text-slate-300/78">{subtitle}</p>
              </article>
            ))}
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-[1.1fr_0.9fr]">
            <div className="glass animate-rise p-5" style={{ animationDelay: '240ms' }}>
              <p className="text-xs uppercase tracking-[0.22em] text-slate-400">Сценарий студента</p>
              <p className="mt-3 text-2xl font-semibold text-white">Вход, bootstrap, учёба.</p>
              <ol className="mt-4 space-y-3 text-sm leading-6 text-slate-300/82">
                <li>1. Войдите как студент под логином и паролем Moodle.</li>
                <li>2. Приложение прогреет ваш снимок данных одним запросом.</li>
                <li>3. При необходимости позже привяжите Telegram через код.</li>
              </ol>
            </div>
            <div className="glass animate-rise p-5" style={{ animationDelay: '300ms' }}>
              <p className="text-xs uppercase tracking-[0.22em] text-slate-400">Сценарий преподавателя</p>
              <p className="mt-3 text-2xl font-semibold text-white">Явно и изолированно.</p>
              <p className="mt-4 text-sm leading-6 text-slate-300/82">
                Синхронизация преподавателя запускается только после выбора этого режима. Студенческий вход больше не
                наследует старую роль преподавателя.
              </p>
            </div>
          </div>
        </section>

        <section className="glass-strong relative overflow-hidden px-7 py-8 md:px-8">
          <div className="absolute inset-x-8 top-0 h-px bg-gradient-to-r from-transparent via-white/20 to-transparent" />
          <p className="text-xs uppercase tracking-[0.24em] text-slate-400">Вход через Moodle</p>
          <h2 className="mt-3 text-3xl font-semibold text-white">Сначала режим, потом вход.</h2>
          <p className="mt-3 max-w-lg text-sm leading-6 text-slate-300/78">
            Выбранный режим определяет роль, которая будет выдана после входа. По умолчанию рекомендуется режим
            студента, если вы специально не открываете контур преподавателя или администратора.
          </p>

          <div className="mt-7 space-y-3">
            {workspaceCards.map((item) => {
              const selected = role === item.role;
              return (
                <button
                  key={item.role}
                  type="button"
                  onClick={() => setRole(item.role)}
                  className={`relative w-full overflow-hidden rounded-[28px] border p-5 text-left transition ${
                    selected
                      ? 'border-white/18 bg-white/9 shadow-[0_20px_40px_rgba(255,122,89,0.12)]'
                      : 'border-white/8 bg-white/4 hover:border-white/14 hover:bg-white/6'
                  }`}
                >
                  <div className={`absolute inset-0 bg-gradient-to-br ${item.accent}`} />
                  <div className="relative flex items-start justify-between gap-3">
                    <div>
                      <p className="text-[11px] uppercase tracking-[0.24em] text-slate-400">{item.eyebrow}</p>
                      <p className="mt-2 text-lg font-semibold text-white">{item.title}</p>
                      <p className="mt-2 max-w-sm text-sm leading-6 text-slate-300/80">{item.description}</p>
                    </div>
                    <div
                      className={`mt-1 flex h-8 w-8 items-center justify-center rounded-full border text-sm ${
                        selected ? 'border-white/20 bg-white/12 text-white' : 'border-white/8 text-slate-500'
                      }`}
                    >
                      {selected ? 'OK' : '...'}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          <form className="mt-7 space-y-4" onSubmit={handleSubmit}>
            <label className="block">
              <span className="mb-2 block text-sm text-slate-300">Логин Moodle</span>
              <input
                value={identifier}
                onChange={(event) => setIdentifier(event.target.value)}
                className="w-full rounded-2xl border border-white/10 bg-slate-950/45 px-4 py-3 text-white outline-none transition placeholder:text-slate-500 focus:border-teal-200/40"
                placeholder="248821"
              />
            </label>

            <label className="block">
              <span className="mb-2 block text-sm text-slate-300">Пароль</span>
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-2xl border border-white/10 bg-slate-950/45 px-4 py-3 text-white outline-none transition placeholder:text-slate-500 focus:border-teal-200/40"
                placeholder="Введите пароль Moodle"
              />
            </label>

            {error ? (
              <p className="rounded-2xl border border-rose-300/25 bg-rose-300/10 px-4 py-3 text-sm leading-6 text-rose-100">
                {error}
              </p>
            ) : null}

            <div className="rounded-2xl border border-white/8 bg-slate-950/38 px-4 py-3 text-sm leading-6 text-slate-300/80">
              <p className="font-medium text-white">{role === 'student' ? 'Выбран режим студента' : 'Выбран режим преподавателя'}</p>
              <p className="mt-1">
                {role === 'student'
                  ? 'Безопасный режим для студентов и ассистентов. Во время входа teacher-sync не запускается.'
                  : 'Режим преподавателя открывает синхронизацию курсов и инструменты управления после авторизации.'}
              </p>
            </div>

            <button
              type="submit"
              disabled={!ready || pending}
              className="glow w-full rounded-2xl border border-white/15 bg-gradient-to-r from-orange-400/28 via-orange-300/18 to-teal-200/20 px-4 py-3 font-medium text-white transition hover:from-orange-400/36 hover:to-teal-200/28 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {pending ? 'Открываем пространство...' : role === 'student' ? 'Войти как студент' : 'Войти как преподаватель'}
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}
