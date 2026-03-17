'use client';

import { FormEvent, useEffect, useState } from 'react';

import { Shell } from '../../components/shell';
import { useAuth } from '../../lib/auth';
import { api } from '../../lib/api';
import type { AuthSessionInfo } from '../../lib/types';
import { describeUserAgent, summarizeUserAgent } from '../../lib/user_agent';

const API_URL_KEY = 'smartedu.web.apiBaseUrl.note';
const MOODLE_URL_KEY = 'smartedu.web.moodleUrl.note';
const DEFAULT_MOODLE_URL = 'https://moodle.kstu.ru';

const roleLabels: Record<string, string> = {
  student: 'Студент',
  teacher: 'Преподаватель',
  admin: 'Администратор',
};

export default function SettingsPage() {
  const { accessToken, logout, logoutAll, refreshUser, user } = useAuth();
  const [apiUrl, setApiUrl] = useState(api.baseUrl);
  const [moodleUrl, setMoodleUrl] = useState(DEFAULT_MOODLE_URL);
  const [message, setMessage] = useState<string | null>(null);
  const [sessions, setSessions] = useState<AuthSessionInfo[]>([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [sessionsError, setSessionsError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [busySessionId, setBusySessionId] = useState<number | null>(null);
  const [logoutAllBusy, setLogoutAllBusy] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    setApiUrl(window.localStorage.getItem(API_URL_KEY) || api.baseUrl);
    setMoodleUrl(window.localStorage.getItem(MOODLE_URL_KEY) || DEFAULT_MOODLE_URL);
  }, []);

  useEffect(() => {
    if (!accessToken) {
      setSessionsLoading(false);
      return;
    }

    setSessionsLoading(true);
    setSessionsError(null);
    api
      .getAuthSessions(accessToken)
      .then(setSessions)
      .catch((err) => setSessionsError(err instanceof Error ? err.message : 'Не удалось загрузить активные сессии'))
      .finally(() => setSessionsLoading(false));
  }, [accessToken]);

  function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(API_URL_KEY, apiUrl);
      window.localStorage.setItem(MOODLE_URL_KEY, moodleUrl);
    }
    setMessage('Заметки окружения сохранены в этом браузере.');
  }

  async function reloadSessions() {
    if (!accessToken) {
      return;
    }
    setSessionsLoading(true);
    setSessionsError(null);
    try {
      const rows = await api.getAuthSessions(accessToken);
      setSessions(rows);
    } catch (err) {
      setSessionsError(err instanceof Error ? err.message : 'Не удалось загрузить активные сессии');
    } finally {
      setSessionsLoading(false);
    }
  }

  async function handleRevokeSession(session: AuthSessionInfo) {
    if (!accessToken) {
      return;
    }
    setBusySessionId(session.id);
    setActionMessage(null);
    setSessionsError(null);
    try {
      await api.revokeAuthSession(accessToken, session.id);
      if (session.is_current) {
        await logout();
        return;
      }
      await reloadSessions();
      setActionMessage('Сессия отозвана.');
    } catch (err) {
      setSessionsError(err instanceof Error ? err.message : 'Не удалось отозвать сессию');
    } finally {
      setBusySessionId(null);
    }
  }

  async function handleLogoutAll() {
    setLogoutAllBusy(true);
    setActionMessage(null);
    setSessionsError(null);
    try {
      await logoutAll();
    } catch (err) {
      setSessionsError(err instanceof Error ? err.message : 'Не удалось завершить все сессии');
    } finally {
      setLogoutAllBusy(false);
    }
  }

  return (
    <Shell title="Настройки" description="Текущий контекст аккаунта, заметки по окружению и активные сессии авторизации.">
      <div className="grid gap-4 xl:grid-cols-[0.9fr_1.1fr]">
        <section className="glass soft-shadow p-5">
          <h3 className="text-lg font-semibold text-white">Сеанс</h3>
          <div className="mt-4 space-y-3 text-sm">
            <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
              <p className="text-indigo-200/60">Пользователь</p>
              <p className="mt-1 text-white">{user?.name ?? '-'}</p>
            </div>
            <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
              <p className="text-indigo-200/60">Эл. почта</p>
              <p className="mt-1 text-white">{user?.email ?? '-'}</p>
            </div>
            <div className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
              <p className="text-indigo-200/60">Роль</p>
              <p className="mt-1 text-white">{user?.role ? roleLabels[user.role] ?? user.role : '-'}</p>
            </div>
            <button
              type="button"
              onClick={() => void refreshUser()}
              className="rounded-2xl border border-cyan-300/35 bg-cyan-300/10 px-4 py-3 text-sm text-cyan-50 transition hover:bg-cyan-300/20"
            >
              Обновить данные сессии
            </button>
            <button
              type="button"
              onClick={() => void handleLogoutAll()}
              disabled={logoutAllBusy}
              className="rounded-2xl border border-rose-300/35 bg-rose-300/10 px-4 py-3 text-sm text-rose-100 transition hover:bg-rose-300/20 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {logoutAllBusy ? 'Закрываем сессии...' : 'Выйти на всех устройствах'}
            </button>
          </div>
        </section>

        <form className="glass soft-shadow space-y-4 p-5" onSubmit={saveSettings}>
          <h3 className="text-lg font-semibold text-white">Заметки окружения</h3>
          <p className="text-sm text-indigo-100/75">
            Рабочий API берётся из `NEXT_PUBLIC_API_BASE_URL` во время сборки. Эти значения сохраняются как локальные заметки в браузере.
          </p>
          <label className="block">
            <span className="mb-1 block text-sm text-indigo-200">API Base URL</span>
            <input
              value={apiUrl}
              onChange={(event) => setApiUrl(event.target.value)}
              className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/50 px-4 py-3 outline-none transition focus:border-cyan-300/50"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm text-indigo-200">Moodle URL</span>
            <input
              value={moodleUrl}
              onChange={(event) => setMoodleUrl(event.target.value)}
              className="w-full rounded-2xl border border-indigo-300/25 bg-slate-950/50 px-4 py-3 outline-none transition focus:border-cyan-300/50"
            />
          </label>
          {message ? <p className="rounded-xl border border-emerald-300/25 bg-emerald-300/10 px-4 py-3 text-sm text-emerald-100">{message}</p> : null}
          <button className="glow rounded-2xl border border-cyan-300/50 bg-cyan-300/10 px-4 py-3 text-sm font-medium text-cyan-50 transition hover:bg-cyan-300/20">
            Сохранить заметки
          </button>
        </form>
      </div>
      <section className="glass soft-shadow mt-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold text-white">Активные сессии</h3>
            <p className="mt-1 text-sm text-indigo-100/70">Refresh-сессии, сохранённые на сервере для этого аккаунта.</p>
          </div>
          <button
            type="button"
            onClick={() => void reloadSessions()}
            disabled={sessionsLoading || !accessToken}
            className="rounded-2xl border border-cyan-300/35 bg-cyan-300/10 px-4 py-3 text-sm text-cyan-50 transition hover:bg-cyan-300/20 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {sessionsLoading ? 'Обновляем...' : 'Перезагрузить список'}
          </button>
        </div>
        {actionMessage ? <p className="mt-4 rounded-xl border border-emerald-300/25 bg-emerald-300/10 px-4 py-3 text-sm text-emerald-100">{actionMessage}</p> : null}
        {sessionsError ? <p className="mt-4 rounded-xl border border-rose-300/25 bg-rose-300/10 px-4 py-3 text-sm text-rose-100">{sessionsError}</p> : null}
        {!sessionsLoading && !sessions.length ? (
          <p className="mt-4 rounded-2xl border border-indigo-300/15 bg-slate-950/30 px-4 py-4 text-sm text-indigo-100/75">Для этого аккаунта refresh-сессии не найдены.</p>
        ) : null}
        <div className="mt-4 space-y-3">
          {sessions.map((session) => (
            <article key={session.id} className="rounded-2xl border border-indigo-300/15 bg-slate-950/30 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1 text-sm">
                  <p className="text-white">
                    Сессия #{session.id} {session.is_current ? <span className="text-cyan-300">(текущая)</span> : null}
                  </p>
                  <p className="text-indigo-100/85">{describeUserAgent(session.user_agent)}</p>
                  {session.user_agent ? <p className="text-xs text-indigo-100/55">{summarizeUserAgent(session.user_agent)}</p> : null}
                  <p className="text-indigo-100/70">IP: {session.ip_address ?? 'Неизвестно'}</p>
                  <p className="text-indigo-100/70">Создана: {new Date(session.created_at).toLocaleString()}</p>
                  <p className="text-indigo-100/70">Последняя активность: {session.last_seen_at ? new Date(session.last_seen_at).toLocaleString() : 'Ещё не отслеживалась'}</p>
                  <p className="text-indigo-100/70">Истекает: {new Date(session.expires_at).toLocaleString()}</p>
                  <p className={session.revoked ? 'text-rose-200' : 'text-emerald-200'}>{session.revoked ? 'Отозвана' : 'Активна'}</p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleRevokeSession(session)}
                  disabled={session.revoked || busySessionId === session.id}
                  className="rounded-2xl border border-rose-300/35 bg-rose-300/10 px-4 py-3 text-sm text-rose-100 transition hover:bg-rose-300/20 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {busySessionId === session.id ? 'Отзываем...' : session.is_current ? 'Выйти на этом устройстве' : 'Отозвать'}
                </button>
              </div>
            </article>
          ))}
        </div>
      </section>
    </Shell>
  );
}
